#!/usr/bin/env python3
"""Finds clicks that repeat at a fixed audio block size, and short dropouts. Needs numpy.

Record the game's own stream at its native rate while music plays:
  pactl list sink-inputs        # note object.serial and node.latency of "SpiceTools"
  timeout 60 pw-record --target SERIAL --rate RATE --channels 2 --format s16 rec.wav
  python3 measure-crackle.py rec.wav BLOCK

node.latency is BLOCK/RATE: 882/44100 (VIVID WAVE) -> RATE 44100, BLOCK 882
                            480/48000 (EXCEED GEAR) -> RATE 48000, BLOCK 480
The script takes the rate from the file, 44100 and 48000 Hz work.

Real crackle measured 4.5 and up. Rhythmic music alone reached 1.6: if unsure, record the same music
with another buffer size and test the SAME block size again. If the value stays, it is the music.

"clean" is no proof of clean sound: clicks at irregular times, such as small jumps in the playback
position, are not found. Let someone listen as well.

Always test the real block size. Testing a fixed 10 ms grid misses clicks at any other size.
"""
import sys
import wave

import numpy as np

if len(sys.argv) != 3:
    sys.exit(__doc__)
block = int(sys.argv[2])
with wave.open(sys.argv[1]) as w:
    rate = w.getframerate()
    if rate not in (44100, 48000) or (w.getnchannels(), w.getsampwidth()) != (2, 2):
        sys.exit("Need 44100 or 48000 Hz, 2 channels, s16")
    a = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).astype(float)[rate // 2:]


def highs(x):
    """Level above 14.5 kHz relative to its surroundings: clicks stand out, music mostly does not."""
    X = np.fft.rfft(x)
    X[np.fft.rfftfreq(len(x), 1 / rate) < 14500] = 0
    h = abs(np.fft.irfft(X, len(x)))
    win = rate // 10 + 1      # 0.1 s
    env = np.convolve(h, np.ones(win) / win, "same")
    return np.minimum(np.where(env < .5, 1, h / (env + 1e-9)), 20)


def peak(h, size):
    m = h[:len(h) // size * size].reshape(-1, size).mean(0)
    return m.max() / np.median(m)


here, other = [], []
piece = 5 * rate      # 5 s pieces, the phase can jump
for s in range(0, len(a) - piece + 1, piece):
    x = a[s:s + piece, 0]
    if x.std() < 60:
        continue
    h = highs(x)
    here.append(peak(h, block))
    other.append(np.median([peak(h, block + d) for d in (-7, -5, -3, 3, 5, 7)]))
if not here:
    sys.exit("Recording too short or too quiet")
p, q = np.median(here), np.median(other)
print(f"block {block}: peak {p:.2f}, neighbouring sizes {q:.2f} ->", "CRACKLE" if p > 2.5 * q else "unclear, could be the music" if p > 1.3 * q else "clean")

quiet = np.r_[0, (abs(a).max(1) <= 1).astype(int), 0]
edge = np.flatnonzero(np.diff(quiet))
gaps = [(round(float(s) / rate + .5, 2), int(e - s)) for s, e in zip(edge[::2], edge[1::2])
        if e - s >= 4 and abs(a[max(0, s - 40):s]).max(initial=0) > 300]
print("dropouts (second, samples):", gaps or "none")
