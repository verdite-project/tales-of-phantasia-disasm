"""The changes of the maps, CB:0068 to CB:16B4, as text (docs/formats/maps.md): lists of cells that get another metatile, and which list a number stands for.

310 words lead to the lists. Numbers 0 to 127 are kept in the saved game and made each time the map is loaded; 128 to 255 undo them; from 256 on a change holds until the party leaves the
map. A list has the number of its map, a byte of flags, and for each of the three layers its entries, with $FFFF behind the last:

    cell, metatile                          one cell
    $FFFE count step cell metatile          a row to the right, each metatile `step` more than the one before
    $FFFD rows columns (cell metatile)...   a row of cells, and the same again further down
A cell is counted from the start of the layer. With bit 0 of the flags a list is only a distance in cells and the place of another list."""
import re

import mapbase as B
from mapbase import At, MapError, number
from snesdis.c816 import to_off

ADDRESS, SIZE, SLOTS = 0xCB0068, 0x164D, 310
NONE, SHIFTED, ONCE = 0xFFFF, 1, 2
KEPT, UNDO = 128, 256
LAYERS = ("front", "ground", "third")
HEAD = """# The changes of the maps (docs/formats/maps.md). First the number of each change and its list; 128 more than another number undoes it.
# Numbers 0 to 127 are kept in the saved game; from 256 on a change holds until the party leaves the map.
"""
LISTS_HEAD = """
# The lists. x,y=metatile: one cell; x,y=a+s*n: n cells to the right, a, a+s, a+2s ...; x,y=a:b:c/n: these cells side by side (_: this one stays), the same in n rows.
# `like N by x,y`: the cells of list N, so many columns and rows farther. once: the change is not remembered when the map is drawn again after a fight.
"""


class List:
    """map: its number; flags; layers: [[entry]] or, with a base, (list, distance in cells). An entry: ("cell", c, m), ("run", c, m, step, n), ("block", rows, [(c, m)])."""

    def __init__(self, number_, flags, layers=None, base=None):
        self.map, self.flags, self.layers, self.base = number_, flags, layers, base


def decode(data):
    """-> ([list number or None], [List]). List 0 is no list."""
    words = [B.word(data, 2 * i) for i in range(SLOTS)]
    body = data[2 * SLOTS:]
    places = sorted(set(words) - {NONE})
    if places[0] or B.word(body, 0) != NONE:
        raise MapError("the lists do not begin with an empty one")
    number_of, out, at = {p: i for i, p in enumerate(places)}, [None], 2
    for p in places[1:]:
        if at != p:
            raise MapError("something lies between the lists")
        flags = body[at + 2]
        x = List(B.word(body, at), flags)
        at += 3
        if flags & SHIFTED:
            x.base = (number_of[B.word(body, at + 2)], B.word(body, at))
            at += 4
        else:
            x.layers = []
            for _ in LAYERS:
                entries = []
                while B.word(body, at) != NONE:
                    c = B.word(body, at)
                    if c == 0xFFFE:
                        entries.append(("run", B.word(body, at + 4), body[at + 6], body[at + 3], body[at + 2]))
                        at += 7
                    elif c == 0xFFFD:
                        n = body[at + 3]
                        entries.append(("block", body[at + 2], [(B.word(body, at + 4 + 3 * i), body[at + 6 + 3 * i]) for i in range(n)]))
                        at += 4 + 3 * n
                    elif c & 0x8000:
                        raise MapError("an entry $%04X" % c)
                    else:
                        entries.append(("cell", c, body[at + 2]))
                        at += 3
                x.layers.append(entries)
                at += 2
        out.append(x)
    if at != len(body):
        raise MapError("%d bytes behind the lists" % (len(body) - at))
    return [None if w == NONE else number_of[w] for w in words], out


def encode(slots, lists):
    parts, places, at = [NONE.to_bytes(2, "little")], [0], 2
    for x in lists[1:]:
        places.append(at)
        b = bytearray(x.map.to_bytes(2, "little") + bytes([x.flags]))
        if x.base:
            b += x.base[1].to_bytes(2, "little") + b"\0\0"
        else:
            for entries in x.layers:
                for e in entries:
                    if e[0] == "cell":
                        b += e[1].to_bytes(2, "little") + bytes([e[2]])
                    elif e[0] == "run":
                        b += b"\xFE\xFF" + bytes([e[4], e[3]]) + e[1].to_bytes(2, "little") + bytes([e[2]])
                    else:
                        b += b"\xFD\xFF" + bytes([e[1], len(e[2])]) + b"".join(c.to_bytes(2, "little") + bytes([m]) for c, m in e[2])
                b += b"\xFF\xFF"
        parts.append(b)
        at += len(b)
    if at > 0xFFFF:
        raise MapError("the lists are too long")
    for x, b in zip(lists[1:], parts[1:]):
        if x.base:
            b[5:7] = places[x.base[0]].to_bytes(2, "little")
    return b"".join((NONE if s is None else places[s]).to_bytes(2, "little") for s in slots) + b"".join(parts)


def from_rom(rom):
    return bytes(rom[to_off(ADDRESS):to_off(ADDRESS) + SIZE])


def show(slots, lists, widths):
    """widths(map) -> widths of its layers front, ground, third."""
    out = [HEAD]
    for i, s in enumerate(slots):
        out.append("change %d: %s\n" % (i, "-" if s is None else s))
    out.append(LISTS_HEAD)
    for i, x in enumerate(lists[1:], 1):
        out.append("\nlist %d map=%03d%s" % (i, x.map, " once" if x.flags & ONCE else ""))
        w = widths(x.map)

        def cell(c, k):
            return "%d,%d" % (c % w[k], c // w[k])
        if x.base:
            away = x.base[1] - (x.base[1] >> 15 << 16)
            down = (2 * away + w[1]) // (2 * w[1])
            out.append(" like %d by %d,%d\n" % (x.base[0], away - down * w[1], down))
            continue
        out.append("\n")
        for k, entries in enumerate(x.layers):
            if not entries:
                continue
            out.append(" %s" % LAYERS[k])
            for e in entries:
                if e[0] == "cell":
                    out.append(" %s=%d" % (cell(e[1], k), e[2]))
                elif e[0] == "run":
                    out.append(" %s=%d+%d*%d" % (cell(e[1], k), e[2], e[3], e[4]))
                else:
                    first, new = e[2][0][0], dict(e[2])
                    if list(new) != sorted(new) or len(new) != len(e[2]) or max(new) - first > 255:
                        raise MapError("a block of cells that are not in order")
                    out.append(" %s=%s/%d" % (cell(first, k), ":".join(str(new.get(c, "_")) for c in range(first, max(new) + 1)), e[1]))
            out.append("\n")
    return "".join(out)


def load(path, widths):
    slots, lists, layers = [], [None], None

    def cell(text, k, w):
        m = re.fullmatch(r"(\d+),(\d+)", text)
        if not m or not w[k]:
            raise MapError("%r is no cell x,y of layer %s" % (text, LAYERS[k]))
        if int(m[1]) >= w[k]:
            raise MapError("column %s; layer %s of this map has %d" % (m[1], LAYERS[k], w[k]))
        c = int(m[2]) * w[k] + int(m[1])
        if c > 0x7FFF:
            raise MapError("cell %s is too far down" % text)
        return c
    for n, line in B.lines(path):
        with At(path, n):
            m = re.fullmatch(r"change (\d+): (-|\d+)", line)
            if m:
                if int(m[1]) != len(slots) or len(lists) > 1:
                    raise MapError("here must stand change %d" % len(slots))
                slots.append(None if m[2] == "-" else int(m[2]))
                continue
            m = re.fullmatch(r"list (\d+) map=(\d+)( once)?(?: like (\d+) by (-?\d+),(-?\d+))?", line)
            if m:
                if int(m[1]) != len(lists):
                    raise MapError("here must stand list %d" % len(lists))
                x = List(number(m[2], 0xFFFE, "map"), (ONCE if m[3] else 0) | (SHIFTED if m[4] else 0))
                w = widths(x.map)
                if m[4]:
                    away, layers = int(m[5]) + int(m[6]) * w[1], None
                    if abs(away) > 0x7FFF:
                        raise MapError("that is too far away")
                    x.base = int(m[4]), away & 0xFFFF
                else:
                    x.layers = layers = [[], [], []]
                lists.append(x)
                continue
            name, *rest = line.split()
            if name not in LAYERS or layers is None:
                raise MapError("%r: want change N: L, list N map=M, or a layer of a list" % line)
            k = LAYERS.index(name)
            for item in rest:
                place, _eq, what = item.partition("=")
                c = cell(place, k, w)
                run, block = re.fullmatch(r"(\d+)\+(\d+)\*(\d+)", what), re.fullmatch(r"(\d[\d:_]*)/(\d+)", what)
                if run:
                    a, s, count = (number(v, 255, item) for v in run.groups())
                    layers[k].append(("run", c, a, s, number(str(count), 255, item, 1)))
                elif block:
                    cells = [(c + i, number(v, 255, item)) for i, v in enumerate(block[1].split(":")) if v != "_"]
                    if len(cells) > 255:
                        raise MapError("%s: at most 255 cells" % item)
                    layers[k].append(("block", number(block[2], 255, item, 1), cells))
                else:
                    layers[k].append(("cell", c, number(what, 255, item)))
    with At(path):
        if len(slots) != SLOTS:
            raise MapError("%d changes; there must be %d" % (len(slots), SLOTS))
        for s in slots:
            if s is not None and s >= len(lists):
                raise MapError("there is no list %d" % s)
        for i, x in enumerate(lists[1:], 1):
            if x.base and (not 0 < x.base[0] < len(lists) or lists[x.base[0]].base):
                raise MapError("list %d: list %d has no cells of its own" % (i, x.base[0]))
    return slots, lists
