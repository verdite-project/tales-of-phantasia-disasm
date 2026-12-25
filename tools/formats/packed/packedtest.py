"""A game with changed blocks: do all other blocks and every pointer of the maps still lead to the right bytes?

    python tools/formats/packed/packedtest.py mod [--build-dir build/packed-mod]

Changes 64 bytes in the middle of one block of the background pictures (D6:0000) and of three blocks of the map archive, so that these no longer pack as
well as before, builds with --mod, and reads the new ROM: every block of this codec, at the address the linker gave it, must unpack to its
file, and every pointer in the directory of the maps must lead to the block it led to before, every one in the groups of enemies, of which
one is changed as well, to the same colours. Without the emulator.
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
from snesdis import profile     # noqa: E402
from snesdis.c816 import to_off     # noqa: E402


def change(tree, blocks):
    for b in blocks:
        path = os.path.join(tree, "packed", T.file_name(b))
        with open(path, "rb") as f:
            data = bytearray(f.read())
        at = len(data) // 2
        data[at:at + 64] = random.Random(b.number).randbytes(64)
        with open(path, "wb") as f:
            f.write(data)
        print("changed %s: packed %d bytes, before %d" % (b.name, len(P.pack(bytes(data))), b.size))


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
    if len(chosen) != 4:
        raise SystemExit("packedtest: found only %d blocks to change" % len(chosen))
    for d in (build, tree):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(os.path.dirname(T.assets_dir()), tree)
    change(tree, chosen)
    groups = [b for b in blocks if b.address == battle_groups.ADDRESS]
    for b in groups:
        with open(os.path.join(tree, "packed", T.file_name(b)), "r+b") as f:
            old_groups = battle_groups.Groups(bytearray(f.read()))
            at = old_groups.starts[1] + 1               # the byte behind the kind of the first enemy
            old_groups.data[at] ^= 1
            f.seek(0)
            f.write(old_groups.data)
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
        path = os.path.join(tree, "packed", T.file_name(b))
        if b.address not in T.SOURCES:
            with open(path, "rb") as f:
                if P.unpack(new, to_off(a))[0] != f.read():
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
