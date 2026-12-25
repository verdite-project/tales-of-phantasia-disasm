"""The figures of the battles: what a file of assets/figure/ holds, and which places of the ROM it covers (docs/formats/figure.md).

A figure is made of four kinds of things, each with a name in its file:

  table     films, a word each, by the number of the pose
  film      steps: for how many frames which picture
  picture   where, turned or not, which palette, which sprites, and up to two boxes for hits
  sprites   the sprites of a picture: size, place, tile

list.txt has a line for each range: file, part of it, address, length, what it begins with, label. The program names only the start of a range; everything else is found through
the pointers inside, 16 bits in the same bank."""
import bisect
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "gfx"), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import gfxsheets                    # noqa: E402
from snesdis import profile         # noqa: E402
from snesdis.c816 import to_off     # noqa: E402

LIST = os.path.join(HERE, "list.txt")
BOXES = "boxes"
NONE, HIDE = 0, 1                   # numbers in the place of a picture
NO_PLACE, FLIP_H, FLIP_V = 0x20, 0x40, 0x80


class FigureError(Exception):
    pass


class Part:
    """A range of the ROM: the file it is in, its name there, address, length, the kind of its first thing, label."""

    def __init__(self, line):
        self.file, self.name, place, self.first, self.label = line.split()
        m = re.fullmatch(r"(\w\w):(\w{4})\+(\w+)", place)
        self.address, self.length = int(m[1] + m[2], 16), int(m[3], 16)

    @property
    def key(self):
        return self.file.replace("/", "_") + "_" + self.name


def parts():
    with open(LIST, encoding="utf-8") as f:
        return [Part(line) for line in f if line.strip() and not line.startswith("#")]


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "figure")


class Sheets:
    """Tiles by the sheet of the codec gfx they are in, and back."""

    def __init__(self):
        self.list = sorted((to_off(s.address), s.length, short(s.name), s.address) for s in gfxsheets.sheets() if s.block is None)
        self.starts = [s[0] for s in self.list]
        self.by_name = {name: (address, length) for _off, length, name, address in self.list}

    def name(self, address):
        """'sheet/tile', or 'BB:AAAA' for tiles that no sheet has."""
        off = to_off(address)
        if off is not None:
            k = bisect.bisect_right(self.starts, off) - 1
            if k >= 0:
                start, length, name, _address = self.list[k]
                if off - start < length and (off - start) % 32 == 0 and address >> 16 == _address >> 16:
                    return "%s/%d" % (name, (off - start) // 32)
        return "%02X:%04X" % (address >> 16, address & 0xFFFF)

    def address(self, text, tiles):
        """The address of the tile, or an error. tiles: how many are taken from there."""
        m = re.fullmatch(r"(\w\w):(\w{4})", text)
        if m:
            return int(m[1] + m[2], 16)
        name, _, number = text.rpartition("/")
        if name not in self.by_name:
            raise FigureError("there is no picture %s with tiles that lie in the ROM as they are" % (name or text))
        start, length = self.by_name[name]
        if not number.isdigit() or int(number) + tiles > length // 32:
            raise FigureError("%s has the tiles 0 to %d; %s needs %d from %s on" % (name, length // 32 - 1, "a sprite of 16 pixels" if tiles == 4 else "a sprite", tiles, number or "?"))
        return start + 32 * int(number)


def short(name):
    return name[len("fighters/"):] if name.startswith("fighters/") else name


class Table:
    def __init__(self, name, films):
        self.name, self.films = name, films             # names of films, or a number for a value that is none

    kind = "table"


class Film:
    def __init__(self, name, steps, end):
        self.name, self.steps, self.end = name, steps, end      # steps: (frames, name of a picture or number); end: "again", ("at", frame) or None

    kind = "film"


class Picture:
    def __init__(self, name, place, flip, palette, sprites, boxes):
        self.name, self.place, self.flip, self.palette, self.sprites, self.boxes = name, place, flip, palette, sprites, boxes

    kind = "picture"


class Sprites:
    def __init__(self, name, size, fixed, sprites):
        self.name, self.size, self.fixed, self.sprites = name, size, fixed, sprites     # (big, flip, x, y, address or word)

    kind = "sprites"


class Data:
    """Bytes that nothing reads as one of the others."""

    def __init__(self, name, data):
        self.name, self.data = name, data

    kind = "bytes"


def size_of(item):
    if item.kind == "table":
        return 2 * len(item.films)
    if item.kind == "film":
        return 3 * len(item.steps) + {"again": 1, None: 0}.get(item.end, 3)
    if item.kind == "picture":
        return (3 if item.place is None else 5) + 2 * len(item.boxes)
    if item.kind == "sprites":
        return 3 + (7 if item.fixed else 8) * len(item.sprites)
    return len(item.data)
