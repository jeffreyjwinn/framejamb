#!/bin/bash
# Starts or stops the demo's Cinnamon session: Xvfb on :77 at 1920x1080, and a Cinnamon
# session for the demo user in its own UTS namespace, so the hostname is "studio".
# Run as root:  sudo tools/demo/session.sh start|stop|status
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
DEMO_USER=${DEMO_USER:-alex}
DISP=:77
H=$(getent passwd "$DEMO_USER" | cut -d: -f6)
RUN=/tmp/framejamb-demo-run
LOG=/tmp/framejamb-demo-session.log

stop() {
    pkill -u "$DEMO_USER" 2>/dev/null
    pkill -f "Xvfb $DISP" 2>/dev/null
    sleep 1
    pkill -9 -u "$DEMO_USER" 2>/dev/null
    pkill -9 -f "Xvfb $DISP" 2>/dev/null
    rm -f /tmp/.X77-lock /tmp/.X11-unix/X77
}

case "${1:-}" in
stop) stop; echo "stopped"; exit 0 ;;
status) pgrep -u "$DEMO_USER" -a | grep -E "cinnamon|muffin" || echo "not running"; exit 0 ;;
start) ;;
*) echo "usage: $0 start|stop|status"; exit 2 ;;
esac

stop
install -d -m 700 -o "$DEMO_USER" -g "$DEMO_USER" "$RUN"
Xvfb $DISP -screen 0 1920x1080x24 -dpi 96 +extension GLX +extension RANDR +render -nolisten tcp -noreset \
    >/tmp/framejamb-demo-xvfb.log 2>&1 &
for _ in $(seq 50); do [ -e /tmp/.X11-unix/X77 ] && break; sleep 0.2; done

# a clean environment: nothing of the calling user's (or WSLg's) leaks into the session
unshare --uts bash -c "hostname studio; exec runuser -u $DEMO_USER -- env -i \
    HOME=$H USER=$DEMO_USER LOGNAME=$DEMO_USER SHELL=/bin/bash LANG=en_US.UTF-8 LC_ALL=C.UTF-8 \
    PATH=/usr/local/bin:/usr/bin:/bin DISPLAY=$DISP XDG_RUNTIME_DIR=$RUN XDG_SESSION_TYPE=x11 \
    XDG_CURRENT_DESKTOP=X-Cinnamon XDG_SESSION_DESKTOP=cinnamon DESKTOP_SESSION=cinnamon \
    GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1 NO_AT_BRIDGE=0 \
    setsid dbus-run-session -- bash $HERE/session-inner.sh" >"$LOG" 2>&1 &
for _ in $(seq 120); do
    pgrep -u "$DEMO_USER" -x cinnamon >/dev/null && break
    sleep 0.5
done
sleep 6
pgrep -u "$DEMO_USER" -x cinnamon >/dev/null && echo "session up on $DISP" || { echo "cinnamon did not start; see $LOG"; exit 1; }
