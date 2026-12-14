# The website demo

Makes `final/framejamb-demo.mp4` (1080p, H.264, silent, captioned, about 90 seconds), a `.webm` (VP9) and a poster
image, filmed on a real Cinnamon 6.4 desktop running on Xvfb: no real user, machine or files.

- **The machine** (`setup.sh`): Debian 13 (trixie), or WSL Debian on Windows. Installs Cinnamon, Xvfb, ffmpeg,
  xdotool, the Arc and Papirus themes, Pluma, Nemo and Calculator; creates the demo user `alex` (Alex Morgan) with a
  made-up `Documents` folder and a plain wallpaper; and installs Framejamb from this checkout with `PREFIX=/usr`, so it
  has its System Settings entry.
- **The session** (`session.sh`, `session-inner.sh`): Xvfb on `:77` at 1920x1080 and a full Cinnamon session for
  `alex`, with a clean environment and the hostname `studio` (in its own UTS namespace), so the real machine's name
  never shows in a window title. Each start resets Framejamb, the theme (Arc-Dark) and the desktop settings.
  `as-demo-user.sh` runs a command inside it.
- **The filming** (`film.py`, run inside the session): moves the real pointer with xdotool, finds widgets with AT-SPI,
  and records each scene with ffmpeg's x11grab. Scenes: the theme's own thin frame; Framejamb opened from System
  Settings › Appearance; Frame width dragged, every window following live; title bar height; title text size; frame
  colour as the title bar's vs. a picked colour; switching theme in System Settings (Arc-Dark to Arc); Calculator (a
  GNOME app with its own title bar) getting a frame; a 5 px title bar with − □ × symbols (zoomed in); Revert.
  `NOREC=1` rehearses instead: a screenshot at the end of each scene, nothing recorded.
- **The edit** (`demo.py`): captions, title and end card drawn with Playwright (Microsoft Edge on Windows, Chromium
  elsewhere), laid over the scenes with ffmpeg, joined with short fades.

```
sudo tools/demo/setup.sh            # once (from WSL: wsl -d Debian -u root -- bash tools/demo/setup.sh)
python demo.py                      # start the session, film, stop the session, edit
python demo.py --film-only          # or only film
python demo.py --edit-only          # re-edit the last filming
```

Needs `pip install playwright` and ffmpeg on the PATH of the machine that edits. On Windows, `demo.py` films through
`wsl -d Debian` (set `FRAMEJAMB_DEMO_DISTRO` for another distribution). Software rendering (llvmpipe) is enough.

To undo the setup: `sudo make uninstall PREFIX=/usr` and `sudo userdel -r alex`.
