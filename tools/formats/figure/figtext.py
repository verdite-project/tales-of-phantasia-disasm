"""The figures as text, and back. docs/formats/figure.md has the grammar; an error names file and line."""
import re

import figbase as B
from figbase import Data, FigureError, Film, Picture, Sprites, Table

NUMBER = re.compile(r"-?\d+|\$[0-9A-F]+")
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
FLIPS = {0: "", B.FLIP_H: "h", B.FLIP_V: "v", B.FLIP_H | B.FLIP_V: "hv"}
FLIP_VALUES = {v: k for k, v in FLIPS.items() if v}
HEAD = "# %s: docs/formats/figure.md says what the words mean.\n"


def raw(v):
    return v if isinstance(v, str) else "$%04X" % v


def write(name, parts, sheets):
    out = [HEAD % name]
    for part, items in parts:
        out.append("\n[%s]\n" % part.name)
        for i in items:
            out.append("\n" + item_text(i, sheets))
    return "".join(out)


def item_text(i, sheets):
    if i.kind == "table":
        return "table %s\n" % i.name + "".join("  %d %s\n" % (n, "none" if f == 0 else raw(f)) for n, f in enumerate(i.films))
    if i.kind == "film":
        end = {"again": "again", None: "goes on"}.get(i.end) or "from %d" % i.end[1]
        return "film %s\n" % i.name + "".join("  %d %s\n" % (n, {B.NONE: "nothing", B.HIDE: "hide"}.get(p) or raw(p)) for n, p in i.steps) + "  %s\n" % end
    if i.kind == "picture":
        s = "picture %s" % i.name + ("" if i.place is None else " at %d,%d" % i.place) + " sprites %s" % raw(i.sprites)
        s += (" palette %d" % i.palette if i.palette else "") + (" flip %s" % FLIPS[i.flip] if i.flip else "")
        return s + (" boxes %s" % " ".join(b or "none" for b in i.boxes) if i.boxes else "") + "\n"
    if i.kind == "sprites":
        s = "sprites %s size %d,%d%s\n" % (i.name, *i.size, " fixed" if i.fixed else "")
        for big, flip, x, y, tile in i.sprites:
            s += "  %-2d %4d %4d %s%s\n" % (16 if big else 8, x, y, "$%04X" % tile if i.fixed else sheets.name(tile), " " + FLIPS[flip] if flip else "")
        return s
    return "bytes %s\n" % i.name + "".join("  %s\n" % i.data[k:k + 16].hex(" ") for k in range(0, len(i.data), 16))


def write_boxes(boxes):
    return HEAD % B.BOXES + "# body: left, top, right, bottom from the place of the figure. strike: the width that turns it round, then the same four\n" + "".join("%-10s %s\n" % (n, " ".join("%4d" % v for v in b)) for n, b in boxes)


def lines(text):
    for n, line in enumerate(text.splitlines(), 1):
        line = line.split("#")[0].rstrip()
        if line:
            yield n, line


class Lines:
    """The words of a file with the place for messages."""

    def __init__(self, path, text):
        self.path, self.list, self.at = path, list(lines(text)), 0

    def fail(self, text, line=None):
        raise FigureError("%s:%d: %s" % (self.path, line or self.line, text))

    def next(self):
        self.line, text = self.list[self.at]
        self.at += 1
        return text

    def inner(self):
        """The lines that belong to a thing: they start with a space."""
        while self.at < len(self.list) and self.list[self.at][1][0] in " \t":
            yield self.next().split()

    def number(self, word, low, high, what):
        if not NUMBER.fullmatch(word):
            self.fail("%s must be a number, not %r" % (what, word))
        v = int(word[1:], 16) if word[0] == "$" else int(word)
        if not low <= v <= high:
            self.fail("%s is %s, but it goes from %d to %d" % (what, word, low, high))
        return v


def read(path, text, parts, sheets):
    """[(part, [items])]. Each item gets `line`."""
    src, out, names = Lines(path, text), [], {}
    wanted = {p.name: p for p in parts}
    readers = {"table": table, "film": film, "picture": picture, "sprites": sprites, "bytes": data}
    while src.at < len(src.list):
        words = src.next().split()
        head = re.fullmatch(r"\[(\w+)\]", words[0]) if len(words) == 1 else None
        if head:
            if head[1] not in wanted or any(p.name == head[1] for p, _i in out):
                src.fail("[%s] is here twice, or this file has no such part: it has %s" % (head[1], ", ".join(wanted)))
            out.append((wanted[head[1]], []))
            continue
        if words[0] not in readers:
            src.fail("%r is none of table, film, picture, sprites, bytes" % words[0])
        if not out:
            src.fail("this stands before the first part; the first line must be [%s]" % parts[0].name)
        if len(words) < 2 or not NAME.fullmatch(words[1]):
            src.fail("%s needs a name of letters, digits and _" % words[0])
        name = " ".join(words[:2])
        if name in names:
            src.fail("%s is already in line %d" % (name, names[name]))
        line = src.line
        names[name] = line
        item = readers[words[0]](src, words, sheets)
        item.line = line
        out[-1][1].append(item)
    missing = [n for n in wanted if n not in [p.name for p, _i in out]]
    if missing:
        raise FigureError("%s: the part [%s] is missing" % (path, missing[0]))
    return sorted(out, key=lambda x: parts.index(x[0]))


def reference(src, word, what):
    """A name, file:name, or a number that is kept as it is."""
    if word[0] == "$":
        return src.number(word, 0, 0xFFFF, what)
    if not re.fullmatch(r"(?:[\w/]+:)?[A-Za-z_]\w*", word):
        src.fail("%s must be a name, not %r" % (what, word))
    return word


def only(src, words, n, form):
    if len(words) != n:
        src.fail("this line must be: %s" % form)


def table(src, words, _sheets):
    only(src, words, 2, "table NAME")
    films = []
    for w in src.inner():
        only(src, w, 2, "NUMBER FILM")
        if src.number(w[0], 0, 999, "the number of the pose") != len(films):
            src.fail("the next pose is %d, not %s" % (len(films), w[0]))
        films.append(0 if w[1] == "none" else reference(src, w[1], "the film"))
    if not films:
        src.fail("the table is empty")
    return Table(words[1], films)


def film(src, words, _sheets):
    only(src, words, 2, "film NAME")
    steps, end, line = [], "missing", src.line
    for w in src.inner():
        if end != "missing":
            src.fail("nothing may follow the end of a film")
        if w == ["again"]:
            end = "again"
        elif w == ["goes", "on"]:
            end = None
        elif w[0] == "from" and len(w) == 2:
            end = ("at", src.number(w[1], 0, 0xFFFF, "the frame"))
        else:
            only(src, w, 2, "FRAMES PICTURE, or the end: again, from FRAME, goes on")
            n = src.number(w[0], 1, 254, "the number of frames")
            steps.append((n, {"nothing": B.NONE, "hide": B.HIDE}.get(w[1]) if w[1] in ("nothing", "hide") else reference(src, w[1], "the picture")))
    if end == "missing":
        src.fail("the film %s has no end: again, from FRAME or goes on" % words[1], line)
    if end == "again" and not steps:
        src.fail("the film %s has no picture" % words[1], line)
    if isinstance(end, tuple) and end[1] >= sum(n for n, _p in steps):
        src.fail("the film %s has %d frames and cannot go on from %d: the game would search for ever" % (words[1], sum(n for n, _p in steps), end[1]), line)
    return Film(words[1], steps, end)


def picture(src, words, _sheets):
    got, k = {}, 2
    count = {"at": 1, "sprites": 1, "palette": 1, "flip": 1}
    while k < len(words):
        w = words[k]
        if w in got or w not in count and w != "boxes":
            src.fail("%r is none of at, sprites, palette, flip, boxes, or it is here twice" % w)
        n = count.get(w, len(words) - k - 1)
        got[w] = words[k + 1:k + 1 + n]
        if len(got[w]) < max(n, 1):
            src.fail("nothing follows %s" % w)
        k += 1 + n
    if "sprites" not in got:
        src.fail("the picture %s names no sprites" % words[1])
    place = None
    if "at" in got:
        place = got["at"][0].split(",")
        if len(place) != 2:
            src.fail("at must be followed by X,Y")
        place = tuple(src.number(v, -128, 127, "the place") for v in place)
    flip = got.get("flip", ["none"])[0]
    if flip != "none" and flip not in FLIP_VALUES:
        src.fail("flip must be h, v or hv, not %r" % flip)
    boxes = got.get("boxes", [])
    if len(boxes) > 2:
        src.fail("a picture has two boxes at most: the body and the weapon")
    return Picture(words[1], place, FLIP_VALUES.get(flip, 0), src.number(got.get("palette", ["0"])[0], 0, 7, "the palette"), reference(src, got["sprites"][0], "the sprites"),
                   [None if b == "none" else b for b in boxes])


def sprites(src, words, sheets):
    if len(words) not in (4, 5) or words[2] != "size" or len(words[3].split(",")) != 2 or words[4:] not in ([], ["fixed"]):
        src.fail("this line must be: sprites NAME size WIDTH,HEIGHT, and fixed for numbers of tiles in the video memory")
    size, fixed = tuple(src.number(v, 0, 255, "the size") for v in words[3].split(",")), len(words) == 5
    lst = []
    for w in src.inner():
        if len(w) not in (4, 5) or w[0] not in ("8", "16"):
            src.fail("this line must be: 8 or 16, X, Y, TILE, and h, v or hv for a turned one")
        if len(w) == 5 and w[4] not in FLIP_VALUES:
            src.fail("%r is none of h, v, hv" % w[4])
        x, y = (src.number(v, -32768, 32767, "the place") for v in w[1:3])
        try:
            tile = src.number(w[3], 0, 0xFFFF, "the tile") if fixed else sheets.address(w[3], 4 if w[0] == "16" else 1)
        except FigureError as e:
            if str(e).startswith(src.path):
                raise
            src.fail(str(e))
        lst.append((int(w[0] == "16"), FLIP_VALUES[w[4]] if len(w) == 5 else 0, x, y, tile))
    if len(lst) > 127:
        src.fail("%s has %d sprites, and 127 are the most" % (words[1], len(lst)))
    return Sprites(words[1], size, fixed, lst)


def data(src, words, _sheets):
    only(src, words, 2, "bytes NAME")
    out = b""
    for w in src.inner():
        for v in w:
            if not re.fullmatch(r"[0-9a-fA-F]{2}", v):
                src.fail("%r is no byte" % v)
        out += bytes(int(v, 16) for v in w)
    return Data(words[1], out)


def read_boxes(path, text):
    """[(name, words)]"""
    src, out, seen = Lines(path, text), [], {}
    while src.at < len(src.list):
        w = src.next().split()
        kind = re.fullmatch(r"(body|strike)\d+", w[0])
        if not kind:
            src.fail("a line starts with body or strike and a number, not with %r" % w[0])
        if w[0] in seen:
            src.fail("%s is already in line %d" % (w[0], seen[w[0]]))
        seen[w[0]] = src.line
        only(src, w, 5 if kind[1] == "body" else 6, "%s %sLEFT TOP RIGHT BOTTOM" % (w[0], "" if kind[1] == "body" else "WIDTH "))
        v = tuple(src.number(v, -32768, 32767, "the edge") for v in w[1:])
        out.append((w[0], v))
    return out
