"""The figures from the ROM: follows the pointers from the tables to the films, pictures and sprites, and says what each byte of a range is."""
import figbase as B
from figbase import Data, Film, Picture, Sprites, Table
from snesdis.c816 import to_off

WEAPONS = ("swords", "axes", "halberds", "unarmed", "weapons", "broom", "parts")
UNFINISHED = {0xC32E14}         # a picture that ends behind its place: two films use it, and the program takes the picture behind it for the rest


class Reader:
    def __init__(self, rom):
        self.rom, self.parts = rom, [p for p in B.parts() if p.file != B.BOXES]
        self.parts.sort(key=lambda p: p.address)
        self.boxes = next(p for p in B.parts() if p.file == B.BOXES)
        self.sheets = B.Sheets()
        self.kind, self.size, self.steps, self.table, self.root, self.box_name = {}, {}, {}, {}, {}, {}       # by address
        self.follow()

    def byte(self, a):
        return self.rom[to_off(a)]

    def word(self, a):
        o = to_off(a)
        return self.rom[o] | self.rom[o + 1] << 8

    def follow(self):
        tables = {p.address: p for p in self.parts if p.first == "table"}
        roots = {p.address for p in self.parts if p.first == "film"}
        films, last = set(roots), None
        while films != last:                    # a table ends where the first film behind it begins
            last, found = films, set(roots)
            for t, p in tables.items():
                words, a = [], t
                behind = [f for f in last if t < f and f >> 16 == t >> 16]
                stop = min(behind + [p.address + p.length])
                while a < stop:
                    v = self.word(a)
                    if v > t & 0xFFFF:
                        stop = min(stop, t & 0xFF0000 | v)
                    words.append(v)
                    a += 2
                self.table[t] = words
                found |= {t & 0xFF0000 | v for v in words if v}
            films = found
        for p in self.parts:
            if p.first == "film":
                self.root[p.address] = p.name
        pictures, last = set(), None
        while pictures != last:                 # a film without an end stops where the next thing begins
            last, pictures = pictures, set()
            stops = sorted(films | last)
            for f in films:
                stop = next((s for s in stops if s > f), 1 << 24)
                self.steps[f] = steps, _end, _size = self.film(f, stop)
                pictures |= {f & 0xFF0000 | p for _n, p in steps if p > B.HIDE}
        for t, words in self.table.items():
            self.put(t, "table", 2 * len(words))
        for f in films:
            self.put(f, "film", self.steps[f][2])
        lists = set()
        for p in pictures:
            if p in UNFINISHED:
                self.put(p, "bytes", 3)
                continue
            n = 3 if self.byte(p) & B.NO_PLACE else 5
            self.put(p, "picture", n)
            s = p & 0xFF0000 | self.word(p + n - 2)
            if any(q.address <= s < q.address + q.length for q in self.parts):
                lists.add(s)
        for s in lists:
            self.put(s, "sprites", self.sprite_bytes(s))
        for again in (False, True):             # twice: a picture that nothing leads to is known by its sprites, which can lie behind it
            for a in [a for a in self.kind if again and self.kind[a] == "bytes" and a not in UNFINISHED]:
                del self.kind[a], self.size[a]
            for p in self.parts:
                self.gaps(p.address, p.address + p.length)
        self.cut_boxes()

    def put(self, a, kind, size):
        self.kind[a], self.size[a] = kind, size

    def film(self, a, stop):
        steps, begin = [], a
        while True:
            n = self.byte(a)
            if a + (3 if n else 1) > stop:
                return steps, None, a - begin
            if n in (0, 0xFF):
                return steps, "again" if n == 0 else ("at", self.word(a + 1)), a + (1 if n == 0 else 3) - begin
            steps.append((n, self.word(a + 1)))
            a += 3

    def sprite_bytes(self, a):
        n = self.byte(a)
        return 3 + (n & 0x7F) * (7 if n & 0x80 else 8)

    # what no film leads to ------------------------------------------------------------------
    def gaps(self, a, end):
        while a < end:
            if a in self.size:
                a += self.size[a]
                continue
            stop = self.next_start(a, end)
            self.gap(a, stop)
            a = stop

    def next_start(self, a, end):
        while a < end and a not in self.size:
            a += 1
        return a

    def before(self, a):
        """The picture that ends at this address, or None."""
        for n in (3, 5):
            if self.kind.get(a - n) == "picture" and self.size[a - n] == n:
                return a - n
        return None

    def box(self, v):
        return v == 0 or self.boxes.address & 0xFFFF <= v < (self.boxes.address & 0xFFFF) + self.boxes.length

    def cut_boxes(self):
        """{address: name of the box}. A figure has its body first (4 words) and then what it strikes with (5 words); a weapon and a shot have only the latter."""
        seen, arms, part = {}, set(), {p.address: p for p in self.parts}
        for t, words in self.table.items():
            if part[t].name in WEAPONS or part[t].file in ("missiles", "sparks"):
                arms.update(t & 0xFF0000 | v for f in words if f for _n, v in self.steps[t & 0xFF0000 | f][0])
        for p in self.parts:
            for a in self.inside(p):
                if self.kind[a] == "picture":
                    n = 3 if self.byte(a) & B.NO_PLACE else 5
                    for k, b in enumerate(range(a + n, a + self.size[a], 2)):
                        if self.word(b):
                            seen.setdefault(self.word(b), "strike" if k or a in arms else "body")
        a, end, count = self.boxes.address & 0xFFFF, (self.boxes.address & 0xFFFF) + self.boxes.length, {"body": 0, "strike": 0}
        while a < end:
            room = next((v - a for v in sorted(seen) if v > a), end - a)
            kind = seen.get(a) or ("body" if room % 10 else "strike")
            if room < (8 if kind == "body" else 10):
                raise B.FigureError("C0:%04X: a box of %d bytes" % (a, room))
            self.box_name[a] = "%s%d" % (kind, count[kind])
            count[kind] += 1
            a += 8 if kind == "body" else 10

    def gap(self, a, stop):
        """Boxes behind a picture, then things that nothing leads to: sprites, pictures, films, or bytes."""
        p = self.before(a)
        for n in (2, 1, 0) if p else (0,):
            if 2 * n <= stop - a and all(self.box(self.word(a + 2 * i)) for i in range(n)):
                found = self.things(a + 2 * n, stop)
                if found is not None:
                    if n:
                        self.size[p] += 2 * n
                    for b, kind, size in found:
                        self.put(b, kind, size)
                    return
        at = a
        while at < stop and self.things(at, stop) is None:
            at += 1
        self.put(a, "bytes", at - a)
        for b, kind, size in self.things(at, stop) or []:
            self.put(b, kind, size)

    def things(self, a, stop):
        """[(address, kind, size)] that fill the range exactly, or None."""
        if a == stop:
            return []
        if a > stop:
            return None
        n = self.byte(a)
        count, wide = n & 0x7F, 7 if n & 0x80 else 8
        if count and a + 3 + count * wide <= stop and all(self.sprite(a + 3 + i * wide, wide) for i in range(count)):
            rest = self.things(a + 3 + count * wide, stop)
            if rest is not None:
                return [(a, "sprites", 3 + count * wide)] + rest
        if not n & 0x18:
            size = 3 if n & B.NO_PLACE else 5
            if a + size <= stop and self.kind.get(a & 0xFF0000 | self.word(a + size - 2)) == "sprites":
                for boxes in (2, 1, 0):
                    if a + size + 2 * boxes <= stop and all(self.box(self.word(a + size + 2 * i)) for i in range(boxes)):
                        rest = self.things(a + size + 2 * boxes, stop)
                        if rest is not None:
                            return [(a, "picture", size + 2 * boxes)] + rest
        steps, end, size = self.film(a, stop)
        if steps and end and a + size <= stop and all(self.kind.get(a & 0xFF0000 | p) == "picture" for _n, p in steps):
            rest = self.things(a + size, stop)
            if rest is not None:
                return [(a, "film", size)] + rest
        return None

    def sprite(self, a, wide):
        if self.byte(a) & 0x3E:
            return False
        x, y = self.word(a + 1), self.word(a + 3)
        near = all(v < 0x100 or v >= 0xFF00 for v in (x, y))
        return near and (wide == 7 or self.byte(a + 7) in (0, 0x5F, 0xFF) or 0xCB <= self.byte(a + 7) <= 0xE0)

    # names ----------------------------------------------------------------------------------
    def names(self):
        """{address: name} and {address: file}; names are unique in a bank."""
        name, owner, used = {}, {}, {}
        for p in self.parts:
            for a in self.inside(p):
                owner[a] = p.file

        def give(a, want):
            if a in name or a not in self.kind:
                return
            taken, n, base = used.setdefault((owner.get(a), self.kind[a]), set()), 2, want
            while want in taken:
                want, n = "%s_%d" % (base, n), n + 1
            taken.add(want)
            name[a] = want
        stem = {"poses": "pose", "films": "film"}
        tables = sorted(self.table)
        part = {p.address: p for p in self.parts}
        for t in tables:
            name[t] = part[t].name
            base = stem.get(part[t].name, part[t].name.rstrip("s"))
            base += "_" if base[-1].isdigit() else ""
            for i, v in enumerate(self.table[t]):
                if v:
                    give(t & 0xFF0000 | v, "%s%d" % (base, i))
        for a, n in self.root.items():
            give(a, n)
        loose = [a for p in self.parts for a in self.inside(p)]
        for kind, stem_ in (("film", "unused_film"), ("picture", "unused_picture"), ("sprites", "unused_sprites"), ("bytes", "unused_bytes")):
            if kind != "film":
                for f in [a for a in loose if self.kind[a] == "film" and a in name]:
                    if kind in ("picture", "bytes"):
                        n = 0
                        for _frames, v in self.steps[f][0] if f in self.steps else self.film(f, 1 << 24)[0]:
                            a = f & 0xFF0000 | v
                            if v > B.HIDE and a not in name and self.kind.get(a) == kind:
                                n += 1
                                give(a, "%s_%d" % (name[f], n))
            if kind == "sprites":
                for a in [a for a in loose if self.kind[a] == "picture" and a in name]:
                    give(a & 0xFF0000 | self.word(a + (1 if self.byte(a) & B.NO_PLACE else 3)), name[a])
            n = 0
            for a in loose:
                if self.kind[a] == kind and a not in name:
                    n += 1
                    give(a, "%s%d" % (stem_, n))
        return name, owner

    def inside(self, p):
        a = p.address
        while a < p.address + p.length:
            yield a
            a += self.size[a]

    # the model ------------------------------------------------------------------------------
    def files(self):
        """{file: [(part, [items])]}"""
        name, owner = self.names()
        out = {}

        def ref(a, v, kind, file):
            t = a & 0xFF0000 | v
            if t not in name or self.kind[t] != kind and not (kind == "picture" and self.kind[t] == "bytes"):
                return v
            return name[t] if owner[t] == file else owner[t] + ":" + name[t]
        for p in self.parts:
            items = []
            for a in self.inside(p):
                kind, n = self.kind[a], name[a]
                if kind == "table":
                    items.append(Table(n, [ref(a, v, "film", p.file) if v else 0 for v in self.table[a]]))
                elif kind == "film":
                    steps, end, _size = self.film(a, a + self.size[a])
                    items.append(Film(n, [(c, ref(a, v, "picture", p.file) if v > B.HIDE else v) for c, v in steps], end))
                elif kind == "picture":
                    c = self.byte(a)
                    at = 1 if c & B.NO_PLACE else 3
                    place = None if c & B.NO_PLACE else tuple(v - 256 if v > 127 else v for v in (self.byte(a + 1), self.byte(a + 2)))
                    boxes = [self.word(b) for b in range(a + at + 2, a + self.size[a], 2)]
                    items.append(Picture(n, place, c & 0xC0, c & 7, ref(a, self.word(a + at), "sprites", p.file),
                                         [self.box_name[v] if v else None for v in boxes]))
                elif kind == "sprites":
                    c, lst = self.byte(a), []
                    wide = 7 if c & 0x80 else 8
                    for b in range(a + 3, a + self.size[a], wide):
                        f = self.byte(b)
                        x, y = (v - 65536 if v > 32767 else v for v in (self.word(b + 1), self.word(b + 3)))
                        lst.append((f & 1, f & 0xC0, x, y, self.word(b + 5) | (0 if wide == 7 else self.byte(b + 7) << 16)))
                    items.append(Sprites(n, (self.byte(a + 1), self.byte(a + 2)), bool(c & 0x80), lst))
                else:
                    o = to_off(a)
                    items.append(Data(n, bytes(self.rom[o:o + self.size[a]])))
            out.setdefault(p.file, []).append((p, items))
        return out

    def box_list(self):
        """[(name, words)]"""
        bank = self.boxes.address & 0xFF0000
        return [(n, tuple(v - 65536 if v > 32767 else v for v in (self.word(bank | a + 2 * k) for k in range(4 if n.startswith("body") else 5)))) for a, n in self.box_name.items()]
