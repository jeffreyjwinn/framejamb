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
  titlebar padding.  Buttons are at least the 16 px icon size plus the button's
  and its image's padding, border and margin -- and CSS margins may be
  negative.  The title text counts its label's margins, also negative-able.
  So when the user sets a height, Framejamb makes the text and buttons not
  count (negative margins), drops the bar's own top and bottom border, and
  the bar is exactly ``min-height``.
* Below 16 px Muffin cannot draw a theme's buttons: icons vanish and button
  images are cropped, not scaled.  Backgrounds are always painted to fit, so
  small title bars get dot buttons drawn with a radial gradient.
"""

from dataclasses import asdict, dataclass, fields
import re

# Limits shown in the UI and enforced on the command line.
FRAME_MIN, FRAME_MAX = 0, 100
TITLE_MIN, TITLE_MAX = 5, 100
ICON_SIZE = 16               # Muffin's button icon size; smaller bars scale icons
FONT_MIN, FONT_MAX = 3, 30   # title text size, points
STEP = 5                     # slider granularity, px

TITLEBAR = "titlebar"        # colour keyword: use the theme's title bar colour
FIT = "fit"                  # title text size keyword: largest that fits the bar
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

BEGIN_MARK = "/* >>> framejamb managed block -- do not edit >>> */"
END_MARK = "/* <<< framejamb managed block <<< */"


class SettingsError(ValueError):
    pass


@dataclass
class Settings:
    """What the user chose.  ``title == 0`` means the theme's own height;
    ``title_font_size`` is a size in points, FIT (the largest size that fits
    the title bar), or None (the system title font is left alone)."""
    frame: int = 6
    title: int = 0
    color: str = TITLEBAR
    unfocused: str = TITLEBAR
    csd: bool = True
    at_login: bool = True        # apply the frame (silently) when the user logs in
    title_font_size: float | str | None = None

    def validate(self):
        if not FRAME_MIN <= self.frame <= FRAME_MAX:
            raise SettingsError(f"frame width must be {FRAME_MIN}-{FRAME_MAX} px, got {self.frame}")
        if self.title != 0 and not TITLE_MIN <= self.title <= TITLE_MAX:
            raise SettingsError(
                f"title bar height must be {TITLE_MIN}-{TITLE_MAX} px (or 0 for the theme's own), "
                f"got {self.title}")
        for c in (self.color, self.unfocused):
            if c != TITLEBAR and not HEX_RE.match(c):
                raise SettingsError(f"colour must be #RRGGBB or '{TITLEBAR}', got {c!r}")
        f = self.title_font_size
        if f is not None and f != FIT and not (isinstance(f, (int, float)) and FONT_MIN <= f <= FONT_MAX):
            raise SettingsError(f"title text size must be {FONT_MIN}-{FONT_MAX} pt, '{FIT}' or default, got {f!r}")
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
    text_color: str = "#cfdae7"       # title text, used for small button icons
    text_backdrop_color: str = "#8b939d"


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


def solid_band(s):
    """True when frame and title bar share a colour, so above the window
    they look like one band."""
    return s.color == TITLEBAR and s.unfocused == TITLEBAR


def title_band(s):
    """Height the title text is fitted to.  Muffin centres the title in the
    whole top band (frame + title bar); when that band is one solid colour the
    text may use all of it, otherwise only the title bar."""
    return s.title + (s.frame if solid_band(s) else 0)


def theme_css(s, tb):
    """CSS for server-side decorations, loaded into Cinnamon's window manager
    above the current theme (priority USER + 100) by the Framejamb extension."""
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

    T = s.title
    # With a set height the theme's own vertical padding is dropped: the bar is
    # exactly T px tall below the frame, whatever the theme.
    if T:
        # (themes like Adwaita also give the bar a 1 px bottom border: drop it)
        # Muffin centres the buttons in (band - bottom frame), so with all of
        # the top frame above the bar they end up centred in the whole band,
        # in line with the title text, which Muffin centres in the band too.
        bar = [f"padding: {w}px {pr + w}px 0 {pl + w}px;", f"min-height: {T}px;",
               "border-top-width: 0;", "border-bottom-width: 0;"]
    else:
        bar = [f"padding: {pt + w}px {pr + w}px {pb}px {pl + w}px;"]
    if w:
        bar.insert(0, f"box-shadow: inset 0 {w}px {col}, inset {w}px 0 {col}, inset -{w}px 0 {col};")
        bar.insert(1, "border-radius: 0;")
    out.append("window.ssd headerbar.titlebar {\n\t" + "\n\t".join(bar) + "\n}")
    if w:
        out.append(f"""window.ssd headerbar.titlebar:backdrop {{
	box-shadow: inset 0 {w}px {uncol}, inset {w}px 0 {uncol}, inset -{w}px 0 {uncol};
}}""")
    if T:
        out.append(_title_height_css(T, title_band(s), tb))

    # A maximised or fullscreen window has no frame to show.
    sel = ",\n".join(f"window.ssd.{st} headerbar.titlebar{bd}"
                     for st in ("maximized", "fullscreen") for bd in ("", ":backdrop"))
    if T and w and solid_band(s):
        # Keep the band (frame + bar) a maximised window shows the same as a
        # normal one, so buttons and text keep their size.  Without a bottom
        # frame Muffin centres buttons in the bar alone, so split the frame
        # above and below the bar to centre them in the band.
        max_bar = f"padding: {w // 2}px {pr}px {w - w // 2}px {pl}px;"
    elif T:
        max_bar = f"padding: 0 {pr}px 0 {pl}px;"
    else:
        max_bar = f"padding: {pt}px {pr}px {pb}px {pl}px;"
    if w:
        max_bar = "box-shadow: none;\n\t" + max_bar
    out.append(f"{sel} {{\n\t{max_bar}\n}}")
    sel = ",\n".join(f"window.ssd.{st} decoration{bd}"
                     for st in ("maximized", "fullscreen") for bd in ("", ":backdrop"))
    out.append(f"{sel} {{\n\tpadding: 0;\n}}")

    out.append(END_MARK)
    return "\n" + "\n".join(out) + "\n"


_BTN = "window.ssd headerbar.titlebar button.titlebutton"
_STATES = ("", ":hover", ":active", ":checked")
CLOSE_DOT = "#e0605a"


def _rgba(hexstr, alpha):
    r, g, b = (int(hexstr[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r}, {g}, {b}, {alpha})"


# Small buttons show the icon theme's own window-control symbols, drawn as a
# background (Muffin crops images and drops icons in small buttons, but always
# paints backgrounds to fit) and scaled to the button.  Symbolic icons take the
# title text colour.
_ICONS = {
    "": "pan-down-symbolic",            # the window menu
    ".minimize": "window-minimize-symbolic",
    ".maximize": "window-maximize-symbolic",
    ".close": "window-close-symbolic",
}


def _icon(cls=""):
    return f'-gtk-icontheme("{_ICONS[cls]}")'


def _sel(cls="", backdrop=False):
    return ",\n".join(f"{_BTN}{cls}{':backdrop' if backdrop else ''}{st}" for st in _STATES)


def _title_height_css(T, band, tb):
    """Rules that make the title bar exactly T px: neither the title text nor
    the buttons may push it taller.

    Buttons are drawn as big as the band allows (Muffin centres them in it),
    up to the 16 px icon size: the image's negative margins size the drawn
    button, the button's negative margins stop it counting toward the bar's
    height.  Below 16 px the theme's buttons cannot be drawn, so they become
    the icon theme's symbols (see _ICONS) scaled to the button."""
    size = min(band, ICON_SIZE)
    d = ICON_SIZE - size
    m = min(0, T - size)
    rules = [f"""window.ssd headerbar.titlebar label.title {{
	margin-top: -100px;
	margin-bottom: -100px;
}}""", f"""{_BTN} {{
	min-height: 0;
	margin-top: {m // 2 if m else 0}px;
	margin-bottom: {m - m // 2 if m else 0}px;
	padding-top: 0;
	padding-bottom: 0;
	border-top-width: 0;
	border-bottom-width: 0;
}}""", f"""{_BTN} image {{
	min-height: 0;
	margin-top: {-(d // 2)}px;
	margin-bottom: {-(d - d // 2)}px;
}}"""]
    if d:
        # symbolic icons leave a margin inside their square; enlarge them so the
        # symbol itself fills the button
        glyph = round(size * 1.3)
        common = f"""	background-color: transparent;
	border-color: transparent;
	box-shadow: none;
	background-repeat: no-repeat;
	background-position: center;
	background-size: {glyph}px {glyph}px;"""
        rules.append(f"""{_sel()} {{
{common}
	color: {_rgba(tb.text_color, 0.8)};
}}
{_sel(backdrop=True)} {{
{common}
	color: {_rgba(tb.text_backdrop_color, 0.5)};
}}
{_BTN}:hover, {_BTN}:backdrop:hover {{
	color: {tb.text_color};
}}""")
        for cls in _ICONS:
            rules.append(f"""{_sel(cls)},
{_sel(cls, backdrop=True)} {{
	background-image: {_icon(cls)};
}}""")
        # close: a red disc behind a white cross on hover, as most themes do
        rules.append(f"""{_BTN}.close:hover, {_BTN}.close:backdrop:hover,
{_BTN}.close:active, {_BTN}.close:backdrop:active {{
	color: #ffffff;
	background-image: {_icon(".close")}, radial-gradient(circle closest-side, {CLOSE_DOT} 92%, transparent 100%);
	background-size: {glyph}px {glyph}px, auto;
}}""")
    return "\n".join(rules)


_CSD_SEL = "window.csd:not(.popup):not(.tooltip):not(.solid-csd):not(.maximized):not(.fullscreen)"


def _compact_headerbar_css(T, button_sel):
    """Header bars of apps that draw their own: as close to T px as their
    contents allow (buttons lose their vertical padding)."""
    return f"""headerbar {{
	min-height: {T}px;
	padding-top: 0;
	padding-bottom: 0;
}}
{button_sel} {{
	min-height: 0;
	padding-top: 0;
	padding-bottom: 0;
	margin-top: 0;
	margin-bottom: 0;
}}"""


def csd_css(s, tb):
    """(gtk3, gtk4) CSS for apps that draw their own title bar (GNOME apps):
    a ring of the frame width around the window, without shifting the app's
    layout, and, with a set title bar height, compact header bars.  In the
    title bar's colour the ring takes the app's own header bar colour where
    the toolkit names it (libadwaita), since such apps ignore the GTK theme."""
    if not s.csd:
        return "", ""
    w, T = s.frame, s.title
    col, uncol = resolve_colors(s, tb)
    gtk3, gtk4 = [], []
    if w:
        gtk3.append(f"""{_CSD_SEL} > decoration {{
	box-shadow: 0 0 0 {w}px {col}, 0 8px 8px 0 rgba(0, 0, 0, 0.35);
}}
{_CSD_SEL} > decoration:backdrop {{
	box-shadow: 0 0 0 {w}px {uncol}, 0 5px 5px 0 rgba(0, 0, 0, 0.35);
}}""")
        col4 = f"var(--headerbar-bg-color, {col})" if s.color == TITLEBAR else col
        uncol4 = f"var(--headerbar-backdrop-color, {uncol})" if s.unfocused == TITLEBAR else uncol
        gtk4.append(f"""{_CSD_SEL} {{
	box-shadow: 0 0 0 {w}px {col4}, 0 8px 8px 0 rgba(0, 0, 0, 0.35);
}}
{_CSD_SEL}:backdrop {{
	box-shadow: 0 0 0 {w}px {uncol4}, 0 5px 5px 0 rgba(0, 0, 0, 0.35);
}}""")
    if T:
        gtk3.append(_compact_headerbar_css(T, "headerbar button"))
        gtk4.append(_compact_headerbar_css(
            T, "headerbar button, headerbar menubutton > button, headerbar windowcontrols > button"))
    wrap = lambda parts: f"{BEGIN_MARK}\n" + "\n".join(parts) + f"\n{END_MARK}\n" if parts else ""
    return wrap(gtk3), wrap(gtk4)


def strip_managed(text):
    """Remove any Framejamb block from a user CSS file's text."""
    text = re.sub(re.escape(BEGIN_MARK) + r".*?" + re.escape(END_MARK) + r"\n?", "", text, flags=re.S)
    return re.sub(r"\n{3,}", "\n\n", text)


def with_managed(text, block):
    text = strip_managed(text).rstrip("\n")
    if not block:
        return text + "\n" if text else ""
    return (text + "\n\n" if text else "") + block

