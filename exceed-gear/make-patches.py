#!/usr/bin/env python3
"""Adds an English patch and a crackle fix to spice2x and switches them on together with "Freeze Timer".
Close the game first.

  python3 make-patches.py [--dry-run] [--force] [folder with contents/ and prefix/]

Nothing in the game files is changed. spice2x applies the patches in memory on every start.
The script reads soundvoltex.dll to find the places to change, and copies the patches for your version out of
your own spice64.exe. It writes two files:
  contents/patches.json                       list of patches
  prefix/.../spicetools_patch_manager.json    which of them are on
An existing file is only replaced with --force, the old one is then kept as *.bak.

English: the game ships English graphics and texts but picks the language from its region. The patch answers
"English" in the two places that choose graphics and texts. The region itself stays as it is.

Dialogs: a few windows (PASELI, PIN, maintenance) only exist in Japanese. The patch overwrites these texts in memory.
They are found by checksum, so this file does not contain the original texts.

Crackle: the game sets the music hard to its song clock when they are more than 12 ms apart. The patch makes it 25 ms.
"""
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

ENGLISH = "English (graphics + text)"
DIALOG = "English dialogs (PASELI, PIN)"
RESYNC = "Music Resync Limit 25 ms"
WANTED = {ENGLISH, DIALOG, RESYNC, "Freeze Timer"}
# Start of the SHA-256 of a piece of Japanese text (between markup and placeholders) -> English
DIALOGS = {
    "a578bb602433": "Thank you very much!",
    "28c6221870f7": "Did you have fun playing?",
    "d6ce755f6f40": "You had better look forward",
    "72e71cebef72": "to the next updates!",
    "df4f1a323921": "Nice playing!",
    "31604ac6dd4b": "Don't forget your stuff!",
    "68c002766aa0": "Opponent found!",
    "f77f2fc52077": "Press START to begin",
    "61bfbd4aaaea": "* NOTICE *",
    "80ad1d866cce": "While a balance is shown at the bottom,",
    "4cfc86954ae9": "PASELI can still be used.",
    "a16530c602a7": "Before you leave, always end the game and",
    "67dd42a316bc": "take your e-amusement pass with you.",
    "3fd5b71e4d7c": "Press the START button.",
    "4adf7a53c34e": "Checking PASELI...",
    "8f8cccb57dab": "PASELI is not available.",
    "231f12f8782b": "The server is under maintenance.",
    "6c987326f17b": "Not enough PASELI balance.",
    "78175d754e6d": "    Cost ",
    "7032f26360a3": " Balance ",
    "fb7c1302b8da": "PASELI has been used.",
    "732c173be5af": "Could not check PASELI.",
    "97b0a3a3a8e6": "The server is under maintenance.",
    "baac53b02be0": " \u3010Yes\u3011 <-> \u3000No\u3000",
    "c17da254062f": " \u3000Yes   <-> \u3000No\u3000",
    "da9667a9bf5e": "print",
    "231244728ba3": " \u3000Yes   <-> \u3010No\u3011",
    "483976905a06": "game",
    "280e7931d157": "card",
    "d1371e7fc879": "PASELI use is now above",
    "f073fa9cb214": ".",
    "e3780d95edb6": "Menus with extra charges can",
    "649b9688abc4": "no longer be selected.",
    "30dd9f5cad7f": "    Continue the ",
    "89a53b693ef2": "?",
    "3d014762a033": "   ",
    "4f1af2bcfe0b": "Select with a knob, confirm with START",
    "a17212342089": "PASELI payment was cancelled.",
    "e1f4565cf50b": "Please wait a moment",
    "3eeb7add99fe": "Please enter your PIN.",
    "78adf9d257e2": "Wrong PIN!",
    "103421440a1a": "Please enter it again",
    "8ddb95d7f276": "PIN accepted",
    "8195f2d0755a": "Could not check the PIN",
    "dd05e374dc4e": "The default PASELI (VIRTUAL COIN) settings were updated\nbecause the sales tax rate has changed.\n\nPlease check VIRTUAL COIN in TEST MODE.\n\n* This is shown on the first start and when\n  the server changes the tax rate.\n\n\u3000 \u3000TEST BUTTON = start in TEST MODE",
    "9e5f8c361722": " \n \nThe price settings were reset by a version update.\n \nPlease check COIN OPTIONS and VIRTUAL COIN in TEST MODE.",
    "1b5e9cafd2d7": "\n \n\u3000 \u3000TEST BUTTON = TEST MODE",
}

flags = {a for a in sys.argv[1:] if a.startswith("--")}
rest = [a for a in sys.argv[1:] if not a.startswith("--")]
if flags - {"--dry-run", "--force"} or len(rest) > 1:
    sys.exit(__doc__)
base = Path(rest[0] if rest else Path(__file__).resolve().parent)
contents = base / "contents"


def game_id():
    text = (contents / "prop/ea3-config.xml").read_bytes()
    out = []
    for tag in (b"model", b"dest", b"spec", b"rev", b"ext"):
        m = re.search(rb"<" + tag + rb"\b[^>]*>\s*([^<\s]+)\s*</" + tag + rb">", text)
        if not m:
            sys.exit(f"No <{tag.decode()}> in contents/prop/ea3-config.xml (binary XML is not supported)")
        out.append(m[1].decode())
    return out


def find_calls(dll):
    """The call that picks the graphics and the one that picks the texts, right after each other."""
    def target(o):
        return o + 5 + struct.unpack_from("<i", dll, o + 1)[0]
    first = [m.start() for m in re.finditer(rb"\xe8....\x8b\xf8\x41\x8b\xdc", dll, re.S)]
    second = [m.start() for m in re.finditer(
        rb"\xe8....\x85\xc0\x74.\x83\xe8\x01\x74.\x83\xe8\x01\x74.\x83\xf8\x01\x75", dll, re.S)]
    hits = [(a, b) for a in first for b in second if 0 < b - a < 400 and target(a) == target(b)]
    if len(hits) != 1:
        sys.exit(f"Expected one match in soundvoltex.dll, found {len(hits)}. This game version is not supported.")
    return hits[0]


def find_resync_limit(dll):
    """The 12.0 (double, ms) that the music position is compared with."""
    pe = struct.unpack_from("<I", dll, 0x3C)[0]
    count, opt = struct.unpack_from("<H", dll, pe + 6)[0], struct.unpack_from("<H", dll, pe + 20)[0]
    sections = [struct.unpack_from("<IIII", dll, pe + 24 + opt + 40 * i + 8) for i in range(count)]
    def rva(o):
        return next((o - raw + va for _, va, size, raw in sections if raw <= o < raw + size), None)
    def offset(v):
        return next((v - va + raw for _, va, size, raw in sections if va <= v < va + size), None)
    hits = set()
    # movss xmm6, [1000.0] / comisd xmm0, [limit] / jbe
    for m in re.finditer(rb"\xf3\x0f\x10\x35....\x66\x0f\x2f\x05(....)\x76", dll, re.S):
        o = offset(rva(m.end() - 1) + struct.unpack("<i", m[1])[0])
        if o and abs(struct.unpack_from("<d", dll, o)[0] - 12) < 0.001:
            hits.add(o)
    if len(hits) != 1:
        sys.exit(f"Expected one resync limit in soundvoltex.dll, found {len(hits)}. This game version is not supported.")
    return hits.pop()


def find_dialogs(dll):
    """Overwrite every text whose Japanese pieces are all in DIALOGS. Markup and placeholders stay as they are."""
    hits = []
    for m in re.finditer(rb"[^\0]{4,}", dll):
        if not re.search(rb"[\x81-\x9f\xe0-\xea]", m[0]):
            continue
        try:
            parts = re.split(r"(\[[^\[\]\u3010\u3011]*\]|%[-\d]*[a-z])", m[0].decode("cp932"))
        except UnicodeDecodeError:
            continue
        for i in range(0, len(parts), 2):
            key = hashlib.sha256(parts[i].encode("cp932")).hexdigest()[:12]
            parts[i] = DIALOGS.get(key, parts[i])
        text = "".join(parts)
        new = text.encode("cp932")
        if new == m[0] or re.search("[\u3041-\u3093\u30a1-\u30f6\u4e00-\u9fa0]", text):
            continue
        room = m.end()
        while room < len(dll) and dll[room] == 0:
            room += 1
        size = max(len(m[0]), len(new))
        if m.start() + size < room:     # keep the closing zero
            hits.append((len(parts) > 1, m.start(), size, new.ljust(size, b"\0")))
    # a single word without markup only counts next to a real dialog
    dialogs = [o for markup, o, _, _ in hits if markup]
    return [{"dllName": "soundvoltex.dll", "dataOffset": o, "dataDisabled": dll[o:o + size].hex().upper(),
             "dataEnabled": new.hex().upper()}
            for markup, o, size, new in hits if markup or any(abs(o - d) < 4096 for d in dialogs)]


def spice_patches(datecode):
    """Patches that spice2x itself brings for this exact version (a patches.json hides the built-in list)."""
    exe = (contents / "spice64.exe").read_bytes()
    for m in re.finditer(rb'\[\s*\{\s*"[A-Za-z]+"\s*:', exe):
        end = exe.find(b"\0", m.start())
        try:
            data, _ = json.JSONDecoder().raw_decode(exe[m.start():end if end > 0 else None].decode("utf-8", "replace"))
        except ValueError:
            continue
        if any(isinstance(p, dict) and "gameCode" in p for p in data):
            return [{k: v for k, v in p.items() if k != "preset"} for p in data
                    if p.get("gameCode") == "KFC" and p.get("dateCode") == datecode]
    return []


def patch_hash(p):      # same as patch_hash() in spice2x
    h = hashlib.sha256(p["gameCode"].encode() + struct.pack("<ii", p["dateCode"], p["dateCode"]))
    h.update((p["name"] + p["description"]).encode())
    return h.hexdigest()


def is_on(p, dll):
    """Already applied to the file on disk?"""
    for m in p.get("patches", []):
        new = bytes.fromhex(m["dataEnabled"])
        if m.get("dllName") != "soundvoltex.dll" or dll[m["dataOffset"]:m["dataOffset"] + len(new)] != new:
            return False
    return bool(p.get("patches"))


def write(path, data):
    if path.exists():
        if "--force" not in flags:
            sys.exit(f"{path} exists, use --force to replace it")
        backup = path.with_name(path.name + ".bak")
        if not backup.exists():
            path.rename(backup)
    path.write_text(json.dumps(data, indent=1))


model, dest, spec, rev, ext = game_id()
if model != "KFC":
    sys.exit(f"Unexpected game: {model}")
dll = (contents / "soundvoltex.dll").read_bytes()
patches = spice_patches(int(ext))
patches.append({
    "gameCode": "KFC", "dateCode": int(ext), "name": ENGLISH, "type": "memory",
    "description": "Uses the English graphics and texts that ship with the game",
    "patches": [{"dllName": "soundvoltex.dll", "dataOffset": o, "dataDisabled": dll[o:o + 5].hex().upper(),
                 "dataEnabled": "B802000000"} for o in find_calls(dll)]})   # mov eax, 2
dialogs = find_dialogs(dll)
if dialogs:
    patches.append({
        "gameCode": "KFC", "dateCode": int(ext), "name": DIALOG, "type": "memory",
        "description": "Translates the dialogs that only exist in Japanese", "patches": dialogs})
else:
    print("No known Japanese dialogs found in this version, they stay as they are.")
limit = find_resync_limit(dll)
patches.append({
    "gameCode": "KFC", "dateCode": int(ext), "name": RESYNC, "type": "memory",
    "description": "Music is only reset to the song clock when it is more than 25 ms off (game default: 12 ms)",
    "patches": [{"dllName": "soundvoltex.dll", "dataOffset": limit, "dataDisabled": dll[limit:limit + 8].hex().upper(),
                 "dataEnabled": struct.pack("<d", 25).hex().upper()}]})

on = [p for p in patches if p["name"] in WANTED or is_on(p, dll)]
for p in patches:
    print("[on] " if p in on else "[off]", p["name"])
if not any(p["name"] == "Freeze Timer" for p in patches):
    print("Your spice2x has no Freeze Timer patch for this version.")
if "--dry-run" in flags:
    sys.exit()

users = base / "prefix/drive_c/users"
appdata = [d for d in users.glob("*/AppData/Roaming") if d.parts[-3] != "Public"]
mine = [d for d in appdata if d.parts[-3] == os.environ.get("USER")] or appdata
if len(mine) != 1:
    sys.exit(f"Cannot tell which user folder in {users} to use")
if (contents / "patches").is_dir():
    print("Note: files in contents/patches/ take priority over contents/patches.json")
cfg = mine[0] / "spice2x" / "spicetools_patch_manager.json"
if not cfg.exists():
    cfg = mine[0] / "spicetools_patch_manager.json"
for f in (contents / "patches.json", cfg):
    if f.exists() and "--force" not in flags:
        sys.exit(f"{f} exists, use --force to replace it")
write(contents / "patches.json", patches)
write(cfg, {"auto_apply": [":".join((model, dest, spec, rev, ext))], "patches_enabled": [patch_hash(p) for p in on],
            "union_patches_enabled": {}, "integer_patches_enabled": {}, "remote_url_history": []})
print("Done. Patches show up in the game with F10.")
