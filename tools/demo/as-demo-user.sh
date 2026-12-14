#!/bin/bash
# Runs a command as the demo user inside the running demo session (see session.sh), with the
# session's display and D-Bus, and the same hostname ("studio"), so that no window is marked
# as coming from another machine.  Run as root:  sudo tools/demo/as-demo-user.sh COMMAND...
DEMO_USER=${DEMO_USER:-alex}
H=$(getent passwd "$DEMO_USER" | cut -d: -f6)
BUS=$(cat /tmp/framejamb-demo-run/bus-address)
exec unshare --uts bash -c 'hostname studio; exec runuser -u "$0" -- env -i HOME="$1" USER="$0" LOGNAME="$0" \
    PATH=/usr/local/bin:/usr/bin:/bin DISPLAY=:77 XDG_RUNTIME_DIR=/tmp/framejamb-demo-run XDG_CURRENT_DESKTOP=X-Cinnamon \
    GDK_BACKEND=x11 LANG=C.UTF-8 DBUS_SESSION_BUS_ADDRESS="$2" NOREC="$3" "${@:4}"' \
    "$DEMO_USER" "$H" "$BUS" "${NOREC:-}" "$@"
