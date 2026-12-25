"""Pictures of the persons and things, and their animations (docs/formats/actor.md)."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(os.path.dirname(HERE), "gfx"), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import gfxsheets as G                   # noqa: E402
from actorfile import ActorError, blocks    # noqa: E402

COUNT, HEAD, POSE, TILE = 256, 6, 6, 32
END, ON = 0xFFFF, 0xFFFE
DIRECTIONS = ("up", "right", "down", "left")
STAY = 0xFFFF


def word(data, at):
    return data[at] | data[at + 1] << 8


# --- places in the sheets

class Sheets:
    """Where a tile of the ROM stands in the PNGs of the codec gfx: (name, x, y, bytes behind the start of the tile)."""

    def __init__(self):
        self.by_name = {s.name: s for s in G.sheets() if s.address is not None and s.form == "4"}
        self.where = {}

    def places(self, s):
        if s.name not in self.where:
            to = G.places(s, s.length // TILE)[0]
            self.where[s.name] = to, {p: t for t, p in enumerate(to)}
        return self.where[s.name]

    def find(self, address):
        for s in self.by_name.values():
            if s.address <= address < s.address + s.length // TILE * TILE:
                tile, rest = divmod(address - s.address, TILE)
                p = self.places(s)[0][tile]
                return s, p % s.width * 8, p // s.width * 8, rest
        return None

    def address(self, line, name, x, y, rest):
        s = self.by_name.get(name)
        if s is None:
            line.fail("there is no sheet %s in assets/gfx" % name)
        tile = self.places(s)[1].get(y // 8 * s.width + x // 8) if x < 8 * s.width else None
        if x % 8 or y % 8 or tile is None:
            line.fail("%d,%d is no corner of a tile of the sheet %s (%d pixels wide, %d tiles)" % (x, y, name, 8 * s.width, s.length // TILE))
        return s, tile * TILE + rest


_sheets = []


def sheets():
    if not _sheets:
        _sheets.append(Sheets())
    return _sheets[0]


def show_place(address):
    found = sheets().find(address)
    if not found:
        return "$%06X" % address
    s, x, y, rest = found
    return "%s %d,%d%s" % (s.name, x, y, "+%d" % rest if rest else "")


def read_place(line, words):
    """-> (sheet or None, address or offset in the sheet), words left"""
    m = re.fullmatch(r"\$([0-9A-Fa-f]{6})", words[0])
    if m:
        return None, int(m[1], 16), words[1:]
    m = re.fullmatch(r"(\d+),(\d+)(?:\+(\d+))?", words[1]) if len(words) > 1 else None
    if not m or int(m[3] or 0) >= TILE:
        line.fail("a sheet and the place in it must come first, like \"actors/43_0000 32,64\", or an address like $41FFDF")
    s, offset = sheets().address(line, words[0], int(m[1]), int(m[2]), int(m[3] or 0))
    return s, offset, words[2:]


# --- pictures.txt

PICTURES_HEAD = """# The pictures of the persons and things of the maps, by number (docs/formats/actor.md).
#
#   picture N: palette P  size W H  shadow S  depth D
#     the palette of the sprites (0 to 7), width and height in sprites of 16 by 16 pixels, width of the shadow in sprites (0 none), and
#     what is added to the order in which the sprites lie on one another (0 to 63; most persons have 37)
#   below it a line for each pose, from pose 0 on:
#     sheet x,y  W H  turned
#     the PNG in assets/gfx/ and the upper left corner in it, width and height in sprites of 16 by 16, "-" or h, v, hv. "0 0" is one sprite of
#     8 by 8 pixels. The tiles follow one another as in the sheet: downwards, then to the right. "+16" are bytes behind the start of a tile.
#     An address with a dollar sign stands for tiles that are in no sheet.
#   A person that walks has 16 poses: up, right, down, left, four steps each.
# The order in this file is the order in the ROM and has no other meaning; only picture 0 must stay the first.
"""


def records(data):
    """[(number, start, end)] in the order of the ROM; a number without a picture has the start 0."""
    starts = [word(data, 2 * i) for i in range(COUNT)]
    order = sorted((s, n) for n, s in enumerate(starts) if s)
    ends = [s for s, _n in order[1:]] + [len(data)]
    return [(n, 0, 0) for n, s in enumerate(starts) if not s] + [(n, s, e) for (s, n), e in zip(order, ends)]


def poses(data, start, end):
    """[(address, turned, width, height)]"""
    return [(int.from_bytes(data[a:a + 3], "little"), data[a + 3], data[a + 4], data[a + 5]) for a in range(start + HEAD, end, POSE)]


def show_pictures(tables):
    data, out = tables["pictures"], [PICTURES_HEAD]
    for n, start, end in records(data):
        if not start:
            out.append("\npicture %d: none\n" % n)
            continue
        palette, width, w, h, flags, depth = data[start:start + HEAD]
        if (end - start - HEAD) % POSE or flags > 1 or width and not flags:
            raise ActorError("picture %d has a form that the file cannot say" % n)
        out.append("\npicture %d: palette %d  size %d %d  shadow %d  depth %d\n" % (n, palette, w, h, width + 1 if flags else 0, depth))
        for i, (address, turned, w, h) in enumerate(poses(data, start, end)):
            turn = ("h" if turned & 0x20 else "") + ("v" if turned & 0x40 else "") or "-"
            out.append("  %-26s %d %d  %-2s   # %d\n" % (show_place(address), w, h, turn, i))
    return "".join(out)


def read_pictures(path, pointers=None):
    """pointers: a list that gets (offset, sheet or None, offset in it or address) of each pose."""
    starts, body = {}, bytearray(2 * COUNT)
    for head, lines in blocks(path):
        w = head.words
        if len(w) < 4 or w[0] != "picture" or w[2] != ":":
            head.fail("a picture begins with a line like \"picture 4: palette 6  size 1 2  shadow 1  depth 37\"")
        n = head.whole(w[1], 0, COUNT - 1, "the number of the picture")
        if n in starts:
            head.fail("picture %d stands there twice" % n)
        if w[3:] == ["none"]:
            if lines:
                lines[0].fail("picture %d is none and has no poses" % n)
            starts[n] = 0
            continue
        if len(w) != 12 or [w[3], w[5], w[8], w[10]] != ["palette", "size", "shadow", "depth"]:
            head.fail("a picture begins with a line like \"picture 4: palette 6  size 1 2  shadow 1  depth 37\"")
        if not 1 <= len(lines) <= 256:
            head.fail("picture %d has %d poses; it can have 1 to 256" % (n, len(lines)))
        if n and len(body) == 2 * COUNT:
            head.fail("picture 0 must be the first: Map_ResetPlayer reads its head by the place")
        starts[n], shadow = len(body), head.whole(w[9], 0, 3, "the shadow")
        body += bytes([head.whole(w[4], 0, 7, "the palette"), max(0, shadow - 1), head.whole(w[6], 0, 15, "the width"), head.whole(w[7], 0, 15, "the height"),
                       int(shadow > 0), head.whole(w[11], 0, 63, "the depth")])
        for line in lines:
            sheet, place, rest = read_place(line, line.words)
            if len(rest) != 3 or rest[2] not in ("-", "h", "v", "hv"):
                line.fail("behind the place must stand width, height and one of - h v hv")
            wide, high = line.whole(rest[0], 0, 4, "the width"), line.whole(rest[1], 0, 4, "the height")
            if (wide == 0) != (high == 0):
                line.fail("only both together can be 0")
            turned = (0x20 if "h" in rest[2] else 0) | (0x40 if "v" in rest[2] else 0)
            if sheet and place + (0x80 * wide * high or TILE) > sheet.length:
                line.fail("the picture goes on behind the last tile of the sheet %s" % sheet.name)
            if pointers is not None and (sheet or place):
                pointers.append((len(body), sheet, place))
            body += (place + (sheet.address if sheet else 0)).to_bytes(3, "little") + bytes([turned, wide, high])
    missing = [n for n in range(COUNT) if n not in starts]
    if missing:
        raise ActorError("%s: picture %s is missing; write \"none\" for one that is not used" % (path, ", ".join(map(str, missing[:9]))))
    if len(body) > 0x10000:
        raise ActorError("%s: %d bytes; the pictures can have 65536" % (path, len(body)))
    for n, s in starts.items():
        body[2 * n:2 * n + 2] = s.to_bytes(2, "little")
    return {"pictures": bytes(body)}


# --- animations.txt

ANIMATIONS = 31           # the scripts name them by number
ANIMATIONS_HEAD = """# The animations of the persons, by number (docs/formats/actor.md). A script starts one with the command `animate`.
#
#   animation N:
#     pose frames       the pose of the picture, and how many frames it stays after the first
#     on N              goes on with line N of this animation, counted from 0; this line takes a frame too
#     end D             the end; the person stands as the direction says: up, right, down, left, or stay for the pose it has
"""


def show_animations(tables):
    starts, steps = [word(tables["animations"], a) for a in range(0, len(tables["animations"]), 2)], tables["steps"]
    if starts != sorted(starts) or starts[0]:
        raise ActorError("the animations do not follow one another")
    out = [ANIMATIONS_HEAD]
    for n, (a, b) in enumerate(zip(starts, starts[1:] + [len(steps)])):
        out.append("\nanimation %d:\n" % n)
        for at in range(a, b, 4):
            pose, value = word(steps, at), word(steps, at + 2)
            if pose == END:
                out.append("  end %s\n" % (DIRECTIONS[value] if value < 4 else "stay" if value == STAY else "$%X" % value))
            elif pose == ON:
                out.append("  on %d\n" % value)
            else:
                out.append("  %d %d\n" % (pose, value))
    return "".join(out)


def read_animations(path):
    starts, steps = [], bytearray()
    for head, lines in blocks(path):
        if len(head.words) != 3 or head.words[0] != "animation":
            head.fail("an animation begins with a line like \"animation 4:\"")
        n = head.whole(head.words[1], 0, 254, "the number of the animation")
        if n != len(starts):
            head.fail("animation %d stands where %d must stand" % (n, len(starts)))
        if not lines or lines[-1].words[0] not in ("on", "end"):
            (lines[-1] if lines else head).fail("animation %d must end with \"on\" or \"end\"" % n)
        starts.append(len(steps))
        for line in lines:
            first, value = line.want(2, "a pose and its frames, \"on\" and a line, or \"end\" and a direction")
            if first == "on":
                w = ON, line.whole(value, 0, len(lines) - 1, "the line to go on with")
                if lines[w[1]].words[0] in ("on",):
                    line.fail("line %d of the animation is no pose" % w[1])
            elif first == "end":
                w = END, DIRECTIONS.index(value) if value in DIRECTIONS else STAY if value == "stay" else line.whole(value, 0, 0xFFFF, "up, right, down, left or stay: the end")
            else:
                w = line.whole(first, 0, 255, "the pose"), line.whole(value, 0, 255, "the number of frames")
            steps += w[0].to_bytes(2, "little") + w[1].to_bytes(2, "little")
    if len(starts) < ANIMATIONS:
        raise ActorError("%s: animation %d is missing: there must be at least %d, because the scripts name them by number" % (path, len(starts), ANIMATIONS))
    return {"animations": b"".join(s.to_bytes(2, "little") for s in starts), "steps": bytes(steps)}
