#!/bin/bash
# Prepares a Debian 13 (trixie) machine, or WSL Debian, to film the Framejamb demo:
# Cinnamon, Xvfb, ffmpeg and a few apps to frame; a demo user "alex" (Alex Morgan) with a
# made-up home; and Framejamb itself, installed from this checkout with PREFIX=/usr so that
# it has its System Settings entry.  Run as root:  sudo tools/demo/setup.sh
#
# Undo:  sudo make uninstall PREFIX=/usr; sudo userdel -r alex
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
DEMO_USER=${DEMO_USER:-alex}

export DEBIAN_FRONTEND=noninteractive
apt-get -o DPkg::Lock::Timeout=900 update -qq
apt-get -o DPkg::Lock::Timeout=900 install -y -q \
    cinnamon xvfb ffmpeg xdotool x11-utils wmctrl imagemagick dbus-x11 at-spi2-core \
    python3-gi gir1.2-atspi-2.0 make arc-theme papirus-icon-theme fonts-noto-core \
    gnome-calculator nemo pluma

# the demo user: nothing of this machine's own user shows
if ! id "$DEMO_USER" >/dev/null 2>&1; then
    useradd -m -s /bin/bash -c "Alex Morgan" "$DEMO_USER"
fi
H=$(getent passwd "$DEMO_USER" | cut -d: -f6)

# a made-up home: a few documents for the file manager and the text editor
install -d -o "$DEMO_USER" -g "$DEMO_USER" "$H/Documents" "$H/Pictures" "$H/Music" "$H/Downloads" \
    "$H/Documents/Garden" "$H/Documents/Recipes"
for f in "Garden/Planting plan.odt" "Garden/Seed order.ods" "Recipes/Lemon cake.txt" \
         "Recipes/Weeknight soup.txt" "Bike trip.odt" "Budget 2027.ods" "Book club list.txt"; do
    [ -e "$H/Documents/$f" ] || : > "$H/Documents/$f"
done
cat > "$H/Documents/Shopping list.txt" <<'EOF'
Saturday market

- tomatoes, basil
- two lemons (for the cake)
- sourdough loaf
- oat milk
- seed potatoes
- string for the bean poles

Ask about the plum tree.
EOF
chown -R "$DEMO_USER:$DEMO_USER" "$H/Documents"

# a neutral wallpaper
convert -size 1920x1080 gradient:'#3b4a63'-'#7a8aa3' -blur 0x2 "$H/Pictures/wallpaper.png"
chown "$DEMO_USER:$DEMO_USER" "$H/Pictures/wallpaper.png"

# Framejamb, from this checkout, with its System Settings entry (from a copy with Unix line
# endings, in case the checkout was made on Windows)
SRC=$(mktemp -d)
cp -r "$REPO/Makefile" "$REPO/framejamb" "$REPO/packaging" "$REPO/data" "$REPO/man" "$REPO/cinnamon" "$SRC/"
find "$SRC" -type f ! -name '*.png' -exec sed -i 's/\r$//' {} +
make -C "$SRC" install PREFIX=/usr
gtk-update-icon-cache -q -f /usr/share/icons/hicolor   # else System Settings shows a blank Framejamb icon
rm -rf "$SRC"
echo "setup done: user $DEMO_USER, Framejamb installed in /usr"
