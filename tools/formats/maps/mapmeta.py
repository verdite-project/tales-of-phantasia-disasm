"""The metatiles of the maps as text: a line for each, four tiles, upper left, upper right, lower left, lower right.

    017: 114/2 115/2 130/2h 131/2!  33
A tile is its number, a / and its palette, then h, v turned over, ! in front. Set ground_N has the kind of the ground behind the tiles (docs/map.md).
"""
import re

import mapbase as B
import packing_forms as F
from mapbase import At, MapError, number

TILE = re.compile(r"(\d+)/([0-7])(h?)(v?)(!?)")
MOST = 256
NO_ROUTINE = 21, 30               # Ground_Actions (C6:CD85) ends with 20, and the game compares with 31 (C6:CD5E): it would jump into other data
HEAD = """# Metatiles (docs/formats/maps.md): number: tile/palette of the upper left, upper right, lower left, lower right quarter.
# h, v: turned over; !: in front."""
KINDS_HEAD = """
# The last number is the kind of the ground:
#  0, 1, 16+ free unless named here    5, 7 stairs up to the right, two across for one up    12 to the lower level    16, 17 covers the feet
#  2 hurts                             6, 8 the same down to the right                       13 to the upper level    18 hurts, with a sound
#  3 mirrors downwards                 9 stairs up to the right, one for one                 14 closed on the lower   19 half as fast
#  4 mirrors upwards                   10 the same down                                      15 closed on the upper   20 keeps footprints
#  31 only for the party               11 straight stairs                                    32 closed                33 closed, one speaks across it
#  21 to 30 have no routine in the game"""


def decode(block):
    """[(four words)]"""
    words, used = F.unpack_tile_words(block)
    if used != len(block):
        raise MapError("%d bytes behind the metatiles" % (len(block) - used))
    w = [B.word(words, i) for i in range(0, len(words), 2)]
    return [tuple(w[i:i + 4]) for i in range(0, len(w), 4)]


def encode(tiles):
    if not 1 <= len(tiles) <= MOST:
        raise MapError("a set has 1 to %d metatiles, not %d" % (MOST, len(tiles)))
    return F.pack_tile_words(b"".join(w.to_bytes(2, "little") for four in tiles for w in four))


def show_tile(w):
    return "%d/%d%s%s%s" % (w & 0x3FF, w >> 10 & 7, "h" if w & 0x4000 else "", "v" if w & 0x8000 else "", "!" if w & 0x2000 else "")


def read_tile(text):
    m = TILE.fullmatch(text)
    if not m or int(m[1]) > 1023:
        raise MapError("%r is no tile like 114/2 or 114/2hv! (0 to 1023, palette 0 to 7)" % text)
    return int(m[1]) | int(m[2]) << 10 | (0x4000 if m[3] else 0) | (0x8000 if m[4] else 0) | (0x2000 if m[5] else 0)


def show(tiles, kinds=None):
    out = [HEAD + (KINDS_HEAD if kinds is not None else "")]
    for i in range(max(len(tiles), len(kinds or ()))):
        if i >= len(tiles):
            raise MapError("a kind for a metatile that is not there")
        line = ("%03d: %s" % (i, " ".join("%-8s" % show_tile(w) for w in tiles[i]))).rstrip()
        out.append(line + ("" if kinds is None else "  %s" % (kinds[i] if i < len(kinds) else "-")))
    return "\n".join(out).replace(" \n", "\n") + "\n"


def load(path, with_kinds):
    """-> (tiles, kinds or None). - in place of the kind: the set of kinds ends before; the game then takes what is in memory."""
    tiles, kinds = [], bytearray() if with_kinds else None
    for n, line in B.lines(path):
        with At(path, n):
            first, *rest = line.split()
            if first != "%03d:" % len(tiles):
                raise MapError("here must stand %03d:" % len(tiles))
            if len(rest) != 4 + with_kinds:
                raise MapError("want four tiles%s" % (" and the kind of the ground" if with_kinds else ""))
            tiles.append(tuple(read_tile(t) for t in rest[:4]))
            if with_kinds and rest[4] != "-":
                if len(kinds) != len(tiles) - 1:
                    raise MapError("a kind behind a metatile without one")
                kinds.append(number(rest[4], 127, "kind of the ground"))
                if NO_ROUTINE[0] <= kinds[-1] <= NO_ROUTINE[1]:
                    raise MapError("kind of the ground: the game has no routine for %d to %d" % NO_ROUTINE)
    with At(path):
        if not 1 <= len(tiles) <= MOST:
            raise MapError("a set has 1 to %d metatiles, not %d" % (MOST, len(tiles)))
        if with_kinds and not kinds:
            raise MapError("no metatile has a kind")
    return tiles, None if kinds is None else bytes(kinds)
