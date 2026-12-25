"""What all files of the codec of the maps need: errors, text files, and the names of the blocks that the maps use (docs/formats/maps.md).

A block has the name of its kind and a number, counted in the order of the ROM among the blocks of that kind: tiles_low_05, ground_12.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import map_directory            # noqa: E402
import packing                  # noqa: E402
import textfile                 # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import to_off     # noqa: E402

MAPS = map_directory.MAPS
SCRIPTS, GROUNDS, ENEMIES = 50, 45, 80      # scripts (E8:0000), backgrounds of fights (C3:B1E1), sets of groups of enemies (CB:16B5)
KEEP = 0xFFFFFF                 # in place of the pointer to tiles: what is in VRAM stays
# kind of a pointer in the directory: name of the block
NAMES = {"MapTiles": "low", "MapTilesUpper": "high", "MapThirdTiles": "third", "MapMovingTiles": "moving",
         "MapMetatiles": "front", "MapMetatilesUpper": "ground", "MapThirdMetatiles": "third", "MapAttributes": "kinds",
         "MapLayout": "layout", "MapThirdLayout": "third_layout", "colours": "map", "palette": "sprites"}
FOLDERS = {"MapTiles": "tiles", "MapTilesUpper": "tiles", "MapThirdTiles": "tiles", "MapMovingTiles": "tiles",
           "MapMetatiles": "metatiles", "MapMetatilesUpper": "metatiles", "MapThirdMetatiles": "metatiles"}


class MapError(Exception):
    pass


def word(b, i):
    return b[i] | b[i + 1] << 8


def number(text, top, what, low=0):
    """A decimal number or a hexadecimal one with $, from low to top."""
    if not re.fullmatch(r"\$[0-9A-Fa-f]+|-?\d+", text or ""):
        raise MapError("%s: %r is no number" % (what, text or ""))
    v = int(text[1:], 16) if text[0] == "$" else int(text)
    if not low <= v <= top:
        raise MapError("%s: %s is not in %d to %d" % (what, text, low, top))
    return v


def lines(path):
    """(number, text) of the lines that say something. A # with a space behind it, or alone, begins a comment (a colour is #RRGGBB)."""
    for n, line in enumerate(textfile.read(path, MapError).split("\n"), 1):
        line = re.sub(r"(^|\s)#(\s.*)?$", "", line).strip()
        if line:
            yield n, line


class At:
    """with At(path, line): an error inside gets the place in front."""

    def __init__(self, path, line=None):
        self.path, self.line = path, line

    def __enter__(self):
        return self

    def __exit__(self, kind, e, _tb):
        if kind and issubclass(kind, (MapError, ValueError)) and not getattr(e, "placed", False):
            new = MapError("%s%s: %s" % (self.path, "" if self.line is None else ", line %d" % self.line, e))
            new.placed = True
            raise new from None


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


class Names:
    """The blocks of the maps: name -> address and back, for each kind of pointer."""

    def __init__(self, rom):
        self.rom, self.directory = rom, map_directory.load(rom)
        found = {}
        for _at, kind, target in self.directory.pointers():
            found.setdefault(kind, set()).add(target)
        self.address, self.name = {}, {}
        for kind, targets in found.items():
            lst = sorted(targets, key=to_off)
            digits = max(2, len(str(len(lst))))
            for i, a in enumerate(lst):
                name = "%s_%0*d" % (NAMES[kind], digits, i + 1)
                self.address[kind, name], self.name[kind, a] = a, name
        self._data = {}

    def all(self, kind):
        """[(name, address)] in the order of the ROM."""
        return sorted(((n, a) for (k, n), a in self.address.items() if k == kind), key=lambda t: to_off(t[1]))

    def find(self, kind, name):
        try:
            return self.address[kind, name]
        except KeyError:
            last = self.all(kind)[-1][0]
            raise MapError("%r is none of %s to %s" % (name, self.all(kind)[0][0], last)) from None

    def data(self, address):
        if address not in self._data:
            self._data[address] = packing.unpack(self.rom, to_off(address))[0]
        return self._data[address]
