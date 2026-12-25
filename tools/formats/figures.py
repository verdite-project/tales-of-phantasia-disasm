"""The figures of the battles: where their lists, pictures and groups of sprites are, and which addresses they hold.

    table       for each state of a figure the address of a list, 0: none; same bank as everything up to the group
    list        steps of three bytes: how many frames, address of a picture (0: none). Then 0 (from the start again) or $FF and the time to
                go on from. C3:0000 finds the step for a time ($20)
    picture     a byte: bits 7, 6 upside down, turned round; bit 5: no place follows; bits 0-2 the palette of a figure that has none of its own.
                x and y (a byte each, only with bit 5 clear), the address of a group. Then, for figures that can hit or be hit, one or two addresses of
                rectangles in bank C0 (0: none), read by C1:B556 and C1:B791
    group       a byte: number of sprites, bit 7: numbers of tiles instead of addresses; width and height in tiles; the sprites:
                a byte (bits 7, 6 upside down, turned round, bit 0 large), x, y (words), the far address of the pixels, or a word. Drawn by C1:F55B
    rectangle   left, top, right, bottom: words

    python tools/formats/figures.py            how many there are, and what lies between them
"""
import bisect
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

LIST_AT_ONCE = 0xC308FF         # a list that the code names itself (C3:0115)
# the tables, each named by a `lda table,x` in front of a `jsl C3:0000`
TABLES = (
    0xC30400, 0xC30460, 0xC304C0, 0xC30512, 0xC30572, 0xC305D2,                                 # the hero: body, weapon (3), what is held, the rest
    0xC3213B, 0xC32366, 0xC32380, 0xC3239A, 0xC326F8, 0xC32712, 0xC3272C, 0xC329CF, 0xC329E9, 0xC32BEA, 0xC32D9F, 0xC32F25, 0xC32F3D, 0xC33077, 0xC330FF,
    0xC8068E, 0xC80E60,                                                                         # effects
    0xC9010D, 0xC901CC, 0xC901E0, 0xC902BD, 0xC902CF, 0xC90355, 0xC90401, 0xC904A6, 0xC904B4, 0xC90547, 0xC905DB, 0xC90677, 0xC90685, 0xC90742, 0xC90752,
    0xC90815, 0xC90823, 0xC908DF, 0xC908ED, 0xC909B4, 0xC909C2, 0xC90A72, 0xC90AFE, 0xC90B93, 0xC90C72, 0xC90C80, 0xC90D4F, 0xC90DD3, 0xC90E9E, 0xC90F30,
    0xC90FE5, 0xC90FF5, 0xC9112A, 0xC9120F, 0xC9135C, 0xC91433, 0xC9154E, 0xC91562, 0xC9162B, 0xC91706, 0xC9181E, 0xC91960, 0xC91A69, 0xC91B09, 0xC91BD6,
    0xC91CAD, 0xC91D7D, 0xC91E7F, 0xC91E91, 0xC91F50, 0xC92059, 0xC92071, 0xC92189, 0xC92197, 0xC92261, 0xC92277, 0xC923B3, 0xC924C4, 0xC924D8, 0xC925C5,
    0xC925D9, 0xC926D6, 0xC926E8, 0xC92767, 0xC92779, 0xC9281E, 0xC92895, 0xC9290D, 0xC92925, 0xC92A53, 0xC92B7C, 0xC9BFD9, 0xC9BFEF, 0xC9C0AC)
# cursors and marks: tables of pictures without a list (C1:5A7D, C1:67A1), and pictures that the code names itself (`lda #address : sta $0C,x`)
PICTURES = ((0xC16A0C, 6), (0xC16A36, 7))
NAMED = (0xC168F4, 0xC16903, 0xC16912, 0xC16921, 0xC16930, 0xC16935, *range(0xC1694E, 0xC16980, 5), 0xC169E9, 0xC169EE, 0xC16A07, 0xC16A67)
# where nothing but these things lies: the walk may go on from one thing to the next
AREAS = ((0xC16824, 0xC16CA1), (0xC30400, 0xC3206E), (0xC3213B, 0xC321A3), (0xC32366, 0xC32532), (0xC326F8, 0xC32885), (0xC329CF, 0xC32B39), (0xC32BEA, 0xC32CEE), (0xC32D9F, 0xC32E2D),
         (0xC32F25, 0xC32FFA), (0xC33077, 0xC33082), (0xC330FF, 0xC3ABE2), (0xC8068E, 0xC80CFA), (0xC80E60, 0xC88094), (0xC9010D, 0xC9CEF2))
RECTANGLES = (0xC0B0FA, 0xC0BF73)


class Figures:
    def __init__(self, rom):
        from snesdis.c816 import to_off
        self.rom, self.off = rom, to_off
        self.fields = {}                    # address: (target, what it is, bytes)
        self.lists, self.pictures, self.groups = {}, {}, {}         # address: end
        self.junk = []                      # words in the place of an address that lead to no such thing
        self.read_tables()
        self.read_lists()
        self.read_pictures()
        self.read_groups()

    def byte(self, a):
        return self.rom[self.off(a)]

    def word(self, a):
        o = self.off(a)
        return self.rom[o] | self.rom[o + 1] << 8

    def read_tables(self):
        """A table ends where the next one or the first of the lists begins."""
        known, self.tables = {LIST_AT_ONCE}, {}
        while True:
            fields, self.tables = {}, {}
            for t in TABLES:
                limit = min([s for s in known.union(TABLES) if s > t] + [t | 0xFFFF])
                a = t
                while a + 2 <= limit:
                    v = self.word(a)
                    if v:
                        to = t & 0xFF0000 | v
                        if to < t and to not in known or not any(s <= to < e for s, e in AREAS):
                            break
                        fields[a] = (to, "list", 2)
                        if to > t:
                            limit = min(limit, to)
                    a += 2
                self.tables[t] = a
            found = {LIST_AT_ONCE} | {to for to, _k, _n in fields.values()}
            if found == known:
                break
            known = found
        self.fields.update(fields)
        self.starts = known
        self.pictures.update((a, None) for a in NAMED)
        for t, n in PICTURES:
            self.tables[t] = t + 2 * n
            for a in range(t, t + 2 * n, 2):
                self.fields[a] = (t & 0xFF0000 | self.word(a), "picture", 2)
                self.pictures[self.fields[a][0]] = None

    def read_lists(self):
        """A few lists have no end: they run on into the first of their pictures, which nothing waits for."""
        for start in sorted(self.starts):
            a, first = start, 1 << 24
            while a < first and self.byte(a) not in (0, 0xFF):
                v = self.word(a + 1)
                if v >= 0x100:              # 1: a figure without this part, in words that are only compared with 0
                    to = start & 0xFF0000 | v
                    self.fields[a + 1] = (to, "picture", 2)
                    self.pictures.setdefault(to, None)
                    if to > start:
                        first = min(first, to)
                a += 3
            self.lists[start] = a if a >= first else a + (1 if self.byte(a) == 0 else 3)

    def picture_head(self, a):
        return a + (1 if self.byte(a) & 0x20 else 3)

    def read_pictures(self):
        for p in sorted(self.pictures):
            a = self.picture_head(p)
            to = p & 0xFF0000 | self.word(a)
            if not any(s <= to < e for s, e in AREAS):
                self.junk.append((a, to))
            else:
                self.fields[a] = (to, "group", 2)
                self.groups.setdefault(to, None)
            self.pictures[p] = a + 2
        starts = sorted(set(self.pictures) | set(self.lists) | set(self.groups) | set(self.tables))
        for p, a in self.pictures.items():
            i = bisect.bisect_right(starts, p)
            limit = min([e for s, e in AREAS if s <= p < e] + starts[i:i + 1])
            while p >> 16 != 0xC1 and a + 2 <= limit and a < self.picture_head(p) + 6 and (self.word(a) == 0 or RECTANGLES[0] <= 0xC00000 | self.word(a) < RECTANGLES[1]):
                if self.word(a):
                    self.fields[a] = (0xC00000 | self.word(a), "rectangle", 2)
                a += 2
            self.pictures[p] = a

    def group(self, g):
        """-> (end, {address: field}), or None if there is no group."""
        n, small, fields = self.byte(g) & 0x7F, self.byte(g) & 0x80, {}
        a = g + 3
        for _i in range(n):
            if self.byte(a) & 0x3E:
                return None
            a += 5
            if not small:
                to = self.word(a) | self.byte(a + 2) << 16
                if self.off(to) is None:
                    return None
                fields[a] = (to, "pixels", 3)
            a += 2 if small else 3
        return a, fields

    def read_groups(self):
        for g in sorted(self.groups):
            found = self.group(g)
            if found is None:
                self.junk.append((g, None))
            else:
                self.groups[g] = found[0]
                self.fields.update(found[1])
        # what lies between them and is of the same kind: groups that no picture names, and pictures that no list names
        self.unnamed = {}
        for start, limit in self.gaps():
            self.free = range(start, limit)
            for read in (self.group, self.picture):
                a, more, fields = start, [], {}
                while a < limit:
                    found = read(a)
                    if found is None or found[0] > limit or read == self.group and not self.byte(a) & 0x7F:
                        break
                    more.append((a, found[0]))
                    fields.update(found[1])
                    a = found[0]
                if a == limit:
                    self.unnamed.update(more)
                    self.fields.update(fields)
                    break

    def picture(self, p):
        """A picture that no list names, or None: it must name a group that others name, too, or a whole one."""
        a = self.picture_head(p)
        to = p & 0xFF0000 | self.word(a)
        if self.byte(p) & 0x18 or not any(s <= to < e for s, e in AREAS) or self.group(to) is None:
            return None
        fields = {a: (to, "group", 2)}
        a += 2
        while a in self.free and a + 1 in self.free and (self.word(a) == 0 or RECTANGLES[0] <= 0xC00000 | self.word(a) < RECTANGLES[1]):
            if self.word(a):
                fields[a] = (0xC00000 | self.word(a), "rectangle", 2)
            a += 2
        return a, fields

    def gaps(self):
        """What is left of the areas: [(start, end)]"""
        spans = sorted([(s, e) for d in (self.tables, self.lists, self.pictures, self.groups, self.unnamed) for s, e in d.items() if e])
        out = []
        for lo, hi in AREAS:
            at = lo
            for s, e in spans:
                if s >= hi or e <= at:
                    continue
                if s > at:
                    out.append((at, s))
                at = max(at, e)
            if at < hi:
                out.append((at, hi))
        return out


def pointer_fields(rom):
    return [(a, to, "figures: " + kind, "ptr24" if size == 3 else "ptr16") for a, (to, kind, size) in Figures(rom).fields.items()]


def main():
    from collections import Counter
    from snesdis import profile
    from snesdis.c816 import fa
    f = Figures(profile.current().read_rom())
    print("%d tables, %d lists, %d pictures, %d groups of sprites; %d more that nothing names" % (len(f.tables), len(f.lists), len(f.pictures), len(f.groups), len(f.unnamed)))
    for kind, n in Counter(kind for _t, kind, _n in f.fields.values()).most_common():
        print("%6d addresses: %s, %d different ones" % (n, kind, len({t for t, k, _n in f.fields.values() if k == kind})))
    for a, to in f.junk:
        print("no address of a group at %s%s" % (fa(a), "" if to is None else ": " + fa(to)))
    code = []
    for path in glob.glob(os.path.join(HERE, "..", "..", "db", "modules", "*", "code.txt")):
        with open(path, encoding="utf-8") as fh:
            code += [[int(a.replace(":", ""), 16) for a in line.split()[1].split("-")] for line in fh if line.startswith("code ")]
    for s, e in f.gaps():
        n = e - s - sum(max(0, min(e, b) - max(s, a)) for a, b in code)
        if n:
            print("between them: %s-%s, %d bytes%s" % (fa(s), fa(e), n, " beside the code" if n < e - s else ""))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(HERE))
    sys.exit(main())
