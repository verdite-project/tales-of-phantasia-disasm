"""The directory of the maps, the unpacked block at EF:3800 (docs/formats/packing.md): where its pointers are.

    word 0              offset of the first record, B
    words 1-544         for each map the distance of its record from B
    records             of different length; which parts a record has is in its two words of flags

    python tools/formats/map_directory.py               the parts of the directory, what lies between the records, and the kinds of pointers
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import packing as P             # noqa: E402

ADDRESS = 0xEF3800
SIZE = 0xB800
MAPS = 544

# what the three-byte pointers of a record are; the first ones, which every record has
HEAD = ("MapAttributes",) + ("palette",) * 7 + ("MapTiles", "MapTilesUpper", "MapLayout", "MapMetatiles", "MapMetatilesUpper", "colours")
RAW = ("palette", "colours")    # these are not packed: 32 and 224 bytes of colours


class Directory:
    def __init__(self, data):
        self.data = data
        self.base = self.word(0)
        if self.base != 2 + 2 * MAPS or len(data) != SIZE:
            raise P.PackError("the directory of the maps has another size: %d bytes, records from $%X" % (len(data), self.base))
        self.starts = [self.base + self.word(2 + 2 * i) for i in range(MAPS)]

    def word(self, at):
        return int.from_bytes(self.data[at:at + 2], "little")

    def record(self, start):
        """-> ([(offset, kind, address)], end). Pointers that are 0 or $FFFFFF in their upper two bytes are none and are left out."""
        at, out = start + 2, []             # the number of the script in front

        def pointer(kind):
            nonlocal at
            value = int.from_bytes(self.data[at:at + 3], "little")
            if value >> 8 not in (0, 0xFFFF):
                out.append((at, kind, value))
            at += 3
        for kind in HEAD:
            pointer(kind)
        at += 2
        flags, more = self.word(at + 8), self.word(at + 10)
        at += 17
        if more & 0x2000:
            at += 2
        if flags & 0x4000:                  # four sets of tiles that change
            for _ in range(4):
                if self.word(at + 1):
                    pointer("MapMovingTiles")
                    at += 7
                else:
                    at += 3
        for mask in (0x0006, 0x0018, 0x0060):       # how each layer scrolls
            if flags & mask:
                at += 4
        if flags & 0x0001:                  # the third layer
            at += 2
            if more & 0x1000:
                at += 2
            if more & 0x0100:
                pointer("MapThirdLayout")
            pointer("MapThirdTiles")
            pointer("MapThirdMetatiles")
            at += 4
        return out, at

    def records(self):
        """{start: (pointers, end)} of every record a map has."""
        return {s: self.record(s) for s in sorted(set(self.starts))}

    def pointers(self):
        return sorted({f for fields, _end in self.records().values() for f in fields})

    def gaps(self):
        """[(start, end)] of the bytes that belong to no record."""
        out, at = [], self.base
        for start, (_f, end) in self.records().items():
            if start > at:
                out.append((at, start))
            elif start < at:
                raise P.PackError("records of the maps overlap at $%X" % start)
            at = end
        return out + ([(at, len(self.data))] if at < len(self.data) else [])


def load(rom):
    from snesdis.c816 import to_off
    return Directory(P.unpack(rom, to_off(ADDRESS))[0])


def main():
    from collections import Counter
    from snesdis import profile
    d = load(profile.current().read_rom())
    print("%d maps, %d records, $%X-$%X, one behind the other except for:" % (MAPS, len(d.records()), d.base, max(e for _f, e in d.records().values())))
    for a, b in d.gaps():
        print("  $%X-$%X  %d bytes, values %s" % (a, b, b - a, " ".join("%02X" % v for v in sorted(set(d.data[a:b])))))
    for kind in dict.fromkeys(HEAD + ("MapMovingTiles", "MapThirdLayout", "MapThirdTiles", "MapThirdMetatiles")):
        lst = [t for _a, k, t in d.pointers() if k == kind]
        print("%5d pointers to %4d %s" % (len(lst), len(set(lst)), kind))
    print("bytes per map record: %s" % ", ".join("%d x%d" % n for n in Counter(e - s for s, (_f, e) in d.records().items()).most_common(6)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
