# SDVX VIVID WAVE on Linux: instructions for Claude

Goal: get the user's own copy of SOUND VOLTEX VIVID WAVE running with spice2x + Wine, using the scripts here.
Read `README.md` first. It holds the known faults, their log messages and the fixes.

## Rules
1. Never change, delete or move anything in `contents/`. Work in the prefix, scripts and config only.
2. Never download game data or Windows DLLs, and never help find them. The user supplies both from their own
   cabinet data and their own Windows installation. Open tools (spice2x, Wine, winetricks) are fine.
3. Ask before using `sudo` or installing packages.
4. Back up every file you replace in the prefix (`name.dll.wine`).
5. Change one thing at a time, then test. Read `contents/log.txt` before guessing. It is overwritten on each start.
6. Ask before closing a running game.

## Order
1. Check what exists: `contents/`, spice2x version, `wine --version`, gamescope, PipeWire, monitor resolution.
2. Build the prefix as in the README.
3. Run `./config.sh`, then `./launch.sh`. Compare errors in the log with the README before trying anything new.
4. Let the user confirm picture, sound, controls and Alt-Tab, one after the other.

## Traps that cost us time
- Crackle: measure at the real block size (`node.latency` of the SpiceTools stream), never at a fixed 10 ms.
  We once "fixed" it by moving the clicks to a block size our test did not look at.
- `PULSE_LATENCY_MSEC` must give an even and whole number of samples. Do not lower it without checking both.
- After any change to window handling, test real key presses, also after Alt-Tab. Input sent through the
  spice2x API bypasses the keyboard and hides a dead controller.
- Do not use `pkill -f spice64`: the pattern can match your own shell.
- A measurement is not an ear. Say what was measured, and let the user judge the sound.
