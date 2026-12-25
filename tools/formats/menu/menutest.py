"""A game with changed menus, and what the codec refuses.

    python tools/formats/menu/menutest.py errors
    python tools/formats/menu/menutest.py mod [--build-dir build/menu-mod]

`mod` changes something in every file of assets/menu/, builds with --mod and reads the new ROM: each range must hold what the
files say, at the place where the linker put it, and the ranges that no change touches must be as before. `errors` gives the codec what
cannot be written. Both without the emulator; tools/game/menuplay.py shows the changed pages in the running game.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (ROOT, os.path.join(ROOT, "tools"), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import menutables as T                  # noqa: E402
import menutree as M                    # noqa: E402
from snesdis import profile             # noqa: E402
from snesdis.c816 import to_off         # noqa: E402

# file, what stands there, what comes instead, (range, offset, bytes) that must be in the ROM
CHANGES = [
    ("texts.toml", 'text = 0x7531, map = "windows", x = 10, y = 2', 'text = 0x7531, map = "windows", x = 11, y = 3', ("texts_main", 5, bytes([0, 0x31, 0x75, 0xD6, 0x20]))),
    ("windows.toml", '"25F4 25F5 25F5', '"25F4 2540 25F5', ("windows_yes_no", 2, bytes([0x40, 0x25]))),
    ("windows.toml", '[ask]\nrows = [\n  "25F4 25F5', '[ask]\nrows = [\n  "25F4 2540', ("windows_ask", 2, bytes([0x40, 0x25]))),
    ("scroll.toml", "{ lines = 8, scroll = -1 }", "{ lines = 9, scroll = -2 }", ("scroll_main", 0, bytes([9, 0xFE, 0xFF]))),
    ("layers.toml", "{ lines = 63, main = 0x14, sub = 0x08 }", "{ lines = 62, main = 0x15, sub = 0x08 }", ("layers_items", 0, bytes([62, 0x15, 8]))),
    ("layers_main.toml", "{ lines = 47, main = 0x16 }", "{ lines = 46, main = 0x16 }", ("main_equip", 0, bytes([46, 0x16]))),
    ("places.toml", "[main_cursor]\nrows = [\n  [8, 14]", "[main_cursor]\nrows = [\n  [9, 15]", ("places_main_cursor", 0, bytes([9, 15]))),
    ("lists.toml", "art_flags = [\n  1, 2", "art_flags = [\n  3, 2", ("lists_art_flags", 0, bytes([3, 2]))),
    ("towns.toml", "prices = [\n  [ 65000", "prices = [\n  [   777", ("towns_prices", 0, bytes([9, 3, 0]))),
]


def change(tree):
    """Writes CHANGES into the files of the directory `tree`."""
    for name, old, new, _place in CHANGES:
        path = os.path.join(tree, name)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if old not in text:
            raise SystemExit("menutest: %s does not have %r" % (name, old))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace(old, new, 1))


def make(build, edit=change):
    """A build from a copy of the assets that `edit` has changed. (ROM, {label: address}, directory of the files)"""
    game, tree = profile.current(), build + "-assets"
    for d in (build, tree):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(os.path.dirname(M.assets_dir()), tree)
    edit(os.path.join(tree, "menu"))
    r = subprocess.run([sys.executable, "tools/build.py", "--build-dir", build, "--mod", "--map", "--assets", tree], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("menutest: the build failed\n" + (r.stdout + r.stderr)[-2000:])
    with open(os.path.join(build, game.name + ".sfc"), "rb") as f:
        rom = f.read()
    with open(os.path.join(build, game.name + ".labels"), encoding="utf-8") as f:
        labels = {m[2]: int(m[1], 16) for m in re.finditer(r"^al ([0-9A-Fa-f]+) \.(\w+)", f.read(), re.M)}
    return rom, labels, os.path.join(tree, "menu")


def mod(build):
    rom, labels, tree = make(build)
    before, want, wrong, differ = M.original(profile.current().read_rom()), M.build(tree), [], 0
    changed = {c[3][0] for c in CHANGES}
    for name, (address, size, label, *_rest) in T.ranges().items():
        at = to_off(labels.get(label) or labels["__mod_%06X" % address])
        found = rom[at:at + size]
        differ += sum(a != b for a, b in zip(found, before[name]))
        if found != want[name] or (found == before[name]) == (name in changed):
            wrong.append(name)
        for _f, _o, _n, (table, k, data) in CHANGES:
            if table == name and found[k:k + len(data)] != data:
                wrong.append("%s +%d is %s and not %s" % (name, k, found[k:k + len(data)].hex(), data.hex()))
    print("\n".join(wrong + ["menutest mod: %d changes in %d files, %d bytes differ, %d wrong" % (len(CHANGES), len(T.FILES), differ, len(wrong))]))
    return int(bool(wrong) or len({c[0] for c in CHANGES}) != len(T.FILES))


BAD = [
    ("texts.toml", "x = 10, y = 2", "x = 32, y = 2"), ("texts.toml", "x = 10, y = 2", "x = 10, y = 64"), ("texts.toml", 'map = "windows"', 'map = "window"'),
    ("texts.toml", "palette = 0", "palette = 8"), ("texts.toml", "palette = 0, ", ""), ("texts.toml", "[main]", "[mine]"),
    ("texts.toml", "text = 0x7530", "text = 29999"), ("texts.toml", "text = 0x7530", "text = 0"), ("layers_main.toml", "main = 0x16", "main = 0x40"),
    ("texts.toml", "rows = [\n", 'rows = [\n  { palette = 0, text = 0x7530, map = "windows", x = 17, y = 4 },\n'),
    ("windows.toml", '"25F4 25F5', '"25F4 25F'), ("windows.toml", '"25F4 25F5', '"25F5'), ("windows.toml", "rows = [\n", 'rows = [\n  "0000 0000 0000 0000 0000 0000 0000 0000",\n'),
    ("scroll.toml", "lines = 8,", "lines = 128,"), ("scroll.toml", "lines = 8,", "lines = 0,"), ("scroll.toml", "scroll = -1", "scroll = 40000"),
    ("layers.toml", "main = 0x14", "main = 256"), ("layers_main.toml", "lines = 47", "lines = 1.5"),
    ("places.toml", "[8, 14]", "[8, 256]"), ("places.toml", "[8, 14]", "[8]"), ("places.toml", "  [8, 14],\n", ""),
    ("lists.toml", "art_flags = [\n  1,", "art_flags = [\n"), ("lists.toml", "art_flags = [\n  1,", "art_flags = [\n  -1,"),
    ("towns.toml", "[ 65000", "[16777216"), ("towns.toml", "prices", "price"),
]


def errors():
    rom, top, bad = profile.current().read_rom(), os.path.join(ROOT, "build", "menu-errors"), 0
    data = M.original(rom)
    os.makedirs(top, exist_ok=True)
    for name, old, new in BAD:
        text = T.FILES[name][0](data)
        body = text.index("\n\n")
        if old not in text[body:]:
            raise SystemExit("menutest: %s does not have %r" % (name, old))
        with open(os.path.join(top, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text[:body] + text[body:].replace(old, new, 1))
        try:
            M.build(top, [name])
            print("%s: %r was taken" % (name, new))
            bad += 1
        except T.MenuError:
            pass
    print("menutest errors: %d of %d wrong values are refused" % (len(BAD) - bad, len(BAD)))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("mod", "errors"))
    ap.add_argument("--build-dir", default="build/menu-mod")
    a = ap.parse_args()
    return errors() if a.command == "errors" else mod(os.path.join(ROOT, a.build_dir))


if __name__ == "__main__":
    sys.exit(main())
