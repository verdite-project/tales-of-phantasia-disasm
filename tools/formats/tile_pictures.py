"""Pictures out of tiles for the effects of the battles, in bank C5: where they are, and which addresses they and their tables hold.

    words       width, height (a byte each), then the words of the tiles, line by line. Drawn by C5:13F2
    lines       width, height, a word that is added, the address of the lines in bank C5. A line: a byte, then a byte for each tile, or, with the first byte
                not 0, one byte for the first tile, the others count on. Drawn by C5:146F
    bytes       the same head; each line is a byte (its bits go into the upper byte of the words) and a byte for each tile. C5:1552, and turned round C5:15E9

    python tools/formats/tile_pictures.py      how many there are, and what lies between them
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

WORDS, LINES, BYTES = "words", "lines", "bytes"
# address, distance and number of the entries, kind of the pictures. An entry 0 is none.
TABLES = (
    (0xC51B0E, 8, 29, WORDS),       # C5:1973: frames, two places, the picture; frames $FFFF and $FFFE without one are commands
    (0xC525D0, 2, 3, LINES), (0xC525D6, 2, 5, LINES),       # C5:22A2, C5:23BE
    (0xC52CCE, 2, 10, LINES),       # C5:279C
    (0xC536E8, 4, 9, WORDS),        # C5:3337: behind a place
    (0xC54CD4, 2, 6, LINES),        # C5:4BE4, C5:4BEB: three for each side
    (0xC551B3, 34, 4, LINES), (0xC551B9, 34, 4, LINES), (0xC551BF, 34, 4, LINES), (0xC551C5, 34, 4, LINES), (0xC551CB, 34, 4, LINES),      # C5:4FE0, 5017, 502F
    (0xC5523B, 10, 4, LINES), (0xC55263, 6, 2, LINES), (0xC5526B, 2, 4, LINES),     # C5:4FE0, 5083, 5110, 50AF
    (0xC5591E, 6, 12, WORDS),       # C5:5816
    (0xC5641E, 2, 20, WORDS),       # C5:6300, 62EB: a start and a piece that is repeated, five for each side
    (0xC58AE2, 7, 4, WORDS), (0xC58AFE, 7, 1, LINES),       # C5:89EF: the byte in front of the places says which kind
    (0xC5A890, 2, 4, WORDS), (0xC5A898, 2, 4, LINES),       # C5:A81B, A863
    (0xC5AAF2, 2, 4, WORDS), (0xC5AD2A, 2, 4, WORDS),       # C5:AAB0, ACE8
    (0xC5B452, 8, 7, BYTES), (0xC5B456, 8, 7, BYTES),       # C5:B3CA, B3F1
    (0xC5B715, 4, 3, BYTES), (0xC5B717, 4, 3, WORDS))       # C5:B618, B63A
# pictures that the code names itself (`ldy #address` in front of the call)
NAMED = {WORDS: (0x724C, 0x72CE, 0x72F0, 0x7352, 0x7654, 0xF4E8, 0xF50E, 0xF534, 0xF5AE, 0xF71C, 0xF7CE, 0xFCD6, 0xFCE0, 0xFD3D, 0xFDAB, 0xFE18, 0xFE71),
         LINES: (0x82F6, 0xF710, 0xF716, 0xF73A),
         BYTES: (0xFA50, 0xFC62, 0xFC9E, 0xFCB8, 0xFCEA, 0xFD55, 0xFDC1, 0xFE2C, 0xFE81, 0xFEC6, 0xFF1C, 0xFFEE)}
BANK = 0xC50000


class Pictures:
    def __init__(self, rom):
        from snesdis.c816 import to_off
        self.byte = lambda a: rom[to_off(a)]
        self.word = lambda a: rom[to_off(a)] | rom[to_off(a) + 1] << 8
        self.fields, self.spans, kinds = {}, set(), {BANK | a: kind for kind, lst in NAMED.items() for a in lst}
        for start, step, count, kind in TABLES:
            for a in range(start, start + step * count, step):
                if self.word(a):
                    to = BANK | self.word(a)
                    if kinds.setdefault(to, kind) != kind:
                        raise ValueError("%06X: two kinds of pictures at %06X" % (a, to))
                    self.fields[a] = (to, "a picture")
        self.kinds = kinds
        for a, kind in kinds.items():
            width, height = self.byte(a), self.byte(a + 1)
            if kind == WORDS:
                self.spans.add((a, a + 2 + 2 * width * height))
                continue
            at = start = BANK | self.word(a + 4)
            self.fields[a + 4] = (start, "its lines")
            self.spans.add((a, a + 6))
            for _line in range(height):
                at += 2 if kind == LINES and self.byte(at) else width + 1
            self.spans.add((start, at))

    def gaps(self, lo, hi):
        at, out = lo, []
        for s, e in sorted(self.spans):
            if s >= at and s < hi:
                if s > at:
                    out.append((at, s))
            at = max(at, e) if s < hi else at
        return out + ([(at, hi)] if at < hi else [])


def pointer_fields(rom):
    return [(a, to, "tile_pictures: " + what) for a, (to, what) in Pictures(rom).fields.items()]


def main():
    from snesdis import profile
    from snesdis.c816 import fa
    p = Pictures(profile.current().read_rom())
    print("%s; %d addresses" % (", ".join("%d of %s" % (sum(k == kind for k in p.kinds.values()), kind) for kind in (WORDS, LINES, BYTES)), len(p.fields)))
    for lo, hi in ((0xC56A00, 0xC586CE), (0xC5F118, 0xC5FFFF)):
        for s, e in p.gaps(lo, hi):
            print("not of a picture: %s-%s, %d bytes" % (fa(s), fa(e), e - s))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(HERE))
    sys.exit(main())
