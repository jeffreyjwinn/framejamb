# Changelog

## 0.1.0 — 2026-12-12

First release.

- Settings window and command line for frame width (0–100 px), title bar height
  (5–100 px or the theme's own), title text size (or fit to the bar), and frame
  colour
- Window buttons fill the top band (frame + title bar in one colour); under
  16 px they are drawn as dots
- Works on GTK's built-in themes (Adwaita, HighContrast) as a base
- Builds on any GTK 3 theme, including themes with version-specific stylesheet
  folders (such as gtk-3.22)
- Race-free theme switching for Muffin 6.x
- Revert restores the original theme and title font
