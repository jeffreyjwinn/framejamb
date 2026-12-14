"""Films the website demo of Framejamb on a real Cinnamon desktop (Xvfb, in WSL Debian or on Debian itself), then
edits it into one captioned, silent 1080p video: final/framejamb-demo.mp4, .webm and a poster.

  sudo tools/demo/setup.sh                 once: Cinnamon, the demo user "alex", Framejamb from this checkout
  python demo.py                           start the session, film every scene, stop the session, edit
  python demo.py --film-only               only film
  python demo.py --edit-only               re-edit the last filming

Filming is done by film.py, inside the session, as the demo user: it moves the real mouse with xdotool, finds the
widgets with AT-SPI, and records each scene with ffmpeg (x11grab). The captions, title and end card are drawn
here with Playwright (Microsoft Edge on Windows, Chromium elsewhere) and composited by ffmpeg."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "scenes"
FINAL = HERE / "final"
NAME = "framejamb-demo"
W, H = 1920, 1080
ACCENT = "#e8457a"              # from Framejamb's icon
ICON = HERE.parent.parent / "data" / "io.github.jeffreyjwinn.Framejamb.svg"
ON_WINDOWS = os.name == "nt"
DISTRO = os.environ.get("FRAMEJAMB_DEMO_DISTRO", "Debian")
REC = "/tmp/framejamb-demo-rec"        # where film.py writes, inside Linux
TRIM = 0.5                              # x11grab's first moments


# ------------------------------------------------------------------ filming
def linux(cmd, root=True):
    """Run a shell command on the Linux side (WSL on Windows)."""
    if ON_WINDOWS:
        return subprocess.run(["wsl", "-d", DISTRO, "-u", "root" if root else "alex", "--", "bash", "-c", cmd], check=True)
    return subprocess.run(["sudo", "bash", "-c", cmd] if root else ["bash", "-c", cmd], check=True)


def lpath(p):
    if not ON_WINDOWS:
        return str(p)
    return subprocess.run(["wsl", "-d", DISTRO, "--", "wslpath", "-a", str(p).replace("\\", "/")],
                          capture_output=True, text=True, check=True).stdout.strip()


def film():
    demo = lpath(HERE)
    linux(f"bash '{demo}/session.sh' start")
    try:
        linux(f"rm -rf {REC}; install -d -o alex -g alex {REC}; cd /; "
              f"bash '{demo}/as-demo-user.sh' python3 '{demo}/film.py' {REC}")
    finally:
        linux(f"bash '{demo}/session.sh' stop")
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    linux(f"cp -r {REC}/. '{lpath(OUT)}/'")


# ---------------------------------------------------------- captions and cards
CAP_CSS = f"""
  html,body{{margin:0;background:transparent;}}
  #cap{{position:fixed;left:50%;bottom:46px;transform:translateX(-50%);max-width:1340px;padding:18px 30px 18px 26px;
    border-radius:16px;background:rgba(29,36,51,.92);color:#fff;font:600 31px/1.3 "Segoe UI",system-ui,sans-serif;
    letter-spacing:-.2px;box-shadow:0 10px 40px rgba(0,0,0,.28);border-left:6px solid {ACCENT};white-space:nowrap;}}
  #cap small{{display:block;font-weight:400;font-size:22px;color:#dfe4ee;margin-top:4px;}}"""


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def card_html(kind):
    icon = ICON.read_text(encoding="utf-8").split("?>", 1)[-1]
    line = ("Choose how thick your window frames are, on the Cinnamon desktop." if kind == "title"
            else "Frame width, title bar height, title text and frame colour, on any theme.")
    foot = "" if kind == "title" else '<div class="url">Free and open source · for Cinnamon on Linux</div>'
    wrap = "" if kind == "bg" else f"""<div class="wrap"><div class="lock">{icon}<b>Framejamb</b></div><p>{line}</p>{foot}</div>"""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
      html,body{{margin:0;height:100%;}}
      body{{display:grid;place-items:center;font-family:"Segoe UI",system-ui,sans-serif;
        background:radial-gradient(1200px 700px at 18% 12%, #ffe3d1 0%, transparent 60%),
                   radial-gradient(1100px 800px at 85% 90%, #e5dcff 0%, transparent 60%), #f6f3f7;}}
      .wrap{{text-align:center;}}
      .lock{{display:inline-flex;align-items:center;gap:34px}}
      .lock svg{{width:150px;height:150px;filter:drop-shadow(0 12px 30px rgba(42,16,80,.25))}}
      .lock b{{font-size:120px;font-weight:700;color:#1d2433;letter-spacing:-3px}}
      p{{font-size:42px;color:#1d2433;margin:40px 0 0;font-weight:500;letter-spacing:-.4px;}}
      .url{{display:inline-block;margin-top:40px;font-size:32px;font-weight:600;color:#fff;background:#1d2433;
        padding:14px 34px;border-radius:999px;}}
    </style></head><body>{wrap}</body></html>"""


def draw(captions):
    """PNG files: one per distinct caption (transparent), and the cards."""
    from playwright.sync_api import sync_playwright
    art = OUT / "art"
    shutil.rmtree(art, ignore_errors=True)
    art.mkdir()
    files = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge") if ON_WINDOWS else pw.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H})
        for kind in ("bg", "title", "end"):
            pg.set_content(card_html(kind))
            pg.screenshot(path=str(art / f"card-{kind}.png"))
        for i, (text, sub) in enumerate(captions):
            small = f"<small>{esc(sub)}</small>" if sub else ""
            pg.set_content(f'<html><head><style>{CAP_CSS}</style></head><body><div id="cap">{esc(text)}{small}</div></body></html>')
            box = pg.locator("#cap").bounding_box()
            if box["width"] > 1700:
                print(f"  caption too wide ({box['width']:.0f} px): {text}")
            f = art / f"cap-{i:02d}.png"
            pg.screenshot(path=str(f), omit_background=True)
            files[(text, sub)] = f
        b.close()
    return files


# -------------------------------------------------------------------- editing
def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def duration(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                 "default=nw=1:nk=1", str(p)], capture_output=True, text=True).stdout)


def check_decodes(*paths):
    """Stop if any file does not decode cleanly (a damaged recording or encode)."""
    for p in paths:
        err = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "null", "-"],
                             capture_output=True, text=True).stderr.strip()
        if err:
            sys.exit(f"demo: {p.name} does not decode cleanly:\n" + "\n".join(err.splitlines()[:5]))


def card_clip(art, kind, hold, dst, fade_in=True):
    """The card over its plain background, fading in (the title card shows at once: the first frame is the
    video's thumbnail wherever no poster is set)."""
    fade = "fade=in:st=0.15:d=0.9:alpha=1," if fade_in else ""
    ff("-loop", "1", "-t", hold, "-i", art / "card-bg.png", "-loop", "1", "-t", hold, "-i", art / f"card-{kind}.png",
       "-filter_complex", f"[1:v]format=yuva420p,{fade}null[c];[0:v][c]overlay,fps=30,format=yuv420p[v]",
       "-map", "[v]", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-an", dst)


def scene_clip(scene, capfiles, dst):
    """Trim the scene, apply its zoom (if any), and lay its captions over it with short fades."""
    src = OUT / scene["file"]
    end = scene.get("end") or duration(src)
    length = end - TRIM
    inputs, chain = ["-ss", f"{TRIM}", "-t", f"{length:.3f}", "-i", str(src)], []
    v = "[0:v]"
    z = scene.get("zoom")      # [t_on, t_off, x, y, w, h]: ease into a region of the screen and back out
    if z:
        t0, t1, zx, zy, zw, zh = z
        t0, t1, e = t0 - TRIM, t1 - TRIM, 0.8
        k = (f"if(lt(it,{t0}),0,if(lt(it,{t0 + e}),(1-cos(PI*(it-{t0})/{e}))/2,if(lt(it,{t1 - e}),1,"
             f"if(lt(it,{t1}),(1+cos(PI*(it-{t1 - e})/{e}))/2,0))))")
        Z = W / zw
        zoom = f"(1+{Z - 1:.4f}*{k})"
        # the visible region moves in a straight line from the whole screen to the target; the input is doubled
        # first so that the region's position is rounded to half pixels (no shaking)
        x = f"2*{zx}*(1-1/{zoom})/{1 - 1 / Z:.6f}"
        y = f"2*{zy}*(1-1/{zoom})/{1 - 1 / Z:.6f}"
        chain.append(f"{v}setpts=PTS-STARTPTS,scale={2 * W}:{2 * H}:flags=lanczos,"
                     f"zoompan=z='{zoom}':x='{x}':y='{y}':d=1:s={W}x{H}:fps=30,setsar=1[z]")
        v = "[z]"
    for i, (text, sub, on, off) in enumerate(scene["captions"], start=1):
        on, off = max(on - TRIM, 0), min((off if off is not None else end) - TRIM, length)
        d = off - on
        inputs += ["-loop", "1", "-t", f"{d:.3f}", "-i", str(capfiles[(text, sub)])]
        chain.append(f"[{i}:v]format=yuva420p,fade=in:st=0:d=0.35:alpha=1,fade=out:st={max(d - 0.35, 0):.3f}:d=0.35:alpha=1,"
                     f"setpts=PTS+{on:.3f}/TB[c{i}]")
        chain.append(f"{v}[c{i}]overlay=eof_action=pass[o{i}]")
        v = f"[o{i}]"
    chain.append(f"{v}fps=30,format=yuv420p[v]")
    ff(*inputs, "-filter_complex", ";".join(chain), "-map", "[v]", "-t", f"{length:.3f}",
       "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-an", dst)


def edit():
    scenes = json.loads((OUT / "scenes.json").read_text())
    check_decodes(*(OUT / s["file"] for s in scenes))
    caps = list(dict.fromkeys((c[0], c[1]) for s in scenes for c in s["captions"]))
    capfiles = {k: v for k, v in draw(caps).items()}
    art = OUT / "art"
    FINAL.mkdir(exist_ok=True)
    parts = [OUT / "00-title.mp4"]
    card_clip(art, "title", 3.3, parts[0], fade_in=False)
    for s in scenes:
        dst = OUT / f"{s['name']}.mp4"
        scene_clip(s, capfiles, dst)
        parts.append(dst)
    parts.append(OUT / "99-end.mp4")
    card_clip(art, "end", 4.0, parts[-1])

    durs = [duration(p) for p in parts]
    fade = 0.45
    inputs = sum((["-i", str(p)] for p in parts), [])
    chain, last, offset = [], "[0:v]", 0.0
    for i in range(1, len(parts)):
        offset += durs[i - 1] - fade
        out = f"[x{i}]" if i < len(parts) - 1 else "[v]"
        chain.append(f"{last}[{i}:v]xfade=transition=fade:duration={fade}:offset={offset:.3f}{out}")
        last = out
    master = FINAL / f"{NAME}.mp4"
    ff(*inputs, "-filter_complex", ";".join(chain), "-map", "[v]", "-c:v", "libx264", "-profile:v", "high",
       "-preset", "slow", "-crf", os.environ.get("CRF", "22"), "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", master)
    ff("-i", master, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "36", "-row-mt", "1", "-deadline", "good",
       "-cpu-used", "4", "-an", FINAL / f"{NAME}.webm")
    # the poster: late in the colour scene (an orange frame, on the editor and the settings window)
    i = next((k for k, p in enumerate(parts) if p.stem.endswith("colour")), 1)
    poster_at = sum(durs[:i]) - i * fade + durs[i] * 0.8
    ff("-ss", f"{poster_at:.2f}", "-i", master, "-frames:v", "1", "-q:v", "2", FINAL / f"{NAME}-poster.jpg")
    check_decodes(master, FINAL / f"{NAME}.webm")
    print(f"demo: {duration(master):.1f} s ->",
          ", ".join(f"{f.name} ({f.stat().st_size / 1e6:.1f} MB)" for f in sorted(FINAL.iterdir())))


if __name__ == "__main__":
    if "--edit-only" not in sys.argv:
        film()
    if "--film-only" not in sys.argv:
        edit()
