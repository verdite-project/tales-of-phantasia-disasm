"""The two areas of colours that the maps use, 42:0000 and DA:4920, as text files: palettes/colours_42.txt and colours_da.txt.

The palettes of the maps overlap: one takes seven rows of 16 colours from some place, another begins two rows farther. So an area is one list of colours, eight in a line,
and a line `[map_07]` or `[sprites_012]` stands where a palette begins. A palette of a map has 112 colours, one of persons 16. The marks cannot be moved.
Fights, title and scenes take their colours from the same areas, by addresses in the code."""
import re

import mapbase as B
from mapbase import At, MapError
from snesdis.c816 import to_off

AREAS = (("colours_42", 0x420000, 0x70F0), ("colours_da", 0xDA4920, 0x17E8))
LENGTH = {"colours": 112, "palette": 16}


def show_colour(w):
    return "#%02X%02X%02X%s" % ((w & 31) << 3, (w >> 5 & 31) << 3, (w >> 10 & 31) << 3, "!" if w & 0x8000 else "")


def colour(text):
    """The word of a colour #RRGGBB, with a ! behind it for bit 15."""
    m = re.fullmatch(r"#([0-9A-Fa-f]{6})(!?)", text)
    if not m:
        raise MapError("%r is no colour like #F8F8F8" % text)
    r, g, b = (int(m[1][i:i + 2], 16) >> 3 for i in (0, 2, 4))
    return r | g << 5 | b << 10 | (0x8000 if m[2] else 0)


def rgb(w):
    return tuple((v << 3 | v >> 2) for v in (w & 31, w >> 5 & 31, w >> 10 & 31))


def marks(names, start, size):
    """{address: [names of the palettes that begin there]}"""
    out = {}
    for kind in ("colours", "palette"):
        for name, a in names.all(kind):
            if start <= a < start + size:
                if (a - start) % 2 or a + 2 * LENGTH[kind] > start + size:
                    raise MapError("the palette %s goes over the end of the colours" % name)
                out.setdefault(a, []).append(name)
    return out


def show(names, data, start):
    out = ["# Colours from %02X:%04X on, eight in a line (docs/formats/maps.md). [name]: here a palette of the maps begins; palettes overlap." % (start >> 16, start & 0xFFFF)]
    at, place = marks(names, start, len(data)), 0
    while place < len(data):
        for name in at.get(start + place, ()):
            out.append("[%s]" % name)
        end = min([place + 16, len(data)] + [a - start for a in at if place < a - start < place + 16])
        out.append(" ".join(show_colour(B.word(data, i)) for i in range(place, end, 2)))
        place = end
    return "\n".join(out) + "\n"


def parse(names, path, start, size):
    want, found, data = marks(names, start, size), {}, bytearray()
    for n, line in B.lines(path):
        with At(path, n):
            m = re.fullmatch(r"\[(\w+)\]", line)
            if m:
                found.setdefault(start + len(data), []).append(m[1])
                continue
            for c in line.split():
                data += colour(c).to_bytes(2, "little")
    with At(path):
        if len(data) != size:
            raise MapError("%d colours; there must be %d" % (len(data) // 2, size // 2))
        if {a: sorted(n) for a, n in found.items()} != {a: sorted(n) for a, n in want.items()}:
            wrong = next(a for a in sorted(set(found) | set(want)) if sorted(found.get(a, [])) != sorted(want.get(a, [])))
            raise MapError("the marks of the palettes were moved: in front of colour %d there are %s, not %s" % (
                (wrong - start) // 2, found.get(wrong, []), want.get(wrong, [])))
    return bytes(data)


def from_rom(rom):
    return {name: bytes(rom[to_off(a):to_off(a) + n]) for name, a, n in AREAS}


def at(areas, address, count):
    """The words of `count` colours from an address on."""
    for name, start, size in AREAS:
        if start <= address < start + size:
            d = areas[name]
            return [B.word(d, address - start + 2 * i) for i in range(count)]
    raise MapError("no colours at $%06X" % address)
