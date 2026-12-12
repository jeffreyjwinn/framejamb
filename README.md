# Framejamb

Adjust the window frame on the **Cinnamon** desktop: how thick the frame is around
each window, how tall the title bar is, and what colour the frame is.

![The Framejamb settings window](docs/screenshots/settings.png)

Cinnamon's own settings can't do this. Cinnamon 6's window manager (Muffin) no longer
reads window-border themes, so the "Window borders" option has no effect on frame
size. Framejamb is not a theme: it works on top of whatever theme you choose in
System Settings › Themes, and follows when you change it. Changes apply live as
you move the sliders.

Once installed, Framejamb appears in **System Settings** (under Appearance) and in
the menu.

## Screenshots

The same window with the Arc-Dark theme's own frame, with a 10 px frame and
5 px title bar in the title bar's colour, and with a 24 px blue frame and a
30 px title bar:

| Theme's own frame | Thin, one solid frame | Thick, coloured |
| :---: | :---: | :---: |
| ![The theme's own frame: no side frame](docs/screenshots/before.png) | ![A 10 px frame in the title bar colour, with a 5 px title bar](docs/screenshots/after.png) | ![A 24 px blue frame with a 30 px title bar](docs/screenshots/colour.png) |

## Features

- **Frame width**, 0–100 px on every side of the app's area
- **Title bar height**, 5–100 px or the theme's own; when there is less than
  16 px for the window buttons they are drawn as plain − □ × symbols from your
  icon theme, scaled to fit
- **Title text size**: the system's, a size you pick, or shrunk to fit the title bar
  (with a frame in the title bar's colour, frame and bar count as one band)
- **Frame colour**: the title bar's colour (one solid frame) or any colours you pick
  for focused and other windows
- Works on top of any GTK 3 theme, including GTK's built-in Adwaita (tested
  with Adwaita, Arc, Adapta and Orchis); switch themes freely
- Apps that draw their own title bar (GNOME apps such as Calculator) get a frame
  in their own title bar colour and, with a set height, compact title bars
- **At login** the frame is put back silently, before you see your windows; or,
  if you untick *Apply the frame when I log in*, you log in to the theme's own
  frames and the frame comes back when you open Framejamb
- **Revert** turns it off: the theme's own frames, and your title font as it was
- A command-line interface for scripts

The sliders move in 5 px steps; the number boxes accept any value.

## Requirements

- Cinnamon 6.x on X11 (developed on Cinnamon 6.4 / Muffin 6.4.1)
- Python 3.10+, PyGObject, GTK 3

These are already installed on Linux Mint 21+ and on Debian or Ubuntu systems
running Cinnamon.

## Install

### From the .deb (Debian, Ubuntu, Linux Mint)

Download `framejamb_0.1.0_all.deb` from the
[latest release](https://github.com/jeffreyjwinn/framejamb/releases/latest),
then install it with apt, which also pulls in anything missing:

```sh
cd ~/Downloads
sudo apt install ./framejamb_0.1.0_all.deb
```

Or download and install in one go from a terminal:

```sh
wget https://github.com/jeffreyjwinn/framejamb/releases/download/v0.1.0/framejamb_0.1.0_all.deb
sudo apt install ./framejamb_0.1.0_all.deb
```

The `./` matters: without it apt looks for a package named `framejamb` in its
repositories instead of the file.

### From source

```sh
git clone https://github.com/jeffreyjwinn/framejamb.git
cd framejamb
sudo make install PREFIX=/usr     # for everyone, with the System Settings entry
make install PREFIX=~/.local      # or: just for you (no System Settings entry)
```

To build the .deb yourself instead, run `make deb`; it is
written to `dist/`.

### First run

Open **Framejamb** from **System Settings › Appearance**, from the menu, or by
running `framejamb`. Move the sliders: the frame changes on every open window as
you go, and is applied again each time you log in (untick *Apply the frame when
I log in* if you would rather turn it on yourself). If the System Settings entry
does not appear straight away, close and reopen System Settings.

Framejamb installs a small Cinnamon extension (`framejamb@jeffreyjwinn.github.io`)
that does the work inside Cinnamon; it is switched on the first time you apply a
frame and off again by **Revert**. You do not need to enable it yourself.

### Upgrade

Install the new `.deb` the same way; your settings are kept.

### Uninstall

Click **Revert** first (or run `framejamb revert`) so that your windows go back
to the theme's frames and your title font is restored, then:

```sh
sudo apt remove framejamb          # if installed from the .deb
sudo make uninstall PREFIX=/usr    # if installed from source (same PREFIX as install)
```

Your settings are left in `~/.config/framejamb`; delete that folder to remove
them too.

## Command line

```sh
framejamb                                   # open the settings window
framejamb apply --frame 10 --title 36       # 10 px frame, 36 px title bar
framejamb apply --frame 0 --title 10 --title-font-size fit
framejamb apply --color '#5294e2' --unfocused '#2b303b'
framejamb apply --color titlebar --unfocused titlebar
framejamb apply --no-at-login               # don't apply at login
framejamb status
framejamb revert
```

Options left out of `apply` keep their last value. See `man framejamb`.

## How it works

Muffin takes frame geometry from GTK CSS: the `window.ssd decoration` node sets
the sides and bottom, and `headerbar.titlebar` sets the title bar. It reads that
CSS through GTK style contexts, which combine the theme with any other style
provider added to the screen.

1. Framejamb reads the current theme's title bar colours and padding through GTK,
   the same way Muffin does, and writes a short stylesheet to
   `~/.config/framejamb/frame.css`.
2. The Framejamb Cinnamon extension, running inside Cinnamon, loads that file as
   a style provider above the theme and tells Muffin to restyle its frames, the
   same thing Muffin does when the theme changes. It reloads the file whenever
   it changes.
3. When you pick another theme, the extension runs `framejamb refresh`, which
   reads the new theme's colours and rewrites the file.
4. At login the extension loads the file again. Nothing else starts: no window
   opens. If applying at login is turned off, the extension runs
   `framejamb suspend` instead, which removes the stylesheets and restores the
   title font until you next open Framejamb.

Files Framejamb writes:

| Path | What |
| --- | --- |
| `~/.config/framejamb/frame.css` | the frame stylesheet the extension loads |
| `~/.config/framejamb/state.json` | your settings, and the title font to restore |
| `~/.config/gtk-3.0/gtk.css`, `~/.config/gtk-4.0/gtk.css` | a marked block for apps that draw their own title bar; nothing else in these files is changed |

`framejamb revert` removes the stylesheets and switches the extension off; your
settings are kept for next time.

## Limitations

- **X11 only.** Cinnamon's Wayland session has not been tested.
- Apps that draw their own title bar (most GNOME apps) can't go below the height
  their title bar buttons and text need; Framejamb removes the padding around
  them. Maximised, they keep their own look.
- Muffin can't draw a theme's window buttons in less than 16 px (it never scales
  them below the 16 px icon size). With a frame in the title bar's colour, the
  buttons use the whole band, frame and bar together; when that band (or the bar
  alone, with a separate frame colour) is under 16 px, Framejamb draws the
  buttons with your icon theme's − □ × symbols (and a ⌄ for the window menu),
  scaled to fit; close turns red under the pointer.
- Apps that draw their own title bar pick up changes when they are restarted
  (GTK reads `~/.config/gtk-3.0/gtk.css` and `gtk-4.0/gtk.css` at start-up).

## Development

```sh
make test     # unit tests
make run      # run from the source tree
make deb      # build dist/framejamb_<version>_all.deb (no root needed)
make lint     # build and run lintian
```

## Author

Framejamb is made by [Eerst Consulting B.V.](https://www.eerstconsulting.com)

## License

Copyright © 2026 Eerst Consulting B.V.

GPL-3.0-or-later. See [LICENSE](LICENSE).
