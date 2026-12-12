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
    a.add_argument("--csd", action=argparse.BooleanOptionalAction, default=None,
                   help="also frame apps that draw their own title bar")
    a.add_argument("--at-login", action=argparse.BooleanOptionalAction, default=None,
                   help="apply the frame when you log in (the default); with --no-at-login "
                        "it is applied only once you open Framejamb")

    sub.add_parser("status", help="show the current state")
    sub.add_parser("revert", help="turn Framejamb off: the theme's own frames and title font")
    sub.add_parser("refresh", help="rebuild the frame for the current theme "
                                   "(run by the Cinnamon extension when the theme changes)")
    sub.add_parser("suspend", help="turn the frame off until Framejamb is next opened "
                                   "(run by the Cinnamon extension at login with --no-at-login)")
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

    if args.command == "status":
        st = desktop.status()
        s = st["settings"]
        ext = ("enabled" if st["extension_enabled"] else "installed, not enabled") \
            if st["extension_installed"] else "NOT INSTALLED"
        print(f"theme          : {st['gtk_theme']}")
        print(f"title font     : {st['titlebar_font']}")
        print(f"extension      : {ext}")
        if not st["applied"]:
            print("framejamb      : " + ("off until opened (not applied at login)"
                                         if st["suspended"] else "off"))
            return 0
        print(f"frame          : {s['frame']} px")
        print(f"title bar      : {str(s['title']) + ' px' if s['title'] else 'theme default'}")
        print(f"colours        : focused {s['color']}, others {s['unfocused']}")
        print(f"own-titlebar   : {'framed' if s['csd'] else 'left alone'}")
        print(f"at login       : {'applied' if s.get('at_login', True) else 'not applied'}")
        if st["font_managed"]:
            print(f"revert restores: title font {(st['original'] or {}).get('titlebar_font')}")
        return 0

    try:
        if args.command == "revert":
            print(desktop.revert_now())
            return 0
        if args.command == "refresh":
            print(desktop.refresh())
            return 0
        if args.command == "suspend":
            print(desktop.suspend())
            return 0
    except RuntimeError as e:
        print(f"framejamb: {e}", file=sys.stderr)
        return 1

    # apply
    s = desktop.current_settings()
    for field in ("frame", "title", "color", "unfocused", "csd", "at_login"):
        v = getattr(args, field)
        if v is not None:
            setattr(s, field, v)
    if args.title_font_size is not None:
        s.title_font_size = None if args.title_font_size == "default" else args.title_font_size
    try:
        msg = desktop.apply_now(s)
    except model.SettingsError as e:
        print(f"framejamb: {e}", file=sys.stderr)
        return 2
    except RuntimeError as e:
        print(f"framejamb: {e}", file=sys.stderr)
        return 1
    title = f"{s.title} px" if s.title else "theme default"
    print(f"frame {s.frame} px, title bar {title}, on {desktop.current_theme()}: {msg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
