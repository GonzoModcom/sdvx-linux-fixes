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
RESYNC = "Music Resync Limit 25 ms"
WANTED = {ENGLISH, RESYNC, "Freeze Timer"}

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
