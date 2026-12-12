"""The settings window.  Changes are applied live, shortly after you stop
adjusting; sliders move in 5 px steps and the number boxes take any value."""

import sys

from . import APP_ID, APP_NAME, AUTHOR, AUTHOR_URL, COPYRIGHT, WEBSITE, __version__, model

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

APPLY_DELAY_MS = 400


def _rgba(hexstr, fallback):
    c = Gdk.RGBA()
    if not (hexstr and hexstr.startswith("#") and c.parse(hexstr)):
        c.parse(fallback)
    return c


def _hex(c):
    return "#%02x%02x%02x" % (round(c.red * 255), round(c.green * 255), round(c.blue * 255))


class NumberRow:
    """A slider that snaps to ``step`` and a number box that takes any value,
    sharing one adjustment."""

    def __init__(self, lo, hi, value, step, unit, on_change, marks=(), fractional=False):
        self.step = step
        self.fractional = fractional
        self.adj = Gtk.Adjustment(value=value, lower=lo, upper=hi,
                                  step_increment=step, page_increment=step * 2)
        self.scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=self.adj)
        self.scale.set_draw_value(False)
        self.scale.set_hexpand(True)
        self.scale.set_size_request(280, -1)
        for m in marks:
            self.scale.add_mark(m, Gtk.PositionType.BOTTOM, None)
        self.scale.connect("change-value", self._snap)
        self.spin = Gtk.SpinButton(adjustment=self.adj, climb_rate=1, digits=0)
        self.spin.set_numeric(True)
        if fractional:  # show 7.5 as 7.5 but 8 as 8
            self.spin.set_digits(1)
            self.spin.connect("output", self._output)
        self.spin.set_width_chars(4)
        self.unit = Gtk.Label(label=unit, xalign=0)
        self.box = Gtk.Box(spacing=8)
        self.box.pack_start(self.scale, True, True, 0)
        self.box.pack_start(self.spin, False, False, 0)
        self.box.pack_start(self.unit, False, False, 0)
        self._quiet = False
        self.adj.connect("value-changed", lambda *_: None if self._quiet else on_change())

    def _snap(self, scale, scroll, value):
        lo, hi = self.adj.get_lower(), self.adj.get_upper()
        v = model.snap(value, self.step, lo, hi)
        # let the lower bound be reachable even when it is not a multiple of step
        if value <= lo + self.step / 2:
            v = lo
        if v != self.adj.get_value():
            self.adj.set_value(v)
        return True

    def _output(self, spin):
        spin.set_text(f"{spin.get_adjustment().get_value():g}")
        return True

    @property
    def value(self):
        v = round(self.adj.get_value() * 2) / 2 if self.fractional else round(self.adj.get_value())
        return int(v) if v == int(v) else v

    def show_value(self, v):
        """Display ``v`` without it counting as a change by the user."""
        self._quiet = True
        try:
            self.adj.set_value(v)
        finally:
            self._quiet = False

    def set_lower(self, lo):
        self.adj.set_lower(lo)
        if self.adj.get_value() < lo:
            self.adj.set_value(lo)

    def set_sensitive(self, on):
        self.box.set_sensitive(on)


class FrameWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME)
        self.set_border_width(18)
        self.set_resizable(True)
        self.set_icon_name(APP_ID)
        self._pending = None
        self._busy = False
        self._again = False
        self._loading = True

        from . import desktop
        self.desktop = desktop
        state = desktop.load_state()
        s = desktop.current_settings(state)
        # the font sizes are relative to: the one we found, if we changed it
        self.base_font = ((state.get("original") or {}).get("titlebar_font")
                          if state.get("font_managed") else None) or desktop.title_font()

        grid = Gtk.Grid(column_spacing=16, row_spacing=14)
        self.add(grid)
        r = 0

        def label(text, tip=None, row=None):
            l = Gtk.Label(label=text, xalign=0)
            if tip:
                l.set_tooltip_text(tip)
            grid.attach(l, 0, r if row is None else row, 1, 1)
            return l

        def note(text):
            l = Gtk.Label(xalign=0)
            l.set_markup(f"<small>{GLib.markup_escape_text(text)}</small>")
            l.get_style_context().add_class("dim-label")
            return l

        # frame width
        label("Frame width", "Thickness of the frame on every side of the app's area")
        self.frame = NumberRow(model.FRAME_MIN, model.FRAME_MAX, s.frame, model.STEP, "px",
                               self.changed, marks=range(0, model.FRAME_MAX + 1, 10))
        grid.attach(self.frame.box, 1, r, 1, 1)
        r += 1

        # title bar height
        label("Title bar height", "Height of the title bar, not counting the frame above it")
        self.title = NumberRow(model.TITLE_MIN, model.TITLE_MAX, s.title or 30, model.STEP, "px",
                               self._on_title_changed, marks=range(10, model.TITLE_MAX + 1, 10))
        self.title.set_sensitive(bool(s.title))
        grid.attach(self.title.box, 1, r, 1, 1)
        self.title_default = Gtk.CheckButton(label="Theme default")
        self.title_default.set_active(not s.title)
        self.title_default.connect("toggled", self._on_title_default)
        grid.attach(self.title_default, 2, r, 1, 1)
        r += 1

        # title text size
        label("Title text size", "Size of the window title text")
        tf = Gtk.Box(spacing=8)
        self.font_mode = Gtk.ComboBoxText()
        for mode_id, text in (("system", "System default"), ("fit", "Fit to title bar"),
                              ("custom", "Custom size")):
            self.font_mode.append(mode_id, text)
        f = s.title_font_size
        self.font_mode.set_active_id("system" if f is None else "fit" if f == model.FIT else "custom")
        self.font_mode.connect("changed", self._on_font_mode)
        cur_size = f if isinstance(f, (int, float)) else desktop.font_size(self.base_font)
        self.font = NumberRow(model.FONT_MIN, model.FONT_MAX, cur_size, 1, "pt",
                              self._on_font_changed, marks=range(5, model.FONT_MAX + 1, 5),
                              fractional=True)
        self.font.scale.set_tooltip_text("Drag to choose a size; this switches to \u201cCustom size\u201d")
        tf.pack_start(self.font.box, True, True, 0)
        grid.attach(tf, 1, r, 1, 1)
        grid.attach(self.font_mode, 2, r, 1, 1)
        r += 1
        self.title_note = note("")
        self.title_note.set_no_show_all(True)
        self.title_note.set_line_wrap(True)
        self.title_note.set_max_width_chars(70)
        grid.attach(self.title_note, 1, r, 2, 1)
        r += 1

        # colour
        label("Frame colour")
        self.match = Gtk.CheckButton(label="Same as the title bar (one solid frame)")
        self.match.set_active(s.color == model.TITLEBAR and s.unfocused == model.TITLEBAR)
        self.match.connect("toggled", self._on_match)
        grid.attach(self.match, 1, r, 2, 1)
        r += 1
        try:
            tb = desktop.probe_titlebar(desktop.current_theme())
        except Exception:
            tb = model.TitlebarStyle()
        self.color = Gtk.ColorButton.new_with_rgba(_rgba(s.color, tb.color))
        self.color.set_title("Frame colour of the focused window")
        self.color.connect("color-set", self.changed)
        self.uncolor = Gtk.ColorButton.new_with_rgba(_rgba(s.unfocused, tb.backdrop_color))
        self.uncolor.set_title("Frame colour of other windows")
        self.uncolor.connect("color-set", self.changed)
        cb = Gtk.Box(spacing=8)
        cb.pack_start(Gtk.Label(label="Focused window"), False, False, 0)
        cb.pack_start(self.color, False, False, 0)
        cb.pack_start(Gtk.Label(label="Other windows"), False, False, 12)
        cb.pack_start(self.uncolor, False, False, 0)
        self.color_box = cb
        cb.set_sensitive(not self.match.get_active())
        grid.attach(cb, 1, r, 2, 1)
        r += 1

        # the theme it builds on: whatever is chosen in System Settings
        label("Theme", "Framejamb works on top of the theme chosen in System Settings")
        self.theme_label = Gtk.Label(xalign=0)
        self.theme_label.set_line_wrap(True)
        grid.attach(self.theme_label, 1, r, 2, 1)
        self._iface = desktop.iface()
        self._iface.connect("changed::gtk-theme", lambda *_: self._show_theme())
        self._show_theme()
        r += 1

        self.csd = Gtk.CheckButton(label="Also frame apps that draw their own title bar")
        self.csd.set_tooltip_text("GNOME apps such as Calculator draw their own title bar: they get a "
                                  "frame in their own title bar colour and, with a set height, compact "
                                  "title bars. They pick up changes when they are next started.")
        self.csd.set_active(s.csd)
        self.csd.connect("toggled", self.changed)
        grid.attach(self.csd, 0, r, 3, 1)
        r += 1
        csd_note = Gtk.Label(xalign=0)
        csd_note.set_line_wrap(True)
        csd_note.set_max_width_chars(70)
        csd_note.set_markup("<small>GNOME apps such as Calculator draw their own title bar and only "
                            "read these settings when they start: close and reopen them to see "
                            "changes.</small>")
        csd_note.get_style_context().add_class("dim-label")
        csd_note.set_margin_start(26)
        grid.attach(csd_note, 0, r, 3, 1)
        r += 1

        self.at_login = Gtk.CheckButton(label="Apply the frame when I log in")
        self.at_login.set_tooltip_text(
            "On: the frame is there from the moment you log in, without opening this window. "
            "Off: you log in to the theme's own frames, and the frame comes back when you "
            "open Framejamb.")
        self.at_login.set_active(s.at_login)
        self.at_login.connect("toggled", self.changed)
        grid.attach(self.at_login, 0, r, 3, 1)
        r += 1

        self.status = Gtk.Label(xalign=0)
        self.status.set_line_wrap(True)
        self.status.set_max_width_chars(60)
        grid.attach(self.status, 0, r, 3, 1)
        r += 1

        buttons = Gtk.Box(spacing=8)
        about = Gtk.Button(label="About")
        about.connect("clicked", self._on_about)
        revert = Gtk.Button(label="Revert to original")
        revert.set_tooltip_text("Turn Framejamb off: the theme's own frames and the title font from before")
        revert.connect("clicked", self._on_revert)
        close = Gtk.Button(label="Close")
        close.connect("clicked", lambda *_: self.close())
        buttons.pack_start(about, False, False, 0)
        buttons.pack_start(revert, False, False, 0)
        buttons.pack_end(close, False, False, 0)
        grid.attach(buttons, 0, r, 3, 1)
        r += 1

        site = AUTHOR_URL.split("//", 1)[-1]
        credit = Gtk.Label(xalign=0)
        credit.set_markup(
            f'<small>{APP_NAME} {__version__}  \u00b7  {GLib.markup_escape_text(COPYRIGHT)}  \u00b7  '
            f'<a href="{AUTHOR_URL}">{site}</a></small>')
        credit.get_style_context().add_class("dim-label")
        grid.attach(credit, 0, r, 3, 1)

        self._show_font_size()
        self._update_title_note()
        self._loading = False
        if state.get("suspended"):
            # not applied at login by choice: opening Framejamb turns it on
            self.changed()
            self.set_status("Applying your saved frame (it is not applied at login)…")
        else:
            self.set_status("Changes apply as you adjust." if state.get("applied")
                            else "Not applied yet: adjust anything to apply.")

    # ------------------------------------------------------------- helpers
    def _font_size(self):
        mode = self.font_mode.get_active_id()
        return None if mode == "system" else model.FIT if mode == "fit" else self.font.value

    def _update_title_note(self):
        """Say what the chosen height means for the buttons and the text."""
        T = 0 if self.title_default.get_active() else self.title.value
        notes = []
        if T and model.title_band(self.settings()) < model.ICON_SIZE:
            notes.append("The window buttons are drawn as plain \u2212 \u25a1 \u00d7 symbols; "
                         f"the theme's own buttons need {model.ICON_SIZE} px"
                         + (" of frame + title bar." if self.match.get_active() else " of title bar."))
        size = self._font_size()
        if T and size != model.FIT:
            font = self.base_font if size is None else self.desktop.font_with_size(self.base_font, size)
            need = self.desktop.title_text_height(font)
            if need > model.title_band(self.settings()):
                notes.append(f"The title text needs {need} px and will be cut off; "
                             "choose \u201cFit to title bar\u201d or a smaller size.")
        elif T and size == model.FIT:
            fit = self.desktop.fit_font_size(self.base_font, model.title_band(self.settings()))
            if fit < self.desktop.font_size(self.base_font):
                notes.append(f"Title text will be {fit:g} pt to fit.")
        self.title_note.set_markup("<small>%s</small>" % GLib.markup_escape_text(" ".join(notes)))
        self.title_note.set_visible(bool(notes))

    def set_status(self, text, error=False):
        esc = GLib.markup_escape_text(text)
        self.status.set_markup(f'<span foreground="#e05050">{esc}</span>' if error
                               else f"<small>{esc}</small>")

    def settings(self):
        s = model.Settings(
            frame=self.frame.value,
            title=0 if self.title_default.get_active() else self.title.value,
            csd=self.csd.get_active(),
            at_login=self.at_login.get_active(),
            title_font_size=self._font_size())
        if self.match.get_active():
            s.color = s.unfocused = model.TITLEBAR
        else:
            s.color, s.unfocused = _hex(self.color.get_rgba()), _hex(self.uncolor.get_rgba())
        return s

    # -------------------------------------------------------------- events
    def _on_title_default(self, btn):
        self.title.set_sensitive(not btn.get_active())
        self._show_font_size()
        self._update_title_note()
        self.changed()

    def _on_title_changed(self):
        if not self._loading:
            self._show_font_size()
            self._update_title_note()
        self.changed()

    def _show_font_size(self):
        """In system and fit modes the size row shows the size that will be used."""
        mode = self.font_mode.get_active_id()
        if mode == "custom":
            return
        T = 0 if self.title_default.get_active() else self.title.value
        size = self.desktop.font_size(self.base_font)
        if mode == "fit" and T:
            size = min(size, self.desktop.fit_font_size(self.base_font, model.title_band(self.settings())))
        self.font.show_value(size)

    def _on_font_mode(self, combo):
        self._show_font_size()
        if not self._loading:
            self._update_title_note()
        self.changed()

    def _on_font_changed(self):
        # touching the size means the user wants that size
        if self.font_mode.get_active_id() != "custom" and not self._loading:
            self.font_mode.set_active_id("custom")  # applies via _on_font_mode
            return
        if not self._loading:
            self._update_title_note()
        self.changed()

    def _on_match(self, btn):
        self.color_box.set_sensitive(not btn.get_active())
        if not self._loading:   # the room for the title text depends on it
            self._show_font_size()
            self._update_title_note()
        self.changed()

    def changed(self, *_):
        if self._loading:
            return
        if self._pending:
            GLib.source_remove(self._pending)
        self._pending = GLib.timeout_add(APPLY_DELAY_MS, self._apply)
        self.set_status("Applying…")

    def _apply(self):
        self._pending = None
        if self._busy:
            self._again = True
            return False
        s = self.settings()
        try:
            self._busy = True
            self.desktop.apply(s, lambda ok, msg: self._applied(s, ok, msg))
        except model.SettingsError as e:
            self._busy = False
            self.set_status(str(e), error=True)
        except Exception as e:  # keep the window alive; report the problem
            self._busy = False
            self.set_status(f"Could not apply: {e}", error=True)
        return False

    def _applied(self, s, ok, msg):
        self._busy = False
        if self._again:
            self._again = False
            self._apply()
            return
        title = f"{s.title} px" if s.title else "theme default"
        if ok:
            self.set_status(f"Applied: frame {s.frame} px, title bar {title}."
                            + ("" if msg == "applied" else f" ({msg})"))
        else:
            self.set_status(msg, error=True)

    def _on_revert(self, *_):
        if self._pending:
            GLib.source_remove(self._pending)
            self._pending = None
        if self._busy:
            self.set_status("Still applying; try again in a moment.")
            return
        self._busy = True
        self.set_status("Reverting…")

        def done(ok, msg):
            self._busy = False
            self.set_status(msg[0].upper() + msg[1:] + "." if ok else msg, error=not ok)

        try:
            self.desktop.revert(done)
        except Exception as e:
            self._busy = False
            self.set_status(f"Could not revert: {e}", error=True)

    def _show_theme(self):
        name = GLib.markup_escape_text(self.desktop.current_theme())
        self.theme_label.set_markup(
            f"<b>{name}</b>  <small>(change it in System Settings \u203a Themes; "
            "the frame follows)</small>")

    def _on_about(self, *_):
        d = Gtk.AboutDialog(transient_for=self, modal=True)
        d.set_program_name(APP_NAME)
        d.set_version(__version__)
        d.set_comments("Adjust the window frame on the Cinnamon desktop: "
                       "frame width, title bar height, and frame colour.")
        d.set_authors([f"{AUTHOR} {AUTHOR_URL}"])
        d.set_copyright(COPYRIGHT)
        d.set_website(AUTHOR_URL)
        d.set_website_label(AUTHOR_URL.split("//", 1)[-1])
        d.add_credit_section("Source code", [f"GitHub {WEBSITE}"])
        d.set_logo_icon_name(APP_ID)
        d.set_license_type(Gtk.License.GPL_3_0)
        d.run()
        d.destroy()


class FrameApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.window = None

    def do_activate(self):
        if self.window is None:
            from . import desktop
            try:
                desktop.check_environment()
            except desktop.NotCinnamon as e:
                dlg = Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR,
                                        buttons=Gtk.ButtonsType.CLOSE,
                                        text=f"{APP_NAME} needs the Cinnamon desktop")
                dlg.format_secondary_text(str(e))
                dlg.run()
                dlg.destroy()
                return
            self.window = FrameWindow(self)
            self.window.show_all()
        self.window.present()


def main():
    return FrameApp().run(sys.argv[:1])
