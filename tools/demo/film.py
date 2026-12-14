"""Films the Framejamb demo inside the running demo session (see session.sh), as the demo user:

  python3 film.py OUTDIR

Moves the real mouse with xdotool, finds widgets with AT-SPI, and records each scene with ffmpeg (x11grab) to
OUTDIR/NN-name.mkv. Writes OUTDIR/scenes.json: per scene its file, captions [text, sub, on, off] (seconds from the
start of its recording) and an optional zoom, for demo.py to edit."""
import json
import math
import os
import subprocess
import sys
import time

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/framejamb-demo-rec"
DISPLAY = os.environ.get("DISPLAY", ":77")
HOME = os.path.expanduser("~")

# where the windows go (client area: x, y, width, height)
PLUMA = (70, 90, 700, 400)
NEMO = (140, 600, 760, 270)
FJ_POS = (1090, 90)
CALC = (1440, 370, 380, 560)


def sh(*args, check=False):
    return subprocess.run(args, capture_output=True, text=True, check=check).stdout.strip()


def bg(*args):
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, cwd=HOME)


def pause(s):
    time.sleep(s)


# ----------------------------------------------------------------- the mouse
def mouse():
    out = dict(kv.split(":") for kv in sh("xdotool", "getmouselocation").split()[:2])
    return int(out["x"]), int(out["y"])


def move(x, y, dur=0.6):
    """Glide the pointer to (x, y), easing in and out."""
    x0, y0 = mouse()
    start = time.time()
    while True:                     # by the clock: each xdotool call takes a while of its own
        f = min((time.time() - start) / dur, 1.0) if dur > 0 else 1.0
        k = (1 - math.cos(math.pi * f)) / 2
        sh("xdotool", "mousemove", str(round(x0 + (x - x0) * k)), str(round(y0 + (y - y0) * k)))
        if f >= 1.0:
            break
        time.sleep(1 / 90)


def click(x, y, dur=0.6, after=0.25):
    move(x, y, dur)
    pause(0.12)
    sh("xdotool", "click", "1")
    pause(after)


def drag_to(x, y, dur=0.7):
    """With the button held: glide to (x, y)."""
    move(x, y, dur)


def key(*keys):
    sh("xdotool", "key", *keys)


# ------------------------------------------------------------------ AT-SPI
def apps(name):
    d = Atspi.get_desktop(0)
    for i in range(d.get_child_count()):
        a = d.get_child_at_index(i)
        if a is not None and a.get_name() == name:
            yield a


def walk(a, depth=0):
    yield a
    if depth > 40:
        return
    for i in range(a.get_child_count()):
        c = a.get_child_at_index(i)
        if c is not None:
            yield from walk(c, depth + 1)


def find(app, role, name=None, timeout=10, where=None):
    """The first showing widget of ``role`` (and ``name``) in ``app``, waiting for it to appear."""
    end = time.time() + timeout
    while True:
        for a in apps(app):
            for w in walk(a):
                try:
                    if w.get_role_name() != role or (name is not None and w.get_name() != name):
                        continue
                    e = w.get_extents(Atspi.CoordType.SCREEN)
                    if e.width > 1 and e.x > -1000 and (where is None or where(e)):
                        return w
                except Exception:
                    continue
        if time.time() > end:
            raise RuntimeError(f"not found: {app} {role} {name!r}")
        time.sleep(0.25)


def box(w):
    e = w.get_extents(Atspi.CoordType.SCREEN)
    return e.x, e.y, e.width, e.height


def value_of(w):
    return w.get_value_iface().get_current_value()


def centre(w):
    x, y, ww, hh = box(w)
    return x + ww // 2, y + hh // 2


def click_on(w, dur=0.6, after=0.3, dx=None):
    x, y, ww, hh = box(w)
    click(x + (ww // 2 if dx is None else dx), y + hh // 2, dur, after)


# --------------------------------------------------------------- windows
def wid(title, exact=True, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        for line in sh("wmctrl", "-l").splitlines():
            parts = line.split(None, 3)
            if len(parts) == 4 and (parts[3] == title if exact else title in parts[3]):
                return parts[0]
        time.sleep(0.25)
    raise RuntimeError(f"no window {title!r}")


def place(title, x, y, w=-1, h=-1, exact=True):
    sh("wmctrl", "-i", "-r", wid(title, exact), "-e", f"0,{x},{y},{w},{h}")


def activate(title, exact=True):
    sh("wmctrl", "-i", "-a", wid(title, exact))


def close(title, exact=True):
    try:
        sh("wmctrl", "-i", "-c", wid(title, exact, timeout=2))
    except RuntimeError:
        pass


def frame_extents(title, exact=True):
    """The window's frame on screen: x, y, w, h (client geometry plus _NET_FRAME_EXTENTS)."""
    w = wid(title, exact)
    g = dict(l.split("=") for l in sh("xdotool", "getwindowgeometry", "--shell", str(int(w, 16))).splitlines())
    ext = sh("xprop", "-id", w, "_NET_FRAME_EXTENTS").split("=")[-1].replace(" ", "").split(",")
    left, right, top, bottom = (int(v) for v in ext) if len(ext) == 4 else (0, 0, 0, 0)
    x, y, ww, hh = int(g["X"]), int(g["Y"]), int(g["WIDTH"]), int(g["HEIGHT"])
    return x - left, y - top, ww + left + right, hh + top + bottom


# --------------------------------------------------------------- Framejamb
class FJ:
    APP = "framejamb"

    def row_y(self, label):
        return centre(find(self.APP, "label", label))[1]

    def slider(self, label):
        y = self.row_y(label)
        return find(self.APP, "slider", where=lambda e: e.y <= y <= e.y + e.height)

    def value(self, label):
        return value_of(self.slider(label))

    def set_slider(self, label, targets, hold=0.75, dur=0.7):
        """Drag the slider's knob to each of ``targets`` in turn, letting go at each so the frame is applied."""
        s = self.slider(label)
        val = s.get_value_iface()
        lo, hi = val.get_minimum_value(), val.get_maximum_value()
        r = 10                                    # the knob's radius: the range is inset by it
        first = True
        for v in targets:
            for attempt in range(2):              # a second, small drag if the first one fell short
                # grab afresh each time: as the frame changes, the window (and the slider) moves on screen
                x, y, w, h = self.settled(s)

                def px(value):
                    return round(x + r + (value - lo) / (hi - lo) * (w - 2 * r))
                cy = y + h // 2
                # press on the trough just beside the knob, on the side it is going: GTK moves the knob's centre
                # to the pointer and drags it from there, so where it ends up does not depend on hitting the
                # knob's exact centre
                cur = px(val.get_current_value())
                side = 1 if v > val.get_current_value() else -1
                move(min(max(cur + side * 16, x + r), x + w - r), cy, 0.7 if first else 0.25)
                first = False
                pause(0.12)
                sh("xdotool", "mousedown", "1")
                drag_to(px(v), cy, dur if attempt == 0 else 0.25)
                pause(0.1)
                sh("xdotool", "mouseup", "1")
                pause(hold)
                if abs(val.get_current_value() - v) < 0.5:
                    break
        if abs(val.get_current_value() - targets[-1]) >= 0.5:
            print(f"  {label}: wanted {targets[-1]}, got {val.get_current_value()}", flush=True)

    @staticmethod
    def settled(s, timeout=2.0):
        """The slider's place on screen, once it has stopped moving (the frame being applied moves the window)."""
        end = time.time() + timeout
        b0 = box(s)
        while time.time() < end:
            pause(0.15)
            b = box(s)
            if b == b0:
                return b
            b0 = b
        return b0

    def check(self, label):
        return find(self.APP, "check box", label)

    def checked(self, label):
        return self.check(label).get_state_set().contains(Atspi.StateType.CHECKED)

    def button(self, name):
        return find(self.APP, "button", name)


# --------------------------------------------------------------- recording
class Recorder:
    def __init__(self):
        os.makedirs(OUT, exist_ok=True)
        self.scenes = []
        self.n = 0

    def start(self, name):
        self.n += 1
        self.name = f"{self.n:02d}-{name}"
        self.file = f"{self.name}.mkv"
        self.caps = []
        self.zoom = None
        self.proc = None
        if os.environ.get("NOREC"):            # a rehearsal: a screenshot at the end of each scene instead
            self.t0 = time.time()
            print("scene", self.name, flush=True)
            return
        self.proc = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-draw_mouse", "1", "-framerate", "30",
             "-video_size", "1920x1080", "-i", f"{DISPLAY}.0", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12",
             "-pix_fmt", "yuv420p", os.path.join(OUT, self.file)], stdin=subprocess.PIPE)
        self.t0 = time.time() + 0.3            # x11grab's start-up
        pause(0.9)
        print("scene", self.name, flush=True)

    def t(self):
        return round(time.time() - self.t0, 3)

    def cap(self, text, sub=""):
        now = self.t()
        if self.caps and self.caps[-1][3] is None:
            self.caps[-1][3] = now
        if text:
            self.caps.append([text, sub, now, None])

    def zoom_to(self, x, y, w, h):
        self.zoom = [self.t(), None, x, y, w, h]

    def zoom_out(self):
        self.zoom[1] = self.t()

    def stop(self, tail=0.6):
        pause(tail)
        end = self.t()
        if self.proc:
            self.proc.communicate(b"q")
        else:
            sh("import", "-window", "root", os.path.join(OUT, self.name + ".png"))
        self.scenes.append({"name": self.name, "file": self.file, "end": end, "zoom": self.zoom,
                            "captions": [[a, b, on, off if off is not None else end] for a, b, on, off in self.caps]})
        with open(os.path.join(OUT, "scenes.json"), "w") as f:
            json.dump(self.scenes, f, indent=1)


# ------------------------------------------------------------------- scenes
def prepare():
    """The desktop before the first scene: a text editor and the file manager, on the theme's own frames."""
    for t in ("Framejamb", "System Settings", "Themes", "Calculator", "Pluma", "Documents"):
        for _ in range(3):
            close(t, exact=False)
    pause(1)
    sh("framejamb", "revert")
    sh("rm", "-rf", os.path.join(HOME, ".config", "framejamb"))     # start from the defaults
    sh("gsettings", "set", "org.cinnamon.desktop.interface", "gtk-theme", "Arc-Dark")
    bg("pluma", os.path.join(HOME, "Documents", "Shopping list.txt"))
    bg("nemo", os.path.join(HOME, "Documents"))
    pluma, nemo = "Shopping list.txt (~/Documents) - Pluma", "Documents"
    pause(4)
    place(nemo, *NEMO)
    place(pluma, *PLUMA)
    activate(pluma)
    move(1000, 700, 0.1)
    pause(1.0)
    # software rendering leaves faint traces of the windows' first places on the desktop: repaint it all
    for opt in ("centered", "zoom"):
        sh("gsettings", "set", "org.cinnamon.desktop.background", "picture-options", opt)
        pause(0.8)
    sh("xrefresh")
    pause(1.0)
    return pluma, nemo


def main():
    fj = FJ()
    rec = Recorder()
    pluma, nemo = prepare()

    # 1. Before: the theme's own frame
    rec.start("before")
    rec.cap("Most themes draw a thin window frame", "here Arc-Dark: no frame at the sides at all, and a fixed title bar")
    x, y, w, h = frame_extents(pluma)
    move(x + w - 2, y + h // 2, 1.0)
    pause(1.0)
    move(x + w // 2, y + h - 1, 0.9)
    pause(1.0)
    x, y, w, h = frame_extents(nemo)
    move(x + w - 1, y + h // 2, 0.9)
    pause(1.1)
    rec.stop()

    # 2. Open Framejamb from System Settings
    bg("cinnamon-settings")
    wid("System Settings")
    pause(2.5)
    rec.start("open")
    rec.cap("Framejamb is in System Settings, under Appearance", "or in the menu, under Preferences")
    icon = framejamb_icon()
    move(*centre(icon), 0.9)
    pause(0.9)
    click_on(icon, 0.2)
    wid("Framejamb")
    pause(0.6)
    close("System Settings")
    place("Framejamb", *FJ_POS)
    pause(0.8)
    activate("Framejamb")
    pause(1.6)
    rec.stop()

    # 3. Frame width, live
    rec.start("width")
    rec.cap("Drag Frame width: every open window follows", "0 to 100 px on every side, applied as you adjust")
    pause(0.4)
    fj.set_slider("Frame width", [15, 30])
    pause(0.6)
    fj.set_slider("Frame width", [20], hold=1.0)
    pause(0.6)
    rec.stop()

    # 4. Title bar height
    rec.start("titlebar")
    rec.cap("Title bar height, from 5 to 100 px", "or keep the theme's own")
    click_on(fj.check("Theme default"), 0.8, 0.9, dx=10)
    fj.set_slider("Title bar height", [40, 50], hold=1.0)
    pause(1.0)
    rec.stop()

    # 5. Title text size
    rec.start("titletext")
    rec.cap("Title text size", "the system's, a size you pick, or shrunk to fit the title bar")
    fj.set_slider("Title text size", [12, 14], hold=1.0)
    x, y, w, h = frame_extents("Framejamb")
    move(x + w // 2, y + h - 60, 0.6)          # off the slider, before its tooltip shows
    pause(0.6)
    rec.stop()

    # 6. Frame colour
    rec.start("colour")
    rec.cap("Frame colour: the title bar's own, for one solid frame", "or colours you pick, for the focused window and the others")
    pause(0.9)
    click_on(fj.check("Same as the title bar (one solid frame)"), 0.8, 0.6, dx=10)
    focused = find(fj.APP, "button", "", where=lambda e: abs(e.y - fj.row_y("Focused window") + e.height // 2) < 20 and e.width < 60)
    click_on(focused, 0.7, 1.0)
    pick_colour("Orange")
    pause(1.4)
    x, y, w, h = frame_extents(pluma)
    click(x + w // 2, y + h // 2 + 40, 0.9, 1.6)            # focus the editor: its frame takes the colour
    activate("Framejamb")
    pause(0.9)
    rec.stop()

    # 7. Another theme: the frame follows
    click_on(fj.check("Same as the title bar (one solid frame)"), 0.3, 0.8, dx=10)
    bg("cinnamon-settings", "themes")
    wid("Themes")
    pause(2.5)
    rec.start("theme")
    rec.cap("Switch theme in System Settings: the frame follows")
    apps_btn = find("cinnamon-settings.py", "button", "Arc-Dark", timeout=20)
    click_on(apps_btn, 0.9, 1.0)
    arc = find("cinnamon-settings.py", "menu item", "Arc", timeout=5)
    click_on(arc, 0.8, 0.3)
    pause(2.6)
    rec.stop()
    close("Themes")

    # 8. GNOME apps draw their own title bar: they get a frame too
    # launched and placed off camera: under software rendering the screen keeps showing a just-moved GTK4
    # window where it first appeared until something repaints, so force a repaint after placing it
    bg("gnome-calculator")
    wid("Calculator")
    pause(1.5)
    place("Calculator", *CALC)
    pause(0.8)
    sh("xrefresh")
    pause(0.8)
    rec.start("calculator")
    rec.cap("Apps that draw their own title bar get a frame too", "like Calculator, in its own title bar colour")
    pause(1.0)
    x, y, w, h = frame_extents("Calculator")   # (its window includes a margin for the shadow)
    move(x + w // 2, y + h // 2, 0.9)
    pause(2.0)
    rec.stop()
    close("Calculator")

    # 9. A tiny title bar: the buttons become symbols
    activate("Framejamb")
    pause(0.6)
    rec.start("tiny")
    rec.cap("A tiny title bar? The buttons become plain − □ × symbols", "scaled to fit; the title text shrinks to fit too")
    fj.set_slider("Frame width", [10], hold=0.5)
    fj.set_slider("Title bar height", [15, 5], hold=0.6)
    combo = find(fj.APP, "combo box", None, where=lambda e: abs(e.y + e.height // 2 - fj.row_y("Title text size")) < 15)
    click_on(combo, 0.6, 0.6)
    click_on(find(fj.APP, "menu item", "Fit to title bar", timeout=5), 0.4, 0.8)
    x, y, w, h = frame_extents(pluma)
    zw, zh = 640, 360
    rec.zoom_to(max(x + w - zw + 40, 0), max(y - 60, 0), zw, zh)
    move(x + w - 40, y + 8, 1.0)
    pause(2.4)
    rec.zoom_out()
    pause(0.9)
    rec.stop()

    # 10. Revert
    rec.start("revert")
    rec.cap("Revert puts the theme's own frames back", "and your title font as it was")
    pause(0.6)
    click_on(fj.button("Revert to original"), 0.9, 2.4)
    rec.stop(1.0)

    # tidy up for the next take
    sh("framejamb", "revert")
    print("filmed", len(rec.scenes), "scenes", flush=True)


def framejamb_icon():
    """System Settings' Appearance section: its icons are unnamed, in alphabetical order:
    Backgrounds, Effects, Font Selection, Framejamb, Themes."""
    head = find("cinnamon-settings.py", "label", "Appearance", timeout=20)
    hy = box(head)[1]
    end = time.time() + 10
    while time.time() < end:
        icons = []
        for a in apps("cinnamon-settings.py"):
            for w in walk(a):
                try:
                    if w.get_role_name() == "icon" and w.get_extents(Atspi.CoordType.SCREEN).width >= 60:
                        e = w.get_extents(Atspi.CoordType.SCREEN)
                        if hy < e.y < hy + 140:
                            icons.append((e.x, w))
                except Exception:
                    continue
        if len(icons) >= 5:
            return sorted(icons, key=lambda t: t[0])[3][1]
        time.sleep(0.3)
    raise RuntimeError("Framejamb's icon not found in System Settings")


def pick_colour(*names):
    """In GTK's colour chooser: click the first swatch found by name, then Select."""
    for n in names:
        try:
            sw = find(FJ.APP, "radio button", n, timeout=2)
            break
        except RuntimeError:
            continue
    else:
        raise RuntimeError("no colour swatch found")
    click_on(sw, 0.8, 0.6)
    click_on(find(FJ.APP, "button", "Select", timeout=3), 0.6, 0.4)


if __name__ == "__main__":
    main()
