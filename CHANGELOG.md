# Changelog

## 0.1.0 — 2026-12-12

First release.

- Settings window and command line for frame width (0–100 px), title bar height
  (5–100 px or the theme's own), title text size (or fit to the bar), and frame
  colour
- Listed in Cinnamon's System Settings (Appearance) when installed system-wide
- Works on top of whatever theme is chosen in System Settings, including GTK's
  built-in Adwaita, and follows theme changes: a Cinnamon extension loads the
  frame stylesheet into the window manager, so no theme is generated or switched
- Window buttons fill the top band (frame + title bar in one colour); under
  16 px they are drawn as the icon theme's − □ × symbols, scaled to fit
- Apps that draw their own title bar (GNOME/libadwaita apps) get a frame in
  their own title bar colour and compact title bars
- Maximised windows keep the same title band as normal ones
- The frame is restored silently at login once Cinnamon loads its extensions;
  this can be turned off, and then opening Framejamb applies it
- Revert turns Framejamb off and restores the title font
