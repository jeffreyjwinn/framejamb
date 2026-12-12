"""Settings, limits and CSS generation.

Nothing in this module touches the desktop, so it can be tested on its own.

How Muffin (Cinnamon's window manager, 6.x) builds a frame -- see
src/ui/theme.c in Muffin:

* It no longer reads Metacity themes.  Frame geometry comes from the GTK theme's
  CSS nodes ``window.ssd > decoration > headerbar.titlebar > button > image``.
* The side and bottom frame is the ``decoration`` node's padding + border.  A
  border there is measured but clipped away when composited, so Framejamb uses
  padding and paints it with the decoration's background colour.
* The title bar spans the full frame width, on top of the decoration, so the
  frame above and beside the title bar is painted inside the title bar (inset
  box-shadow) and its contents are pushed in with matching padding.
* Title bar content height = max(buttons, title text, titlebar min-height) +
  titlebar padding.  Buttons are never shorter than the 16 px window icon, and
  the title text is as tall as the "window title font" needs.
"""

from dataclasses import asdict, dataclass, fields
import hashlib
import re

# Limits shown in the UI and enforced on the command line.
FRAME_MIN, FRAME_MAX = 0, 100
TITLE_MAX = 100
TITLE_HARD_MIN = 16          # Muffin's mini-icon size: buttons are never shorter
FONT_MIN, FONT_MAX = 5, 30   # title text size, points
STEP = 5                     # slider granularity, px

TITLEBAR = "titlebar"        # colour keyword: use the theme's title bar colour
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

BEGIN_MARK = "/* >>> framejamb managed block -- do not edit >>> */"
END_MARK = "/* <<< framejamb managed block <<< */"


class SettingsError(ValueError):
    pass


@dataclass
class Settings:
    """What the user chose.  ``title == 0`` means the theme's own height;
    ``title_font_size is None`` means the system title font is left alone."""
    frame: int = 6
    title: int = 0
    color: str = TITLEBAR
    unfocused: str = TITLEBAR
    base: str = ""
    csd: bool = True
    title_font_size: float | None = None

    def validate(self):
        if not FRAME_MIN <= self.frame <= FRAME_MAX:
            raise SettingsError(f"frame width must be {FRAME_MIN}-{FRAME_MAX} px, got {self.frame}")
        if self.title != 0 and not TITLE_HARD_MIN <= self.title <= TITLE_MAX:
            raise SettingsError(
                f"title bar height must be {TITLE_HARD_MIN}-{TITLE_MAX} px (or 0 for the theme's own), "
                f"got {self.title}")
        for c in (self.color, self.unfocused):
            if c != TITLEBAR and not HEX_RE.match(c):
                raise SettingsError(f"colour must be #RRGGBB or '{TITLEBAR}', got {c!r}")
        if self.title_font_size is not None and not FONT_MIN <= self.title_font_size <= FONT_MAX:
            raise SettingsError(f"title text size must be {FONT_MIN}-{FONT_MAX} pt, got {self.title_font_size}")
        if not self.base:
            raise SettingsError("no base theme given")
        return self

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in (d or {}).items() if k in known})


@dataclass
class TitlebarStyle:
    """What the base theme's title bar looks like, as Muffin sees it."""
    color: str = "#2f343f"
    backdrop_color: str = "#2f343f"
    padding: tuple = (0, 3, 0, 3)     # top, right, bottom, left
    border_radius: int = 0


def snap(value, step=STEP, lo=None, hi=None):
    """Round to the nearest multiple of ``step`` and clamp."""
    v = int(round(value / step) * step)
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


def resolve_colors(s, tb):
    col = tb.color if s.color == TITLEBAR else s.color
    uncol = tb.backdrop_color if s.unfocused == TITLEBAR else s.unfocused
    return col, uncol


def theme_css(s, tb):
    """CSS appended to the base theme's gtk.css for server-side decorations."""
    w = s.frame
    col, uncol = resolve_colors(s, tb)
    pt, pr, pb, pl = tb.padding
    out = [BEGIN_MARK]

    out.append(f"""window.ssd decoration {{
	border-width: 0;
	padding: 0 {w}px {w}px {w}px;
	background-color: {col};
}}
window.ssd decoration:backdrop {{
	background-color: {uncol};
}}""")

    bar = [f"padding: {pt + w}px {pr + w}px {pb}px {pl + w}px;"]
    if w:
        bar.insert(0, f"box-shadow: inset 0 {w}px {col}, inset {w}px 0 {col}, inset -{w}px 0 {col};")
        bar.insert(1, "border-radius: 0;")
    if s.title:
        bar.append(f"min-height: {max(0, s.title - pt - pb)}px;")
    out.append("window.ssd headerbar.titlebar {\n\t" + "\n\t".join(bar) + "\n}")
    if w:
        out.append(f"""window.ssd headerbar.titlebar:backdrop {{
	box-shadow: inset 0 {w}px {uncol}, inset {w}px 0 {uncol}, inset -{w}px 0 {uncol};
}}""")

    if s.title:
        # Let the buttons shrink to Muffin's 16 px floor so small heights work.
        out.append("""window.ssd headerbar.titlebar button.titlebutton,
window.ssd headerbar.titlebar button.titlebutton image {
	min-height: 0;
	margin-top: 0;
	margin-bottom: 0;
	padding-top: 0;
	padding-bottom: 0;
	border-top-width: 0;
	border-bottom-width: 0;
}""")

    # A maximised or fullscreen window has no frame to show.
    sel = ",\n".join(f"window.ssd.{st} headerbar.titlebar{bd}"
                     for st in ("maximized", "fullscreen") for bd in ("", ":backdrop"))
    max_bar = f"padding: {pt}px {pr}px {pb}px {pl}px;"
    if w:
        max_bar = "box-shadow: none;\n\t" + max_bar
    out.append(f"{sel} {{\n\t{max_bar}\n}}")
    sel = ",\n".join(f"window.ssd.{st} decoration{bd}"
                     for st in ("maximized", "fullscreen") for bd in ("", ":backdrop"))
    out.append(f"{sel} {{\n\tpadding: 0;\n}}")

    out.append(END_MARK)
    return "\n" + "\n".join(out) + "\n"


_CSD_SEL = "window.csd:not(.popup):not(.tooltip):not(.solid-csd):not(.maximized):not(.fullscreen)"


def csd_css(s, tb):
    """(gtk3, gtk4) CSS for apps that draw their own title bar: a ring of the
    frame width around the window, without shifting the app's layout."""
    if not s.csd or not s.frame:
        return "", ""
    w = s.frame
    col, uncol = resolve_colors(s, tb)
    gtk3 = f"""{BEGIN_MARK}
{_CSD_SEL} > decoration {{
	box-shadow: 0 0 0 {w}px {col}, 0 8px 8px 0 rgba(0, 0, 0, 0.35);
}}
{_CSD_SEL} > decoration:backdrop {{
	box-shadow: 0 0 0 {w}px {uncol}, 0 5px 5px 0 rgba(0, 0, 0, 0.35);
}}
{END_MARK}
"""
    gtk4 = f"""{BEGIN_MARK}
{_CSD_SEL} {{
	box-shadow: 0 0 0 {w}px {col}, 0 8px 8px 0 rgba(0, 0, 0, 0.35);
}}
{_CSD_SEL}:backdrop {{
	box-shadow: 0 0 0 {w}px {uncol}, 0 5px 5px 0 rgba(0, 0, 0, 0.35);
}}
{END_MARK}
"""
    return gtk3, gtk4


def strip_managed(text):
    """Remove any Framejamb block from a user CSS file's text."""
    text = re.sub(re.escape(BEGIN_MARK) + r".*?" + re.escape(END_MARK) + r"\n?", "", text, flags=re.S)
    return re.sub(r"\n{3,}", "\n\n", text)


def with_managed(text, block):
    text = strip_managed(text).rstrip("\n")
    if not block:
        return text + "\n" if text else ""
    return (text + "\n\n" if text else "") + block


def content_tag(base, css):
    return hashlib.sha1(f"{base}\n{css}".encode()).hexdigest()[:8]
