# SOUND VOLTEX VIVID WAVE on Linux: fixes for spice2x + Wine

By GonzoMod.

**Looking for EXCEED GEAR?** It has its own folder: [`exceed-gear/`](exceed-gear/README.md).

Scripts and notes that got VIVID WAVE (China build) running cleanly on Linux: clean audio,
landscape fullscreen, working Alt-Tab, SVSE 5 knobs.

**This contains no game data, no Windows DLLs and no download links for either.** You need your own legally
obtained game data. Not affiliated with Konami, spice2x or Wine.

Worked out with Claude Code. If you use Claude Code too, put these files next to your `contents/` folder and
start it there: `CLAUDE.md` tells it what to do.

Tested on **one** machine: Nobara 44, KDE Plasma (Wayland), NVIDIA, PipeWire 1.6, Wine 11.22 Staging, DXVK,
spice2x 2026-11-20. Other setups may behave differently.

## Setup

1. Layout: `launch.sh`, `config.sh` and `tools/` next to `contents/` (your game data with
   [spice2x](https://github.com/spice2x/spice2x.github.io) inside) and `prefix/` (the Wine prefix).
2. Packages: Wine (64-bit), winetricks, gamescope, xrandr, PipeWire with PulseAudio support.
3. Prefix:
   ```bash
   export WINEARCH=win64 WINEPREFIX="$PWD/prefix"
   wineboot --init
   winetricks dxvk d3dcompiler_42 d3dcompiler_43 d3dcompiler_46 d3dcompiler_47
   ```
4. Windows DLLs, see [crash before song select](#crash-before-song-select) and [missing audio effects](#missing-audio-effects).
5. `./config.sh` to bind the controls, `./launch.sh` to play. Options are listed at the top of `launch.sh`.

## Problems and fixes

### Constant crackle, or rare dropouts
With shared-mode audio (`-wasapishared`) the block size follows `PULSE_LATENCY_MSEC`:
`samples = value / 4 ms * 44.1`.

- **Odd block size: constant crackle.** One sample per block came out empty, about 95 clicks per second.
- **Not a whole number: rare dropouts.** The buffer most likely drains slowly until it runs empty.

| PULSE_LATENCY_MSEC | samples per block | result |
|---|---|---|
| 42 | 463 (463.05) | constant crackle |
| 43 | 474 (474.075) | no crackle, 3 dropouts in 5 minutes |
| 44 | 485 (485.1) | constant crackle |
| 45 | 496 (496.125) | no crackle, 3 dropouts in 5 minutes |
| **80** | **882 (exact)** | **no crackle, no dropouts in 5 minutes** |

`launch.sh` uses 80. It adds some audio delay, so check your in-game timing afterwards.
Exclusive mode did not work under Wine here.

`tools/measure-crackle.py` measures both faults. It takes the sample rate from the recording (44100 or 48000 Hz, stereo,
s16). Use the `node.latency` of the running game as block size:

```bash
pactl list sink-inputs                              # SpiceTools: object.serial and node.latency
timeout 60 pw-record --target SERIAL --rate 44100 --channels 2 --format s16 rec.wav
python3 tools/measure-crackle.py rec.wav 882        # VIVID WAVE, node.latency 882/44100
```

For EXCEED GEAR with `node.latency` 480/48000, record with `--rate 48000` and test block 480.

### The game never comes back after Alt-Tab
Exclusive fullscreen gets minimized and stays that way. `launch.sh` runs the game inside gamescope instead.

Did not help: `UseTakeFocus=N`. A Wine virtual desktop fixes Alt-Tab, but key presses no longer reached the
game, so a controller that sends keys is dead.

### Crash before song select
Log: `movie load fail = -2147467263`, then `ACCESS_VIOLATION`. The game preloads its videos paused, and Wine's
`wmvcore.dll` does not implement `IWMReader::Pause`.

Copy `wmvcore.dll`, `wmasf.dll` and `mfperfhelper.dll` (64-bit) **from your own Windows installation** into
`prefix/drive_c/windows/system32/`, keep the Wine originals as `*.dll.wine`, and set all three to
`native,builtin` in `winecfg`. Leave `wmvdecod.dll` as Wine's: with the Windows one the videos fail to load
(`-2147220987`).

### Missing audio effects
Log full of `dmoeffector.cpp ... 80004001`: Wine's 64-bit `dsdmo.dll` cannot do the effects. Replace it the same
way with the 64-bit `dsdmo.dll` from your own Windows.

### Landscape
`-sdvxlandscape -forceres WIDTH,HEIGHT` shows the whole playfield on a landscape monitor. It only works in
fullscreen, not with `-w`. `launch.sh` takes the resolution from your primary monitor.

### Game runs too fast
It needs 60 fps. Check with `DXVK_HUD=fps ./launch.sh`.

### SVSE 5 controller
It shows up as "HORI CO.,LTD. keyb", USB `1d79:0100`: a keyboard plus two mice for the knobs.

1. `sudo cp tools/70-svse5.rules /etc/udev/rules.d/ && sudo udevadm control --reload`, then replug it.
2. Install python3-evdev. Your user needs write access to `/dev/uinput`.
3. Start with `SDVX_KNOBS=1 ./launch.sh` and bind VOL-L / VOL-R to the X / Y axis of "SDVX Knobs".
   `KNOB_STEP` (default 256) sets the speed.

## Known limits
The China build only offers guest mode: its login uses the cabinet's own network device.

## Script notes
Wine detaches the game from the launch command. That is why `launch.sh` waits with `wineserver -w`; without it
gamescope and the knob bridge close right away.

## License
MIT, see `LICENSE`.
