# SOUND VOLTEX EXCEED GEAR on Linux

By GonzoMod. Same idea as the [VIVID WAVE fixes](../README.md) one folder up, adapted to EXCEED GEAR:
clean audio, working knobs, automatic card login, English menus, no select timer.

**This contains no game data, no Windows DLLs and no download links for either.** You need your own legally
obtained game data. Not affiliated with Konami, spice2x, Asphyxia or Wine.

Tested on **one** machine and one version of the game (normal cabinet, spec F): Nobara, KDE Plasma (Wayland),
NVIDIA, PipeWire 1.6, Wine 11.22 Staging, DXVK, spice2x 2026-11-20.

## Setup

1. Clone the whole repo. Put your game data with [spice2x](https://github.com/spice2x/spice2x.github.io) into
   `exceed-gear/contents/`. If you move this folder elsewhere, take `../tools/` along as `tools/`.
2. Build `exceed-gear/prefix/` as in the [VIVID WAVE setup](../README.md#setup), including its Windows DLLs.
   Copying a working VIVID WAVE prefix is fine.
3. Apply the two extra fixes below: [nvcuda / nvcuvid](#game-does-not-start-nvcuda--nvcuvid) and
   [resampledmo](#no-sound-log-full-of-expect-failed).
4. `./config.sh` to bind the controls, `./launch.sh` to play. Options are listed at the top of `launch.sh`.
5. First start: the game wants its knobs calibrated. Test mode, I/O CHECK, CALIBRATION, turn both knobs, SAVE AND EXIT.

Avoid F2, F8 to F12 as game keys, the spice2x overlay uses them.

| File | Purpose |
|---|---|
| `launch.sh`, `config.sh` | start the game, open the spice2x settings |
| `../tools/hide-subscreen.py` | hides an empty window in Valkyrie mode |
| `make-patches.py` | English menus and dialogs, frozen timer and crackle fix |
| `tweak-asphyxia.py` | all unlocks at once, BLASTER always available |

## Valkyrie mode (120 fps)

The normal game data also contains the Valkyrie mode. Set your monitor to 120 Hz, then:

```bash
SDVX_VALKYRIE=1 ./launch.sh
```

- Runs at 120 fps and adds the touch menu (lane speed, timing, line colors, "VALKYRIE EFFECT"). It is shown as an overlay at the
  bottom right, next to the game on a wide monitor. It reacts to mouse clicks. Page Up shows and hides it.
- `launch.sh` makes a copy of your `ea3-config.xml` with `<spec>` `G` instead of `F`, and a copy of your patch settings, in
  `valkyrie/`. No game file is changed. Run `make-patches.py` before the first start, or delete
  `valkyrie/spicetools_patch_manager.json` afterwards so that it is copied again.
- Without a second monitor the game still opens an empty white window on top. `tools/hide-subscreen.py` hides it
  (needs `python3-xlib`).
- Card, scores and controls are shared with the normal mode.
- Without `SDVX_VALKYRIE` the game starts as before with 60 fps.

Not tested: a real second monitor or touchscreen, spec `H`, and whether the crackle fix works as well at 120 fps (not measured).

## Problems and fixes

### Knobs do nothing in menus
The game needs **60 fps** (in [Valkyrie mode](#valkyrie-mode-120-fps) 120). At 175 Hz the knobs worked in test mode, but not in any menu. `launch.sh` limits gamescope
to 60. `DXVK_FRAME_RATE` had no effect here. F12 shows the frame rate. Without gamescope there is no limit, set your
monitor to 60 Hz then.

### Slight crackle during songs
Fix: run `make-patches.py` (see [below](#english-menus-and-no-time-limit)). It raises a limit in the game from 12 to 25 ms.

| Same song, `PULSE_LATENCY_MSEC=40` | jumps |
|---|---|
| without the patch | 188 in 72 s |
| with the patch, 5 runs of 44 s | 0, 4, 0, 2, 0 |

By ear it was clean as well. The price: music and notes may be up to 25 ms apart before the game corrects it.

What was found before the patch:

`launch.sh` uses `PULSE_LATENCY_MSEC=40` (`node.latency` 480/48000), not the 80 from VIVID WAVE. With 80 the crackle was
audible. With 40 it was sometimes inaudible, sometimes still there in quiet parts with lasers.

What was measured, always in the same song: the playback position jumps compared with the original track. Usually a piece
of 46 ms is shifted by about 13 ms. Position changes per second:

| Setting | per run |
|---|---|
| 48 kHz, 80 | 6.9 |
| 48 kHz, 40 | 2.4, 2.5, 2.8, **0.1** |
| 48 kHz, 30 | 1.3, 2.0 |
| 48 kHz, 20 | 2.5, 0.3 |
| 44.1 kHz output, 80 | 5.5 |

- The same setting can be almost perfect in one run and bad in the next. Never judge a value by a single run.
- Ruled out: clock drift, a wrong sample rate, the conversion from 44.1 to 48 kHz, and effect notes.
- Cause: the game does it itself. It compares the music position with its own song clock. If they are more than 12 ms apart,
  it sets the music hard to the clock, rounded down to a whole millisecond. The position only advances in blocks of 512
  samples (11.6 ms), so normal jitter is enough to cross that limit. This check is in `soundvoltex.dll`.
- The recordings fit: 93 % of the jumps are 12 ms or more, they start on the 512-sample grid, and most of them land on a
  whole millisecond.
- How bad a run gets probably depends on how audio blocks and frames line up at song start. That part is not proven.
- `measure-crackle.py` says "clean" for all of them. It only finds clicks at a fixed block size and silent gaps.

### Game does not start (nvcuda / nvcuvid)
`soundvoltex.dll` needs `nvcuda.dll` and `nvcuvid.dll`, which Wine does not have. Copy the two stub files from
`stubs/64` of the official spice2x download into `contents/`.

### No sound, log full of `EXPECT FAILED`
Wine rejects the audio format the game asks for. The game then converts to 48 kHz itself, which Wine's
`resampledmo.dll` cannot do. Copy the 64-bit `resampledmo.dll` **from your own Windows installation** into
`prefix/drive_c/windows/system32/`, keep the Wine one as `resampledmo.dll.wine`, and set it to `native,builtin` in `winecfg`.

### English menus and no time limit
The game ships English graphics and texts, but only shows them in its Asian region. It also has a select timer.

```bash
python3 make-patches.py --dry-run   # only show what would be switched on
python3 make-patches.py
```

Close the game first. The script finds the right places in your own `soundvoltex.dll` and takes "Freeze Timer" from your
own `spice64.exe`. spice2x then applies them in memory on every start. No game file is changed, and the region stays the same.

A few texts only exist in Japanese: PASELI, PIN entry, maintenance notices, the goodbye lines at game over. The script translates these as well
("English dialogs"). It finds them by checksum, so neither the original texts nor addresses are in this repo. If your version has
other texts, they simply stay Japanese. Seen in the game: the PASELI windows and the goodbye lines. The PIN error,
maintenance, tax and version notices are translated but were not seen yet.

Song titles, artists, a few menus and the pictures in some level 1 lesson songs remain Japanese.

In the game F10 shows and toggles the patches. To undo it, delete
`contents/patches.json` and `spicetools_patch_manager.json` in the prefix (`AppData/Roaming`).

### Card login and scores
Login needs a server. This uses [Asphyxia CORE](https://asphyxia-core.github.io/) with its SOUND VOLTEX plugin:

1. Put the Linux build into `server/`, so that `server/asphyxia-core` and `server/plugins/` exist.
2. Write a 16-digit card number starting with `E004` into `card.txt` and a 4-digit PIN into `pin.txt`.
3. Start the game and register the card once. Use `SDVX_NOAUTOCARD=1 ./launch.sh` if the automatic input gets in the way.

`launch.sh` starts the server on 127.0.0.1 only, inserts the card, types the PIN and stops the server afterwards. Without
`server/` the game runs offline and without cards. Scores are in `server/savedata/`, back that up.

### Asphyxia messages after login and at game over
The server shows an information window after the login. To turn it off, set `use_information=false` in
`server/config.ini`, section `[sdvx@asphyxia]`, while the game and the server are closed.

`use_asphyxia_gameover=false` does the same for the "Thank You For Using Asphyxia CORE" screen at the end. The game then shows its
own goodbye, which `make-patches.py` translates.

### Songs or modes are locked
- In `server/config.ini`, section `[sdvx@asphyxia]`: `unlock_all_songs`, `unlock_all_navigators`,
  `unlock_all_appeal_cards` to `true`. At the top: `enable_paseli=true`.
- `python3 tweak-asphyxia.py server/plugins/sdvx@asphyxia`: otherwise unlocking the appeal cards cancels the navigators.
  It also keeps the BLASTER energy full.
- **Turn Free Play off** (test mode, COIN OPTIONS). With Free Play the game blocks PREMIUM TIME and BLASTER. Pay with the
  virtual PASELI of your own server.
- A "no entry" sign on high levels: LIGHT START has a level limit. Choose STANDARD START or PREMIUM TIME.

### SVSE 5 controller
Same as for VIVID WAVE, see [there](../README.md#svse-5-controller). Start with `SDVX_KNOBS=1 ./launch.sh`.

## Not tested
- Registering a new card inside the game after the 60 fps fix (before it, the menu took no input).
- Other game versions, a real Valkyrie cabinet, other controllers.

## License
MIT, see [`LICENSE`](../LICENSE).
