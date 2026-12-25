"""assets/actor/ as a whole: out of the ROM, and back into the ranges."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import actorlists as L                  # noqa: E402
import actorpictures as P               # noqa: E402
from snesdis import profile             # noqa: E402
from snesdis.c816 import to_off         # noqa: E402

SPRITES_HEAD = """# Things that are made of several sprites, for the behaviours that draw them themselves (docs/formats/actor.md).
#
#   x and y     from the place of the thing on the screen, in pixels
#   tile        $0A0/6/2hv: number of the tile ($000 to $1FF), palette, priority over the layers (0 to 3), h and v turned over
#   depth       added to the order in which the sprites lie on one another, 0 to 63
# A list with "depth" behind its name may have more or fewer lines; the others must keep their number.
"""
NUMBERS_HEAD = """# Numbers of the persons and things: ways, heights, sizes, frames (docs/formats/actor.md). A line for each step.
"""
# name: address, bytes, label
RANGES = {
    "pictures": (0xCAA693, 0x4BBC, "Picture_Records"),
    "animations": (0xC21106, 0x3E, "Animations"),
    "steps": (0xC21144, 0x4A4, "Animation_Steps"),
    **{l.name: (l.address, l.size, l.name) for l in L.SPRITES + L.NUMBERS},
}
# file: to text, from the file
FILES = {
    "pictures.txt": (P.show_pictures, P.read_pictures),
    "animations.txt": (P.show_animations, P.read_animations),
    "sprites.txt": (L.to_text(SPRITES_HEAD, L.SPRITES), L.from_file(L.SPRITES)),
    "numbers.txt": (L.to_text(NUMBERS_HEAD, L.NUMBERS), L.from_file(L.NUMBERS)),
}


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "actor")


def original(rom):
    return {n: bytes(rom[to_off(a):to_off(a) + size]) for n, (a, size, _label) in RANGES.items()}


def extract(rom, top, only_missing=False):
    data = original(rom)
    os.makedirs(top, exist_ok=True)
    for name, (show, _read) in FILES.items():
        path = os.path.join(top, name)
        if not (only_missing and os.path.isfile(path)):
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(show(data))


def build(top, files=FILES):
    out = {}
    for name in files:
        out.update(FILES[name][1](os.path.join(top, name).replace("\\", "/")))
    return out


def compare(rom, built):
    return sorted(n for n, data in original(rom).items() if built.get(n) != data)


def pointers(top):
    """[(offset in the range of the pictures, target, form)]: where each pose has its tiles, as edited_fields wants it."""
    out = []
    P.read_pictures(os.path.join(top, "pictures.txt"), out)
    return [(at, (sheet.address, place) if sheet else place, "ptr24") for at, sheet, place in out]


def tables(rom):
    """The poses as the ROM has them: {number of the picture: (head of 6 bytes, [(address, turned, width, height)])}."""
    data = original(rom)["pictures"]
    return {n: (data[s:s + P.HEAD], P.poses(data, s, e)) for n, s, e in P.records(data) if s}
