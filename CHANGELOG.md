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
  16 px they are drawn as symbols (dash, ring, red dot)
- Revert turns Framejamb off and restores the title font
