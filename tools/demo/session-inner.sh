#!/bin/bash
# Runs as the demo user inside dbus-run-session (see session.sh): a fresh start for Framejamb,
# the demo's desktop settings, then the Cinnamon session.
cd "$HOME"
rm -rf "$HOME/.config/framejamb" "$HOME/.config/gtk-3.0/gtk.css" "$HOME/.config/gtk-4.0/gtk.css" \
       "$HOME/.local/share/recently-used.xbel" "$HOME/.cache/cinnamon"* 2>/dev/null

g() { gsettings set "$@"; }
g org.cinnamon.desktop.interface gtk-theme 'Arc-Dark'
g org.cinnamon.desktop.interface icon-theme 'Papirus-Dark'
g org.cinnamon.desktop.interface cursor-theme 'Adwaita'
g org.cinnamon.desktop.interface cursor-size 32
g org.cinnamon.desktop.interface font-name 'Noto Sans 10'
g org.cinnamon.desktop.interface toolkit-accessibility true
g org.gnome.desktop.interface toolkit-accessibility true
g org.gnome.desktop.interface gtk-theme 'Arc-Dark'
g org.gnome.desktop.interface color-scheme 'prefer-dark'
g org.cinnamon.desktop.wm.preferences titlebar-font 'Noto Sans Bold 10'
g org.cinnamon.desktop.wm.preferences button-layout ':minimize,maximize,close'
g org.cinnamon.theme name 'cinnamon'
g org.cinnamon.desktop.background picture-uri "file://$HOME/Pictures/wallpaper.png"
g org.cinnamon.desktop.background picture-options 'zoom'
g org.cinnamon.desktop.screensaver lock-enabled false
g org.cinnamon.desktop.session idle-delay 0
g org.cinnamon enabled-extensions "[]"
g org.cinnamon desktop-effects-workspace false 2>/dev/null
g org.cinnamon.muffin placement-mode 'center' 2>/dev/null
g org.nemo.desktop show-desktop-icons false 2>/dev/null
g org.nemo.preferences show-hidden-files false
g org.nemo.window-state start-with-sidebar false
g org.cinnamon.desktop.notifications display-notifications false 2>/dev/null
g org.cinnamon.sounds login-enabled false 2>/dev/null
dbus-update-activation-environment --all >/dev/null 2>&1
echo "$DBUS_SESSION_BUS_ADDRESS" > "$XDG_RUNTIME_DIR/bus-address"   # for film.py
exec cinnamon-session --session cinnamon
