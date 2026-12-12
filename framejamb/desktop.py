"""Everything that touches the running Cinnamon session.

Theme switching has two traps, both found in Muffin's source (src/ui/frames.c,
src/ui/theme.c):

1. Muffin caches CSS per theme *name* for the life of the process, and switching
   back to a name it has already loaded does not reload it.  Every apply
   therefore writes a theme under a name never used before.

2. Muffin reloads frames when ``org.cinnamon.desktop.interface gtk-theme``
   changes, but reads the theme name from XSETTINGS, which
   cinnamon-settings-daemon updates from that same key.  Muffin usually wins the
   race and reloads the *old* theme.  So every switch (apply and revert) goes in
   two steps through two names for the same theme files: set the first, wait
   until XSETTINGS carries it, then set the final one.  Whichever name Muffin
   reads on that second reload, the CSS is the same.  The first name is a
   symlink removed once the switch is done, so theme choosers (which list
   every theme folder) show one entry, named after its base theme.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gio, GLib, Gtk, Pango  # noqa: E402

from . import model  # noqa: E402

PREFIX = "Framejamb-"          # temporary names, and names before 0.1.0's release
SWITCH_SUFFIX = " (switching)"
_GENERATED_RE = re.compile(r"^(Framejamb-.*|.+ \(Framejamb \d+\)(" + re.escape(SWITCH_SUFFIX) + ")?)$")
SCHEMA_IFACE = "org.cinnamon.desktop.interface"
SCHEMA_WM = "org.cinnamon.desktop.wm.preferences"
XSETTINGS_TIMEOUT_S = 3.0


def _xdg(var, default):
    return os.environ.get(var) or os.path.expanduser(default)


def themes_dir():
    return os.path.join(_xdg("XDG_DATA_HOME", "~/.local/share"), "themes")


def config_path():
    return os.path.join(_xdg("XDG_CONFIG_HOME", "~/.config"), "framejamb", "state.json")


def gtk_user_css(version):
    return os.path.join(_xdg("XDG_CONFIG_HOME", "~/.config"), f"gtk-{version}", "gtk.css")


def theme_search_dirs():
    dirs = [themes_dir(), os.path.expanduser("~/.themes")]
    for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"):
        if d:
            dirs.append(os.path.join(d, "themes"))
    return dirs


def is_generated(name):
    return bool(name) and bool(_GENERATED_RE.match(name))


def theme_name(base, serial):
    """The name a generated theme is listed under, e.g. "Arc-Dark (Framejamb 3)"."""
    return f"{base} (Framejamb {serial})"


# ------------------------------------------------------------------ environment
class NotCinnamon(RuntimeError):
    pass


def check_environment():
    src = Gio.SettingsSchemaSource.get_default()
    for schema in (SCHEMA_IFACE, SCHEMA_WM):
        if src is None or src.lookup(schema, True) is None:
            raise NotCinnamon(f"GSettings schema {schema} is missing: is Cinnamon installed?")
    if Gtk.Settings.get_default() is None:
        raise NotCinnamon("no display: run Framejamb inside a Cinnamon session")


def iface():
    return Gio.Settings.new(SCHEMA_IFACE)


def wm():
    return Gio.Settings.new(SCHEMA_WM)


# ----------------------------------------------------------------------- themes
def gtk3_css_dir(theme_path):
    """The stylesheet directory GTK itself loads from a theme: the highest
    gtk-3.N (N even, up to the running GTK's minor version), else gtk-3.0.
    Themes such as Adapta ship a gtk-3.22 that takes precedence over gtk-3.0."""
    minor = Gtk.get_minor_version()
    for m in range(minor - minor % 2, -1, -2):
        sub = f"gtk-3.{m}"
        if os.path.isfile(os.path.join(theme_path, sub, "gtk.css")):
            return sub
    return None


BUILTIN = "resource:"
_BUILTIN_DIR = "/org/gtk/libgtk/theme/"


def builtin_css(name, variant=""):
    """The stylesheet GTK uses for a theme built into it (Adwaita,
    HighContrast...), or None. GTK looks these up before any theme on disk,
    so Adwaita's folder in /usr/share/themes is only a stub."""
    path = f"{_BUILTIN_DIR}{name}/gtk{'-' + variant if variant else ''}.css"
    try:
        return Gio.resources_lookup_data(path, 0).get_data().decode()
    except GLib.Error:
        return None


def builtin_themes():
    try:
        names = Gio.resources_enumerate_children(_BUILTIN_DIR, 0)
    except GLib.Error:
        return []
    return [n.rstrip("/") for n in names if builtin_css(n.rstrip("/")) and n != "win32/"]


def find_theme(name):
    """The theme's folder, or BUILTIN + name for a theme built into GTK."""
    if builtin_css(name):
        return BUILTIN + name
    for d in theme_search_dirs():
        path = os.path.join(d, name)
        if gtk3_css_dir(path):
            return path
    return None


def base_themes():
    names = set()
    for d in theme_search_dirs():
        try:
            entries = os.listdir(d)
        except OSError:
            continue
        for n in entries:
            if not is_generated(n) and gtk3_css_dir(os.path.join(d, n)):
                names.add(n)
    names.update(builtin_themes())
    return sorted(names, key=str.lower)


def probe_titlebar(theme):
    """The base theme's title bar colours and padding, read in a clean
    process (see probe.py for why it cannot be done in this one)."""
    from . import probe
    env = dict(os.environ, GTK_THEME=theme)
    try:
        out = subprocess.run([sys.executable, probe.__file__, theme], env=env,
                             capture_output=True, text=True, timeout=20, check=True).stdout
        d = json.loads(out)
    except (subprocess.SubprocessError, ValueError, OSError) as e:
        raise RuntimeError(f"could not read theme {theme!r}: {e}") from e
    return model.TitlebarStyle(color=d["color"], backdrop_color=d["backdrop_color"],
                               padding=tuple(d["padding"]), border_radius=d["border_radius"],
                               text_color=d["text_color"], text_backdrop_color=d["text_backdrop_color"])


def build_theme(name, src, css):
    """Create themes_dir()/name: the base theme, linked file by file, with our
    CSS appended to the stylesheets GTK will actually load. For a theme built
    into GTK (src is BUILTIN + name) the stylesheets import GTK's own."""
    builtin = src[len(BUILTIN):] if src.startswith(BUILTIN) else None
    sub = "gtk-3.0" if builtin else gtk3_css_dir(src)
    dst = os.path.join(themes_dir(), name)
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(os.path.join(dst, sub))
    if builtin:
        bases = {"gtk.css": builtin_css(builtin), "gtk-dark.css": builtin_css(builtin, "dark")}
    else:
        for entry in os.listdir(src):
            if entry in (sub, "index.theme"):
                continue
            os.symlink(os.path.join(src, entry), os.path.join(dst, entry))
        src_css = os.path.join(src, sub)
        for entry in os.listdir(src_css):
            if entry in ("gtk.css", "gtk-dark.css"):
                continue
            os.symlink(os.path.join(src_css, entry), os.path.join(dst, sub, entry))
        bases = {}
        for f in ("gtk.css", "gtk-dark.css"):
            p = os.path.join(src_css, f)
            if os.path.isfile(p):
                with open(p) as fh:
                    bases[f] = fh.read()
    for f, base_css in bases.items():
        if base_css is not None:
            with open(os.path.join(dst, sub, f), "w") as fh:
                fh.write(base_css.rstrip("\n") + "\n" + css)
    with open(os.path.join(dst, "index.theme"), "w") as fh:
        fh.write(f"""[Desktop Entry]
Type=X-GNOME-Metatheme
Name={name}
Comment={builtin or os.path.basename(src)} with an adjusted window frame (generated by Framejamb)
Encoding=UTF-8

[X-GNOME-Metatheme]
GtkTheme={name}
MetacityTheme={name}
""")
    alias = os.path.join(themes_dir(), name + SWITCH_SUFFIX)
    if os.path.lexists(alias):
        os.remove(alias)
    os.symlink(name, alias)
    return dst


def remove_generated(keep=()):
    d = themes_dir()
    try:
        entries = os.listdir(d)
    except OSError:
        return
    for n in entries:
        if is_generated(n) and n not in keep:
            p = os.path.join(d, n)
            if os.path.islink(p) or not os.path.isdir(p):
                os.remove(p)
            else:
                shutil.rmtree(p, ignore_errors=True)


def write_user_css(version, block):
    path = gtk_user_css(version)
    try:
        with open(path) as fh:
            text = fh.read()
    except FileNotFoundError:
        if not block:
            return
        text = ""
    new = model.with_managed(text, block)
    if new != text:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(new)


# ------------------------------------------------------------------------ fonts
def title_font():
    return wm().get_string("titlebar-font")


def font_with_size(font, size):
    desc = Pango.FontDescription.from_string(font)
    desc.set_size(int(round(size * Pango.SCALE)))
    return desc.to_string()


def font_size(font):
    return Pango.FontDescription.from_string(font).get_size() / Pango.SCALE


def title_text_height(font):
    """Pixels the title text takes in this font, computed the way Muffin does
    (meta_pango_font_desc_get_text_height: ascent + descent)."""
    ctx = Gtk.Label().get_pango_context()
    desc = Pango.FontDescription.from_string(font)
    m = ctx.get_metrics(desc, ctx.get_language())
    return (m.get_ascent() + m.get_descent() + Pango.SCALE // 2) // Pango.SCALE


def fit_font_size(font, height):
    """The largest size (in 0.5 pt steps, never above the font's own size)
    whose text fits a title bar ``height`` px tall."""
    size = font_size(font)
    while size > model.FONT_MIN and title_text_height(font_with_size(font, size)) > height:
        size -= 0.5
    return max(size, model.FONT_MIN)


# ------------------------------------------------------------------------ state
def load_state():
    try:
        with open(config_path()) as fh:
            return json.load(fh)
    except (FileNotFoundError, ValueError):
        return {}


def save_state(state):
    path = config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh, indent=2, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def current_settings(state=None):
    """The user's settings, or sensible defaults built from the desktop."""
    state = load_state() if state is None else state
    s = model.Settings.from_dict(state.get("settings"))
    if not s.base:
        cur = iface().get_string("gtk-theme")
        s.base = (state.get("original") or {}).get("gtk_theme") or cur
        if is_generated(s.base) or not find_theme(s.base):
            s.base = "Adwaita"
    return s


def _remember_original(state):
    if state.get("original"):
        return
    g, w = iface().get_string("gtk-theme"), wm().get_string("theme")
    state["original"] = {
        "gtk_theme": None if is_generated(g) else g,
        "wm_theme": None if is_generated(w) else w,
        "titlebar_font": title_font(),
    }


# ------------------------------------------------------------------------ apply
def xsettings_theme():
    return Gtk.Settings.get_default().props.gtk_theme_name


def _wait_xsettings(name, then):
    """Call ``then(ok)`` once XSETTINGS reports ``name`` (or on timeout).
    Needs a running GLib main loop."""
    deadline = time.monotonic() + XSETTINGS_TIMEOUT_S

    def poll():
        if xsettings_theme() == name:
            then(True)
            return False
        if time.monotonic() > deadline:
            then(False)
            return False
        return True

    GLib.timeout_add(50, poll)


def _switch(first, final, wm_theme, then):
    """Two-step theme switch (see the module docstring); ``first`` and ``final``
    must name the same theme files.  Calls ``then(ok)``."""
    i, w = iface(), wm()
    i.set_string("gtk-theme", first)
    Gio.Settings.sync()

    def step2(ok1):
        i.set_string("gtk-theme", final)
        if wm_theme:
            w.set_string("theme", wm_theme)
        Gio.Settings.sync()
        _wait_xsettings(final, lambda ok2: then(ok1 and ok2))

    _wait_xsettings(first, step2)


def _run_blocking(start):
    """Run an async operation ``start(done)`` to completion on a private loop."""
    loop = GLib.MainLoop()
    result = {}

    def done(ok, msg):
        result.update(ok=ok, msg=msg)
        loop.quit()

    start(done)
    GLib.timeout_add_seconds(int(3 * XSETTINGS_TIMEOUT_S) + 2, loop.quit)
    loop.run()
    return result.get("ok", False), result.get("msg", "timed out")


def apply(settings, done):
    """Apply ``settings``; calls ``done(ok, message)`` from the main loop.

    Raises model.SettingsError for bad input before changing anything."""
    settings.validate()
    src = find_theme(settings.base)
    if not src:
        raise model.SettingsError(f"base theme {settings.base!r} not found")

    state = load_state()
    _remember_original(state)

    tb = probe_titlebar(settings.base)
    css = model.theme_css(settings, tb)
    # A new name every time (see the module docstring): a serial kept in the
    # state, stepped past any name still on disk.
    serial = int(state.get("serial", 0)) + 1
    while os.path.lexists(os.path.join(themes_dir(), theme_name(settings.base, serial))):
        serial += 1
    state["serial"] = serial
    name = theme_name(settings.base, serial)
    alias = name + SWITCH_SUFFIX
    build_theme(name, src, css)

    gtk3, gtk4 = model.csd_css(settings, tb)
    write_user_css("3.0", gtk3)
    write_user_css("4.0", gtk4)

    # The title font is only touched when a size is chosen; going back to
    # "system default" restores the font we found, and only if we changed it.
    w = wm()
    size = settings.title_font_size
    if not state.get("font_managed"):
        state["original"]["titlebar_font"] = title_font()
    base_font = state["original"]["titlebar_font"]
    if size == model.FIT:
        # only shrink, and only when the text would not fit
        size = fit_font_size(base_font, model.title_band(settings)) if settings.title else None
        if size is not None and size >= font_size(base_font):
            size = None
    if size is not None:
        want = font_with_size(base_font, size)
        if w.get_string("titlebar-font") != want:
            w.set_string("titlebar-font", want)
        state["font_managed"] = True
    elif state.get("font_managed"):
        w.set_string("titlebar-font", state["original"]["titlebar_font"])
        state["font_managed"] = False

    def finish(ok):
        remove_generated(keep=(name,))
        state["settings"] = settings.to_dict()
        state["applied"] = name
        save_state(state)
        msg = "applied" if ok else "applied, but XSETTINGS was slow; if a frame looks stale, apply again"
        done(True, msg)

    _switch(alias, name, name, finish)
    return name


def apply_blocking(settings):
    """apply() for callers without a main loop (the command line)."""
    return _run_blocking(lambda done: apply(settings, done))


def revert(done):
    """Restore the themes and title font from before Framejamb's first apply.
    Calls ``done(ok, message)`` from the main loop."""
    state = load_state()
    orig = state.get("original") or {}
    gtk_theme = orig.get("gtk_theme") or current_settings(state).base
    src = find_theme(gtk_theme)
    write_user_css("3.0", "")
    write_user_css("4.0", "")
    w = wm()
    font_restored = state.get("font_managed") and orig.get("titlebar_font")
    if font_restored:
        w.set_string("titlebar-font", orig["titlebar_font"])

    def finish(ok):
        remove_generated()
        for k in ("original", "applied", "font_managed"):
            state.pop(k, None)
        save_state(state)       # settings are kept, so the window remembers them
        restored = [f"theme {gtk_theme}"]
        if font_restored:
            restored.append(f"title font {orig['titlebar_font']}")
        done(True, "restored " + ", ".join(restored))

    if not src:     # nothing to alias; a plain switch is the best we can do
        iface().set_string("gtk-theme", gtk_theme)
        if orig.get("wm_theme"):
            w.set_string("theme", orig["wm_theme"])
        Gio.Settings.sync()
        _wait_xsettings(gtk_theme, finish)
        return
    tmp = f"{PREFIX}revert-{time.time_ns() % 10**10:010d}"
    os.makedirs(themes_dir(), exist_ok=True)
    if src.startswith(BUILTIN):
        build_theme(tmp, src, "")
    else:
        os.symlink(src, os.path.join(themes_dir(), tmp))
    _switch(tmp, gtk_theme, orig.get("wm_theme"), finish)


def revert_blocking():
    return _run_blocking(revert)


def status():
    state = load_state()
    return {
        "gtk_theme": iface().get_string("gtk-theme"),
        "wm_theme": wm().get_string("theme"),
        "titlebar_font": title_font(),
        "applied": state.get("applied"),
        "settings": state.get("settings"),
        "original": state.get("original"),
        "font_managed": bool(state.get("font_managed")),
    }
