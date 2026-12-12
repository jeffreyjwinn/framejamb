# Framejamb

Adjust the window frame on the **Cinnamon** desktop: how thick the frame is around
each window, how tall the title bar is, and what colour the frame is.

![Framejamb settings window](docs/screenshot.png)

Cinnamon's own settings can't do this. Cinnamon 6's window manager (Muffin) no longer
reads window-border themes, so the "Window borders" option has no effect on frame
size. Framejamb builds a small theme on top of the GTK theme you already use and
switches to it. Changes apply live as you move the sliders.

## Features

- **Frame width**, 0–100 px on every side of the app's area
- **Title bar height**, 5–100 px or the theme's own; when there is less than
  16 px for the window buttons they become small symbols: a dash to minimise, a
  ring to maximise and a red dot to close
- **Title text size**: the system's, a size you pick, or shrunk to fit the title bar
  (with a frame in the title bar's colour, frame and bar count as one band)
- **Frame colour**: the title bar's colour (one solid frame) or any colours you pick
  for focused and other windows
- Works on top of any GTK 3 theme (tested with Arc, Adapta and Orchis)
- Optionally gives apps that draw their own title bar (GNOME apps) a matching edge
- **Revert** restores your theme and title font exactly as they were
- A command-line interface for scripts

The sliders move in 5 px steps; the number boxes accept any value.

## Requirements

- Cinnamon 6.x on X11 (developed on Cinnamon 6.4 / Muffin 6.4.1)
- Python 3.10+, PyGObject, GTK 3

These are already installed on Linux Mint 21+ and on Debian or Ubuntu systems
running Cinnamon.

## Install

**Debian, Ubuntu, Linux Mint**: download the `.deb` from the
[releases page](https://github.com/framejamb/framejamb/releases), then:

```sh
sudo apt install ./framejamb_0.1.0_all.deb
```

**From source**:

```sh
make install PREFIX=~/.local      # just for you
sudo make install                 # for everyone, into /usr/local
```

Then open **Framejamb** from the menu, or run `framejamb`.

## Command line

```sh
framejamb                                   # open the settings window
framejamb apply --frame 10 --title 36       # 10 px frame, 36 px title bar
framejamb apply --frame 0 --title 10 --title-font-size fit
framejamb apply --color '#5294e2' --unfocused '#2b303b'
framejamb apply --color titlebar --unfocused titlebar
framejamb apply --base Orchis-Dark
framejamb status
framejamb revert
```

Options left out of `apply` keep their last value. See `man framejamb`.

## How it works

Muffin takes frame geometry from the GTK theme's CSS: the `window.ssd decoration`
node sets the sides and bottom, and `headerbar.titlebar` sets the title bar.
Framejamb:

1. reads the base theme's title bar colours and padding through GTK, the same way
   Muffin does;
2. writes a theme such as `~/.local/share/themes/Arc-Dark (Framejamb 3)` that
   links to every file of
   the base theme and appends a short stylesheet;
3. switches to it.

Two details make this reliable:

- **A new theme name every time.** Muffin caches stylesheets by theme name, so
  every apply uses a name that has never been loaded (the number goes up).
  Only the latest one is kept, so Cinnamon's theme list shows a single entry.
- **A two-step switch.** Muffin reloads when the GTK theme setting changes, but
  reads the theme name from XSETTINGS, which another process updates from the same
  setting. Muffin usually wins that race and reloads the old theme. So Framejamb
  sets one name, waits for XSETTINGS to catch up, then sets a second name for the
  same files. Muffin's second reload is correct whichever name it reads. The
  first name is a temporary link, removed once the switch is done.

Files Framejamb writes:

| Path | What |
| --- | --- |
| `~/.local/share/themes/<base> (Framejamb N)` | the generated theme (replaced on each apply) |
| `~/.config/framejamb/state.json` | your settings, and what to restore |
| `~/.config/gtk-3.0/gtk.css`, `~/.config/gtk-4.0/gtk.css` | a marked block for apps that draw their own title bar; nothing else in these files is changed |

`framejamb revert` removes all of these and restores your previous theme.

## Limitations

- **X11 only.** Cinnamon's Wayland session has not been tested.
- Apps that draw their own title bar (most GNOME apps) get a matching edge, but
  their title bar height can't be changed this way.
- Muffin can't draw a theme's window buttons in less than 16 px (it never scales
  them below the 16 px icon size). With a frame in the title bar's colour, the
  buttons use the whole band, frame and bar together; when that band (or the bar
  alone, with a separate frame colour) is under 16 px, Framejamb draws the
  buttons as symbols that fill it: a dash to minimise, a ring to maximise, a red
  dot to close and a plain dot for the window menu.
- Changing the GTK theme in Cinnamon's settings replaces Framejamb's theme. Apply
  again, or pick the new theme as Framejamb's base.

## Development

```sh
make test     # unit tests
make run      # run from the source tree
make deb      # build dist/framejamb_<version>_all.deb (no root needed)
make lint     # build and run lintian
```

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
