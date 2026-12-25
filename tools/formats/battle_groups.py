"""The groups of enemies, the unpacked block at C9:E000 (C8:0002 unpacks it to 7F:C000): where its pointers are.

    words 0-371         for each group the offset of its record, chosen by $03C0 (C8:0033)
    a record            7 bytes for each enemy (kind, a byte, x, y, a byte: C8:00B0-00DF), a byte 0, a byte, and three addresses of colours in bank DA

    python tools/formats/battle_groups.py               the number of records, and what lies between them
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import packing as P             # noqa: E402

ADDRESS = 0xC9E000
SIZE = 0x2BE6
ENEMY = 7
COLOURS = 0xDA0000


class Groups:
    def __init__(self, data):
        self.data = data
        if len(data) != SIZE:
            raise P.PackError("the groups of enemies have another size: %d bytes, not %d" % (len(data), SIZE))
        self.starts = [self.word(at) for at in range(0, self.word(0), 2)]

    def word(self, at):
        return int.from_bytes(self.data[at:at + 2], "little")

    def record(self, start):
        """-> (offset of the three addresses, end)"""
        at = start
        while self.data[at]:
            at += ENEMY
        return at + 2, at + 8

    def pointers(self):
        """[(offset, kind, address)]"""
        return [(at, "colours", COLOURS | self.word(at)) for s in sorted(set(self.starts)) for at in range(self.record(s)[0], self.record(s)[1], 2)]


def load(rom):
    from snesdis.c816 import to_off
    return Groups(P.unpack(rom, to_off(ADDRESS))[0])


def main():
    from snesdis import profile
    d = load(profile.current().read_rom())
    at = d.word(0)
    for s in sorted(set(d.starts)):
        if s != at:
            print("  $%X-$%X lies in no record" % (at, s))
        at = d.record(s)[1]
    targets = {t for _a, _k, t in d.pointers()}
    print("%d groups, $%X-$%X of $%X bytes; %d addresses of %d sets of colours, $%06X-$%06X" % (
        len(d.starts), d.word(0), at, SIZE, len(d.pointers()), len(targets), min(targets), max(targets)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
