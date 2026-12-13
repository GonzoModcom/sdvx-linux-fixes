#!/usr/bin/env bash
# Start SOUND VOLTEX EXCEED GEAR through spice2x + Wine. Extra arguments are passed on to spice2x.
#
#   SDVX_DIR           folder holding contents/ and prefix/ (default: folder of this script)
#   SDVX_RES           WIDTHxHEIGHT (default: primary monitor)
#   SDVX_VALKYRIE=1    Valkyrie mode: 120 fps and the touch menu (set your monitor to 120 Hz first)
#   SDVX_SUBPOS        where the touch menu goes in Valkyrie mode (default: bottomright)
#   SDVX_HZ            frame rate (default: 60, Valkyrie mode 120; the game needs exactly that)
#   SDVX_WINDOW=1      windowed mode, without the frame limit
#   SDVX_NOGAMESCOPE=1 plain exclusive fullscreen, without the frame limit (Alt-Tab will not work)
#   SDVX_KNOBS=1       start tools/knob-bridge.py (SVSE 5 controller, USB 1d79:0100)
#   SDVX_NOAUTOCARD=1  do not insert the card and type the PIN automatically
#
# Optional files next to this script:
#   card.txt           16-digit card number, first line
#   pin.txt            4-digit PIN, first line
#   server/            Asphyxia CORE, started and stopped together with the game
HERE="$(cd "$(dirname "$0")" && pwd)"
SDVX_DIR="${SDVX_DIR:-$HERE}"
TOOLS="$HERE/tools"; [ -d "$TOOLS" ] || TOOLS="$HERE/../tools"
[ -f "$SDVX_DIR/contents/spice64.exe" ] || { echo "No contents/spice64.exe in $SDVX_DIR" >&2; exit 1; }
[ -d "$SDVX_DIR/prefix" ] || { echo "No Wine prefix in $SDVX_DIR/prefix, see README.md" >&2; exit 1; }

export WINEARCH=win64
export WINEPREFIX="$SDVX_DIR/prefix"
export WINEDEBUG="${WINEDEBUG:-fixme-all}"
# Audio block = value / 4 ms. This game runs at 48 kHz here: 40 -> 10 ms = exactly 480 samples.
# The 80 used for VIVID WAVE (44.1 kHz) crackled slightly during songs.
export PULSE_LATENCY_MSEC="${PULSE_LATENCY_MSEC:-40}"

# Resolution of the primary monitor, e.g. "3440x1440"
MODE="$(xrandr --current 2>/dev/null | awk '
    / connected/ { p = / primary / }
    /\*/ && (p || !m) { m = $1; if (p) exit }
    END { print m }')"
RES="${SDVX_RES:-${MODE:-1920x1080}}"
[ -z "$SDVX_VALKYRIE" ] || SDVX_HZ="${SDVX_HZ:-120}"
HZ="${SDVX_HZ:-60}"   # normal mode: above that the knobs do nothing in menus; DXVK_FRAME_RATE had no effect
W="${RES%x*}"; H="${RES#*x}"

CFG=; case " $* " in *" -cfg "*) CFG=1; SDVX_NOGAMESCOPE=1 ;; esac

exec 9>"$SDVX_DIR/.lock"
flock -n 9 || { echo "Already running." >&2; exit 1; }

trap 'kill $BRIDGE $SERVER 2>/dev/null' EXIT
trap 'exit 130' INT TERM HUP

ARGS=(-wasapishared)
if [ -x "$SDVX_DIR/server/asphyxia-core" ]; then
    ARGS+=(-url http://127.0.0.1:8083)
    if [ -z "$CFG" ]; then
        ( cd "$SDVX_DIR/server" && exec ./asphyxia-core --bind 127.0.0.1 --port 8083 ) > "$SDVX_DIR/server.log" 2>&1 9>&- &
        SERVER=$!
        for _ in $(seq 40); do (exec 3<>/dev/tcp/127.0.0.1/8083) 2>/dev/null && break; sleep 0.25; done
    fi
else
    ARGS+=(-ea)   # offline, no card login
fi
if [ -f "$SDVX_DIR/card.txt" ]; then
    ARGS+=(-card0 "$(head -n1 "$SDVX_DIR/card.txt")")
    [ -n "$SDVX_NOAUTOCARD" ] || ARGS+=(-autocard p1)
    # The PIN is typed when this line shows up in the spice2x log
    [ -n "$SDVX_NOAUTOCARD" ] || [ ! -f "$SDVX_DIR/pin.txt" ] ||
        ARGS+=(-pinmacro0 "$(head -n1 "$SDVX_DIR/pin.txt")" -autopinmacrotrigger0 "Attach: out CARD_ENTRY_AUTH_SCENE")
fi
if [ -n "$SDVX_WINDOW" ]; then ARGS+=(-w); else ARGS+=(-sdvxlandscape -forceres "$W,$H"); fi

if [ -n "$SDVX_VALKYRIE" ]; then
    # Same game data, only <spec> is G instead of F. The copies live in valkyrie/, the normal mode stays as it is.
    V="$SDVX_DIR/valkyrie"; mkdir -p "$V"
    LC_ALL=C sed -E 's#(<spec\b[^>]*>[[:space:]]*)F#\1G#' "$SDVX_DIR/contents/prop/ea3-config.xml" > "$V/ea3-config.xml"
    LC_ALL=C grep -qE '<spec\b[^>]*>[[:space:]]*[GH]' "$V/ea3-config.xml" ||
        { echo "Cannot switch contents/prop/ea3-config.xml to Valkyrie (no <spec> F found)" >&2; exit 1; }
    ARGS+=(-e "Z:$V/ea3-config.xml" -autosubscreen -sdvxsubpos "${SDVX_SUBPOS:-bottomright}")
    # Start with the patches of the normal mode. Delete the copy to take them over again.
    if [ ! -f "$V/spicetools_patch_manager.json" ]; then
        for f in "$WINEPREFIX"/drive_c/users/*/AppData/Roaming/{spice2x/,}spicetools_patch_manager.json; do
            [ -f "$f" ] && sed -E 's/(KFC:[A-Z]:)F:/\1G:/g' "$f" > "$V/spicetools_patch_manager.json" && break
        done
    fi
    [ ! -f "$V/spicetools_patch_manager.json" ] || ARGS+=(-patchcfgpath "Z:$V/spicetools_patch_manager.json")
fi

if [ -n "$SDVX_KNOBS" ]; then
    python3 -u "$TOOLS/knob-bridge.py" > "$SDVX_DIR/knob-bridge.log" 2>&1 9>&- &
    BRIDGE=$!
    sleep 1   # the virtual controller has to exist before the game starts
fi

cd "$SDVX_DIR/contents" || exit 1
if [ -z "$SDVX_WINDOW$SDVX_NOGAMESCOPE" ] && command -v gamescope >/dev/null; then
    # Wine detaches the game from this command, so the inner shell waits; otherwise gamescope closes at once
    # Valkyrie mode opens an empty second window on top of the game, hide-subscreen.py removes it
    export SDVX_VALKYRIE TOOLS
    gamescope -W "$W" -H "$H" -w "$W" -h "$H" -r "$HZ" -f -- \
        bash -c '[ -z "$SDVX_VALKYRIE" ] || python3 "$TOOLS/hide-subscreen.py" 120 & wine spice64.exe "$@"; sleep 2; wineserver -w' sdvx "${ARGS[@]}" "$@" 9>&-
else
    wine spice64.exe "${ARGS[@]}" "$@" 9>&-
fi
wineserver -w 9>&-
