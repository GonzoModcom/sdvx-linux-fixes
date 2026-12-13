# SDVX EXCEED GEAR on Linux: instructions for Claude

Goal: get the user's own copy of SOUND VOLTEX EXCEED GEAR running with spice2x + Wine. Read `README.md` here and
`../README.md` first. The rules in `../CLAUDE.md` apply here too. Three additions inside `contents/` are allowed, because
they change no existing file: the two spice2x stubs and `patches.json`.

## Order
1. Prefix and Windows DLLs, stubs, `resampledmo.dll`. Check `contents/log.txt` after each start.
2. Frame rate: F12 must show 60 (with `SDVX_VALKYRIE=1`: 120) before you judge knobs, menus or audio.
3. Knob calibration in test mode, then bindings.
4. Server and card, then unlocks, then `make-patches.py`.

## Traps that cost us time
- Knobs that work in test mode but not in menus: it is the frame rate, not the bindings.
- Do not copy `PULSE_LATENCY_MSEC` between the games. Look at `node.latency` of the SpiceTools stream first.
- `measure-crackle.py` said "clean" while the user heard crackle at 80. It does not see jumps in the playback position.
- The jumps vary a lot between runs with the same setting. Repeat every measurement before drawing a conclusion.
- Chart effects also change the audio. A difference to the original track is not automatically a fault.
- Any `patches.json` hides the list built into spice2x, so it has to contain the built-in patches as well.
- Never print or commit `card.txt`, `pin.txt` or `server/savedata/`.
