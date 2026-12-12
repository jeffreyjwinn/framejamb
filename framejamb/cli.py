"""Command line: ``framejamb`` with no arguments opens the settings window."""

import argparse
import sys

from . import APP_NAME, __version__, model


def _color(v):
    v = v.strip()
    if v.lower() in ("titlebar", "title", "auto"):
        return model.TITLEBAR
    if not v.startswith("#"):
        v = "#" + v
    if not model.HEX_RE.match(v):
        raise argparse.ArgumentTypeError(f"expected #RRGGBB or 'titlebar', got {v!r}")
    return v.lower()


def _title(v):
    if v.lower() in ("default", "theme", "0"):
        return 0
    try:
        return int(v)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected pixels or 'default', got {v!r}")


def _font(v):
    if v.lower() in ("default", "system"):
        return "default"
    if v.lower() == model.FIT:
        return model.FIT
    try:
        return float(v)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected points or 'default', got {v!r}")


def build_parser():
    p = argparse.ArgumentParser(
        prog="framejamb",
        description=f"{APP_NAME}: adjust the window frame on the Cinnamon desktop. "
                    "With no command, opens the settings window.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command")

    a = sub.add_parser("apply", help="apply frame settings (unset options keep their last value)")
    a.add_argument("--frame", type=int, metavar="PX",
                   help=f"frame width on every side, {model.FRAME_MIN}-{model.FRAME_MAX}")
    a.add_argument("--title", type=_title, metavar="PX|default",
                   help=f"title bar height, {model.TITLE_MIN}-{model.TITLE_MAX}, or 'default'")
    a.add_argument("--title-font-size", type=_font, metavar="PT|fit|default",
                   help="size of the window title text; 'fit' shrinks it to fit the title bar; "
                        "'default' leaves the system font alone")
    a.add_argument("--color", type=_color, metavar="#RRGGBB|titlebar",
                   help="frame colour of the focused window")
    a.add_argument("--unfocused", type=_color, metavar="#RRGGBB|titlebar",
                   help="frame colour of other windows")
    a.add_argument("--base", metavar="THEME", help="GTK theme to build on")
    a.add_argument("--csd", action=argparse.BooleanOptionalAction, default=None,
                   help="also frame apps that draw their own title bar")

    sub.add_parser("status", help="show the current state")
    sub.add_parser("revert", help="restore the theme and title font from before Framejamb")
    sub.add_parser("themes", help="list themes that can be used as a base")
    sub.add_parser("gui", help="open the settings window (the default)")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command in (None, "gui"):
        from . import gui
        return gui.main()

    from . import desktop
    try:
        desktop.check_environment()
    except desktop.NotCinnamon as e:
        print(f"framejamb: {e}", file=sys.stderr)
        return 2

    if args.command == "themes":
        print("\n".join(desktop.base_themes()))
        return 0

    if args.command == "status":
        st = desktop.status()
        s = st["settings"]
        print(f"GTK theme      : {st['gtk_theme']}")
        print(f"window theme   : {st['wm_theme']}")
        print(f"title font     : {st['titlebar_font']}")
        if not st["applied"]:
            print("framejamb      : not applied")
            return 0
        print(f"frame          : {s['frame']} px")
        print(f"title bar      : {str(s['title']) + ' px' if s['title'] else 'theme default'}")
        print(f"colours        : focused {s['color']}, others {s['unfocused']}")
        print(f"base theme     : {s['base']}")
        print(f"own-titlebar   : {'framed' if s['csd'] else 'left alone'}")
        o = st["original"] or {}
        font = f" and title font {o.get('titlebar_font')}" if st["font_managed"] else ""
        print(f"revert restores: theme {o.get('gtk_theme')}{font}")
        return 0

    if args.command == "revert":
        ok, msg = desktop.revert_blocking()
        print(msg)
        return 0 if ok else 1

    # apply
    s = desktop.current_settings()
    for field in ("frame", "title", "color", "unfocused", "base", "csd"):
        v = getattr(args, field)
        if v is not None:
            setattr(s, field, v)
    if args.title_font_size is not None:
        s.title_font_size = None if args.title_font_size == "default" else args.title_font_size
    try:
        ok, msg = desktop.apply_blocking(s)
    except model.SettingsError as e:
        print(f"framejamb: {e}", file=sys.stderr)
        return 2
    title = f"{s.title} px" if s.title else "theme default"
    print(f"frame {s.frame} px, title bar {title}, base {s.base}: {msg}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
