"""Read a theme's title bar style, exactly as Muffin builds it.

Run as a separate process (see desktop.probe_titlebar): a GtkStyleContext
always includes the screen's current GTK theme, which after the first apply is
Framejamb's own generated theme.  Probing in-process would add the previous
frame to the "base" padding on every apply.  With GTK_THEME set to the base
theme, the screen's theme *is* the base, so nothing leaks in.
"""

import json
import sys

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402


def _hex(rgba):
    return "#%02x%02x%02x" % tuple(round(v * 255) for v in (rgba.red, rgba.green, rgba.blue))


def probe(theme):
    provider = Gtk.CssProvider.get_named(theme, None)

    def ctx(parent, gtype, name, *classes):
        path = parent.get_path().copy() if parent else Gtk.WidgetPath()
        i = path.append_type(gtype)
        path.iter_set_object_name(i, name)
        for c in classes:
            path.iter_add_class(i, c)
        c = Gtk.StyleContext()
        c.set_parent(parent)
        c.set_path(path)
        c.add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_SETTINGS)
        return c

    # the same node chain as meta_theme_create_style_info() in Muffin
    win = ctx(None, Gtk.Window, "window", "background", "ssd")
    dec = ctx(win, Gtk.Widget, "decoration")
    bar = ctx(dec, Gtk.HeaderBar, "headerbar", "titlebar", "horizontal", "default-decoration")

    st = Gtk.StateFlags.DIR_LTR
    bar.set_state(st)
    pad, brd = bar.get_padding(st), bar.get_border(st)
    out = {
        "color": _hex(bar.get_property("background-color", st)),
        "padding": [pad.top + brd.top, pad.right + brd.right,
                    pad.bottom + brd.bottom, pad.left + brd.left],
        "border_radius": int(bar.get_property("border-radius", st) or 0),
    }
    label = ctx(bar, Gtk.Label, "label", "title")
    label.set_state(st)
    out["text_color"] = _hex(label.get_property("color", st))
    bd = st | Gtk.StateFlags.BACKDROP
    for c in (win, dec, bar, label):
        c.set_state(bd)
    out["backdrop_color"] = _hex(bar.get_property("background-color", bd))
    out["text_backdrop_color"] = _hex(label.get_property("color", bd))
    return out


if __name__ == "__main__":
    json.dump(probe(sys.argv[1]), sys.stdout)
