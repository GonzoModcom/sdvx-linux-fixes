#!/usr/bin/env python3
"""Two small changes to the SOUND VOLTEX plugin of your own Asphyxia CORE. Stop the server first.

  python3 tweak-asphyxia.py PATH/TO/plugins/sdvx@asphyxia

1. "unlock all appeal cards" threw away the result of "unlock all navigators". Now both work together.
2. BLASTER energy is always full.
Written for plugin 6.7.0. The original is kept as handlers/profiles.ts.orig. Running it twice does no harm.
"""
import re
import sys
from pathlib import Path

if len(sys.argv) != 2:
    sys.exit(__doc__)
f = Path(sys.argv[1]) / "handlers" / "profiles.ts"
old = text = f.read_text(encoding="utf-8")

if "unlockAppealCards(tempItem)" not in text:
    text, n = re.subn(r"(\n\s*tempItem = .*?)unlockAppealCards\(items\) : items\b", r"\1unlockAppealCards(tempItem) : tempItem", text)
    if n != 1:
        sys.exit("Appeal card line not found, nothing changed. Other plugin version?")
if "blasterEnergy: 10000" not in text:
    text, n = re.subn(r"(\n(\s*)code: IDToCode\(profile\.id\),\s*\n\s*\.\.\.profile,)", r"\1\n\2blasterEnergy: 10000,", text)
    if n != 1:
        sys.exit("Profile block not found, nothing changed. Other plugin version?")

if text == old:
    print("Already done.")
else:
    backup = f.with_name(f.name + ".orig")
    if not backup.exists():
        backup.write_text(old, encoding="utf-8")
    f.write_text(text, encoding="utf-8")
    print("Done.")
