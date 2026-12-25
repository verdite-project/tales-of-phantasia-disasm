"""assets/stats/ as a whole: out of the ROM, and back into the ranges and the packed blocks."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packed_list                      # noqa: E402
import packing                          # noqa: E402
import statfile                         # noqa: E402
import stattables as T                  # noqa: E402
from snesdis import profile             # noqa: E402
from snesdis.c816 import to_off         # noqa: E402


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "stats")


def block(rom, number):
    return packing.unpack(rom, next(b.off for b in packed_list.blocks(rom) if b.number == number))[0]


def original(rom):
    """{name: bytes} of the ranges and of the two unpacked blocks."""
    out = {n: bytes(rom[to_off(a):to_off(a) + size]) for n, (a, size) in T.RANGES.items()}
    for number, name in T.BLOCKS.items():
        out[name] = block(rom, number)
    return out


def extract(rom, top, only_missing=False):
    data = original(rom)
    os.makedirs(top, exist_ok=True)
    for name, (text, _back) in T.FILES.items():
        path = os.path.join(top, name)
        if only_missing and os.path.isfile(path):
            continue
        with open(path + ".new", "w", encoding="utf-8", newline="\n") as f:
            f.write(text(data))
        os.replace(path + ".new", path)         # the codec of the packed blocks may be reading at the same time


def build(top, files=T.FILES):
    out = {}
    for name in files:
        path = os.path.join(top, name)
        out.update(T.FILES[name][1](statfile.read(path), path))
    for name, data in out.items():
        if name in T.RANGES and len(data) != T.RANGES[name][1]:
            raise statfile.StatError("%s: %d bytes instead of %d" % (name, len(data), T.RANGES[name][1]))
    return out


def compare(rom, built):
    return sorted(n for n, data in original(rom).items() if built.get(n) != data)


def packed_blocks(top):
    """{number: bytes} of the packed blocks from the files below `top`, the directory of all assets; a missing file is as in the ROM."""
    out, rom = {}, profile.current().read_rom()
    for name in ("monsters.toml", "groups.toml"):
        path = os.path.join(top, "stats", name)
        if os.path.isfile(path):
            out.update(T.FILES[name][1](statfile.read(path), path))
    return {number: out[name] if name in out else block(rom, number) for number, name in T.BLOCKS.items()}
