"""A game with changed blocks: do all other blocks and every pointer of the maps still lead to the right bytes?

    python tools/formats/packed/packedtest.py mod [--build-dir build/packed-mod]

Changes 64 bytes in the middle of one block of the background pictures (D6:0000), of the layouts of three maps and of the tiles of a map, so that these no longer
pack as well as before, and one byte of the groups of enemies, builds with --mod, and reads the new ROM: every block that no other codec has as a range, at the address the linker gave it, must unpack to its
file (a block that another codec has as a file of its own is changed by the hook change_block of that codec), every pointer in the directory of the maps must lead to the block it led to before, and every one in the groups of enemies to the same colours. Without the emulator.
"""
import argparse
import os
import random
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (ROOT, os.path.join(ROOT, "tools"), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import battle_groups            # noqa: E402
import map_directory            # noqa: E402
import packed_list as L         # noqa: E402
import packedtree as T          # noqa: E402
import packing as P             # noqa: E402
import plugin                   # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import to_off     # noqa: E402


def contents(tree, blocks):
    """{number: bytes} of all blocks, from the files of all codecs. The directory of the maps is not among them: it holds addresses."""
    others, out = T.given(os.path.join(tree, "packed")), {}
    for b in blocks:
        if b.address == map_directory.ADDRESS:
            continue
        if b.number in others:
            out[b.number] = others[b.number]
        else:
            with open(os.path.join(tree, "packed", T.file_name(b)), "rb") as f:
                out[b.number] = f.read()
    return out


def change(tree, blocks):
    owner = {n: codec for codec in plugin.CODEC_NAMES if plugin.hook(codec, "packed_blocks") for n in plugin.hook(codec, "packed_blocks")(tree)}
    for b in blocks:
        if b.number in owner:
            plugin.hook(owner[b.number], "change_block")(tree, b.number, random.Random(b.number))
            continue
        path = os.path.join(tree, "packed", T.file_name(b))
        with open(path, "rb") as f:
            data = bytearray(f.read())
        at = len(data) // 2
        data[at:at + 64] = random.Random(b.number).randbytes(64)
        with open(path, "wb") as f:
            f.write(data)


def mod(build):
    game = profile.current()
    old, tree = game.read_rom(), build + "-assets"
    blocks = T.own_blocks(old)
    maps = map_directory.load(old).pointers()
    used = {to_off(a) for _at, kind, a in maps if kind == "MapLayout"}
    chosen = [b for b in blocks if b.address == 0xD60000]
    for run in L.runs(blocks):                  # maps with other blocks behind them, in three banks, two of them below $80
        b = next((b for b in run[:-1] if b.off in used and b.length > 1000 and b.number not in L.EXCEPTIONS), None)
        if b and b.address >> 16 not in [c.address >> 16 for c in chosen] and (b.address < 0x800000 or len(chosen) < 2) and len(chosen) < 4:
            chosen.append(b)
    sheets = {to_off(a) for _at, kind, a in maps if kind == "MapTiles"}
    chosen += [b for b in blocks if b.off in sheets and b.address >> 16 not in [c.address >> 16 for c in chosen]][:1]
    if len(chosen) != 5:
        raise SystemExit("packedtest: found only %d blocks to change" % len(chosen))
    for d in (build, tree):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(os.path.dirname(T.assets_dir()), tree)
    before = contents(tree, blocks)
    change(tree, chosen)
    groups = [b for b in blocks if b.address == battle_groups.ADDRESS]
    path = os.path.join(tree, "stats", "groups.toml")         # their block is text of the codec "stats"
    with open(path, encoding="utf-8") as f:
        text = f.read()
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.replace("\nflags = 0\n", "\nflags = 1\n", 1))
    files = contents(tree, blocks)
    old_groups = battle_groups.Groups(files[groups[0].number])
    for b in chosen:
        print("changed %s: packed %d bytes, before %d" % (b.name, len(P.pack(files[b.number])), b.size))
    if {n for n in files if files[n] != before[n]} != {b.number for b in chosen + groups}:
        raise SystemExit("packedtest: the change did not reach the blocks")
    r = subprocess.run([sys.executable, "tools/build.py", "--build-dir", build, "--mod", "--map", "--assets", tree], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("packedtest: the build failed\n" + (r.stdout + r.stderr)[-2000:])
    with open(os.path.join(build, game.name + ".sfc"), "rb") as f:
        new = f.read()
    with open(os.path.join(build, game.name + ".labels"), encoding="utf-8") as f:
        labels = {m[2]: int(m[1], 16) for m in re.finditer(r"^al ([0-9A-Fa-f]+) \.(\w+)", f.read(), re.M)}
    wrong, moved, place = [], 0, {}
    for b in blocks:
        a = place[b.address] = labels.get(b.name) or labels["__mod_%06X" % b.address]     # the name a changed build gives to places without a label
        moved += a != b.address
        if b.address not in T.SOURCES and P.unpack(new, to_off(a))[0] != files[b.number]:
            wrong.append("%s at %06X unpacks to other bytes" % (b.name, a))
    now = map_directory.Directory(P.unpack(new, to_off(place[map_directory.ADDRESS]))[0]).pointers()
    followed = 0
    for (at, kind, a), (at2, kind2, a2) in zip(maps, now, strict=True):
        if kind in map_directory.RAW:
            good = old[to_off(a):to_off(a) + 32] == new[to_off(a2):to_off(a2) + 32]
        else:
            good = place.get(a) == a2
        followed += a != a2
        if (at, kind) != (at2, kind2) or not good:
            wrong.append("the pointer at $%X of the directory (%s) leads to %06X" % (at, kind, a2))
    for b in groups:
        now = battle_groups.Groups(P.unpack(new, to_off(place[b.address]))[0])
        fields = {i for at, _k, _a in old_groups.pointers() for i in (at, at + 1)}
        if any(x != y for i, (x, y) in enumerate(zip(old_groups.data, now.data, strict=True)) if i not in fields):
            wrong.append("%s unpacks to other bytes" % b.name)
        for (at, _k, a), (_at2, _k2, a2) in zip(old_groups.pointers(), now.pointers(), strict=True):
            if old[to_off(a):to_off(a) + 32] != new[to_off(a2):to_off(a2) + 32]:
                wrong.append("the pointer at $%X of the groups of enemies leads to %06X" % (at, a2))
    print("\n".join(wrong[:20]))
    print("packedtest mod: %d of %d blocks at another address, %d of %d pointers of the maps changed, %d wrong" % (moved, len(blocks), followed, len(maps), len(wrong)))
    return int(bool(wrong) or not moved or not followed or len(new) != len(old))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("mod",))
    ap.add_argument("--build-dir", default="build/packed-mod")
    return mod(os.path.join(ROOT, ap.parse_args().build_dir))


if __name__ == "__main__":
    sys.exit(main())
