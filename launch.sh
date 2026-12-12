#!/usr/bin/env bash
# Start SOUND VOLTEX VIVID WAVE through spice2x + Wine. Extra arguments are passed on to spice2x.
#
#   SDVX_DIR           folder holding contents/ and prefix/ (default: folder of this script)
#   SDVX_RES           WIDTHxHEIGHT (default: primary monitor)
#   SDVX_HZ            refresh rate for gamescope (default: primary monitor)
#   SDVX_WINDOW=1      windowed mode
#   SDVX_NOGAMESCOPE=1 plain exclusive fullscreen (Alt-Tab will not work)
#   SDVX_KNOBS=1       start tools/knob-bridge.py (SVSE 5 controller, USB 1d79:0100)
HERE="$(cd "$(dirname "$0")" && pwd)"
SDVX_DIR="${SDVX_DIR:-$HERE}"
[ -f "$SDVX_DIR/contents/spice64.exe" ] || { echo "No contents/spice64.exe in $SDVX_DIR" >&2; exit 1; }
[ -d "$SDVX_DIR/prefix" ] || { echo "No Wine prefix in $SDVX_DIR/prefix, see README.md" >&2; exit 1; }

export WINEARCH=win64
export WINEPREFIX="$SDVX_DIR/prefix"
export WINEDEBUG="${WINEDEBUG:-fixme-all}"
# Audio block = value/4 ms * 44.1 kHz. It must be an EVEN number of samples (odd = constant crackle)
# and a WHOLE number (otherwise the buffer slowly drains = rare dropouts). 80 -> 20 ms = exactly 882.
export PULSE_LATENCY_MSEC="${PULSE_LATENCY_MSEC:-80}"

# Primary monitor, e.g. "3440x1440 174.95"
MODE="$(xrandr --current 2>/dev/null | awk '
    / connected/ { p = / primary /; n++ }
    /\*/ && (p || !m) { for (i = 2; i <= NF; i++) if ($i ~ /\*/) { r = $i; gsub(/[*+]/, "", r); m = $1 " " r; if (p) exit } }
    END { print m }')"
RES="${SDVX_RES:-${MODE% *}}"; RES="${RES:-1920x1080}"
HZ="${SDVX_HZ:-${MODE#* }}"; HZ="$(LC_ALL=C printf '%.0f' "${HZ:-60}" 2>/dev/null)"
W="${RES%x*}"; H="${RES#*x}"

ARGS=(-ea -wasapishared)
if [ -n "$SDVX_WINDOW" ]; then ARGS+=(-w); else ARGS+=(-sdvxlandscape -forceres "$W,$H"); fi
case " $* " in *" -cfg "*) SDVX_NOGAMESCOPE=1 ;; esac

exec 9>"$SDVX_DIR/.lock"
flock -n 9 || { echo "Already running." >&2; exit 1; }

if [ -n "$SDVX_KNOBS" ]; then
    python3 -u "$HERE/tools/knob-bridge.py" > "$SDVX_DIR/knob-bridge.log" 2>&1 9>&- &
    BRIDGE=$!
    trap 'kill "$BRIDGE" 2>/dev/null' EXIT
    trap 'exit 130' INT TERM HUP
    sleep 1   # the virtual controller has to exist before the game starts
fi

cd "$SDVX_DIR/contents" || exit 1
if [ -z "$SDVX_WINDOW$SDVX_NOGAMESCOPE" ] && command -v gamescope >/dev/null; then
    # Wine detaches the game from this command, so the inner shell waits; otherwise gamescope closes at once
    gamescope -W "$W" -H "$H" -w "$W" -h "$H" -r "$HZ" -f -- \
        bash -c 'wine spice64.exe "$@"; sleep 2; wineserver -w' sdvx "${ARGS[@]}" "$@" 9>&-
else
    wine spice64.exe "${ARGS[@]}" "$@" 9>&-
fi
wineserver -w 9>&-
