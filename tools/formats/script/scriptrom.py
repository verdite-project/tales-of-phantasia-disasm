"""Where the scripts are in the ROM, and which maps use them (docs/script.md)."""
import functools
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import map_directory            # noqa: E402
import packed_list              # noqa: E402
import packing                  # noqa: E402
from snesdis.c816 import to_off     # noqa: E402

TABLE, COUNT = 0xE80000, 50     # two addresses for each script: events, texts
RAM, RAM_END = 0x7EBFA0, 0x7F0000       # both blocks unpacked, one behind the other
WORLD_RECORDS, WORLDS, FIRST_WORLD = 0xCB0000, 4, 1024
ROOM = 0x100                    # behind the texts, for the lines that a chest writes there (C6:8F1F)
LIMIT = RAM_END - RAM - ROOM


def blocks(rom):
    """[(number of the block of events, its address, number and address of the texts)]"""
    known = {to_off(b.address): b for b in packed_list.blocks(rom)}
    out = []
    for i in range(COUNT):
        pair = []
        for k in range(2):
            at = to_off(TABLE) + 6 * i + 3 * k
            b = known[to_off(int.from_bytes(rom[at:at + 3], "little"))]
            pair += [b.number, b.address]
        out.append(tuple(pair))
    return out


@functools.lru_cache(1)
def unpacked(rom):
    """[(events, texts)] of the ROM"""
    return [(packing.unpack(rom, to_off(a))[0], packing.unpack(rom, to_off(b))[0]) for _n, a, _m, b in blocks(rom)]


def users(rom):
    """{script: [map]}. Word 0 of a map's record in the directory EF:3800 is the number of its script; the four worlds, maps 1024 to 1027, have it in
    word 0 of their records of 24 bytes at CB:0000."""
    d = map_directory.load(rom)
    out = {}
    for m, start in enumerate(d.starts):
        out.setdefault(d.word(start), []).append(m)
    for i in range(WORLDS):
        at = to_off(WORLD_RECORDS) + 24 * i
        out.setdefault(int.from_bytes(rom[at:at + 2], "little"), []).append(FIRST_WORLD + i)
    return out
