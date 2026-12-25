"""Extracts the figures, and puts the bytes of the ranges together again with the places of all addresses in them."""
import os

import figbase as B
import figrom
import figtext as T
from figbase import FigureError


def path_of(top, name):
    return os.path.join(top, *name.split("/")) + ".txt"


def by_file():
    out = {}
    for p in B.parts():
        out.setdefault(p.file, []).append(p)
    return out


def texts(rom):
    """{name of a file: text}"""
    r = figrom.Reader(rom)
    out = {name: T.write(name, parts, r.sheets) for name, parts in r.files().items()}
    out[B.BOXES] = T.write_boxes(r.box_list())
    return out


def extract(rom, top, only_missing=False):
    names = by_file()
    if only_missing and all(os.path.isfile(path_of(top, n)) for n in names):
        return
    for name, text in texts(rom).items():
        path = path_of(top, name)
        if only_missing and os.path.isfile(path):
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


class Tree:
    """The bytes and the addresses of all ranges: data {address of the range: bytes}, fields {address of the range: [(offset, target, form)]}."""

    def __init__(self, top):
        self.data, self.fields = {}, {}
        sheets = B.Sheets()
        files = by_file()
        box = files.pop(B.BOXES)[0]
        path = path_of(top, B.BOXES)
        boxes = T.read_boxes(self.shown(path), self.load(path))
        self.data[box.address], self.fields[box.address] = b"".join((v & 0xFFFF).to_bytes(2, "little") for _n, b in boxes for v in b), []
        self.boxes, self.box_part, at = {}, box, 0
        for n, b in boxes:
            self.boxes[n] = at
            at += 2 * len(b)
        model, self.place = {}, {}
        for name, parts in files.items():
            path = path_of(top, name)
            model[name] = self.shown(path), T.read(self.shown(path), self.load(path), parts, sheets)
            for part, items in model[name][1]:
                at = 0
                for i in items:
                    self.place[name, i.kind, i.name] = part, at
                    at += B.size_of(i)
        self.model = {name: parts for name, (_path, parts) in model.items()}
        self.box_words = dict(boxes)
        for name, (path, parts) in model.items():
            for part, items in parts:
                self.put(name, path, part, items)

    @staticmethod
    def shown(path):
        return os.path.relpath(path).replace("\\", "/") if os.path.splitdrive(path)[0] == os.path.splitdrive(os.getcwd())[0] else path

    def load(self, path):
        if not os.path.isfile(path):
            raise FigureError("%s: the file is missing" % self.shown(path))
        try:
            with open(path, encoding="utf-8-sig") as f:             # an editor may have put a mark in front
                return f.read()
        except UnicodeDecodeError as e:
            raise FigureError("%s: this is not text in UTF-8 (%s)" % (self.shown(path), e)) from None

    def put(self, name, path, part, items):
        data, fields = bytearray(), []

        def ref(v, kind, i):
            """The number for a name, and a note where it stands."""
            if isinstance(v, int):
                data.extend(v.to_bytes(2, "little"))
                return
            file, _, n = v.rpartition(":")
            found = self.place.get((file or name, kind, n)) or kind == "picture" and self.place.get((file or name, "bytes", n))
            if not found:
                raise FigureError("%s:%d: %s %s names the %s %s, and %s has none of that name" % (path, i.line, i.kind, i.name, kind, n, file or "this file"))
            target, offset = found
            if target.address >> 16 != part.address >> 16:
                raise FigureError("%s:%d: %s is in bank %02X, and %s can only name things in bank %02X" % (path, i.line, v, target.address >> 16, i.name, part.address >> 16))
            if (target.address & 0xFFFF) + offset > 0xFFFF:
                raise FigureError("%s:%d: %s lies behind the end of the bank: the files of this bank are too long" % (path, i.line, v))
            fields.append((len(data), (target.address, offset), "ptr16"))
            data.extend(((target.address + offset) & 0xFFFF).to_bytes(2, "little"))
        for i in items:
            if i.kind == "table":
                for f in i.films:
                    ref(f, "film", i)
            elif i.kind == "film":
                for n, p in i.steps:
                    data.append(n)
                    ref(p, "picture", i)
                data.extend({"again": b"\0", None: b""}.get(i.end) if not isinstance(i.end, tuple) else b"\xff" + i.end[1].to_bytes(2, "little"))
            elif i.kind == "picture":
                data.append(i.flip | i.palette | (B.NO_PLACE if i.place is None else 0))
                data.extend(v & 0xFF for v in i.place or ())
                ref(i.sprites, "sprites", i)
                for b in i.boxes:
                    if b is None:
                        data.extend(b"\0\0")
                        continue
                    if b not in self.boxes:
                        raise FigureError("%s:%d: picture %s names the box %s, and %s.txt has none of that name" % (path, i.line, i.name, b, B.BOXES))
                    fields.append((len(data), (self.box_part.address, self.boxes[b]), "ptr16"))
                    data.extend((self.box_part.address + self.boxes[b] & 0xFFFF).to_bytes(2, "little"))
            elif i.kind == "sprites":
                data.extend((len(i.sprites) | (0x80 if i.fixed else 0), *i.size))
                for big, flip, x, y, tile in i.sprites:
                    data.extend((big | flip, *(x & 0xFFFF).to_bytes(2, "little"), *(y & 0xFFFF).to_bytes(2, "little")))
                    if not i.fixed and tile >> 16:
                        fields.append((len(data), tile, "ptr24"))
                    data.extend(tile.to_bytes(2 if i.fixed else 3, "little"))
            else:
                data.extend(i.data)
        self.data[part.address], self.fields[part.address] = bytes(data), fields
