"""The tiles of the maps as indexed PNG files in the colours of a map that uses them.

An index of the PNG is the number of the colour in the game: 16 * palette + value for tiles of 16 colours, 4 * palette + value for those of 4 colours (the third layer).
A tile has only the value; its palette in the picture is the one most metatiles give it. So the pixels of one tile must come from one row of the palette, but it does
not matter from which. Index 255 marks the places behind the last tile. The width of the picture is free."""
import collections
import os

from mapbase import At, MapError
from snesdis.codec import png, tiles

COLUMNS, NONE = 16, 255
GROUND_BASE = 256                       # BG1 counts its tiles from VRAM $0000, BG2 from $1000 (C6:7758 writes $10 to BG12NBA)


def step(form):
    return 16 if form == "4" else 4


def save(path, form, data, colours, rows, columns=COLUMNS):
    """rows: {tile: palette}; colours: 256 colours as (r, g, b)."""
    size = tiles.TILE_BYTES[form]
    n = len(data) // size
    if len(data) % size:
        raise MapError("%d bytes are no whole number of tiles" % len(data))
    high = -(-n // columns)
    pixels = bytearray([NONE]) * (columns * 8 * high * 8)
    for t in range(n):
        tile, base = tiles.decode_tile(form, data, t * size), step(form) * rows.get(t, 0)
        at = (t // columns * columns * 8 + t % columns) * 8
        for y in range(8):
            pixels[at + y * columns * 8:at + y * columns * 8 + 8] = bytes(v + base for v in tile[8 * y:8 * y + 8])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    png.write(path, columns * 8, high * 8, bytes(pixels), colours)


def load(path, form, most):
    """The bytes of the tiles. most: tiles that there may be."""
    try:
        width, height, pixels, _colours, _ = png.read(path)
    except FileNotFoundError:
        raise MapError("%s is missing" % path) from None
    except OSError as e:
        raise MapError("%s cannot be read: %s" % (path, e.strerror)) from None
    except ValueError as e:
        raise MapError(str(e) if path in str(e) else "%s: %s" % (path, e)) from None
    out, last, row, columns = bytearray(), None, step(form), width // 8
    with At(path):
        if width % 8 or height % 8 or not height or not width:
            raise MapError("width and height must be multiples of 8, not %d x %d" % (width, height))
        for t in range(columns * height // 8):
            at = (t // columns * columns * 8 + t % columns) * 8
            tile = b"".join(pixels[at + y * width:at + y * width + 8] for y in range(8))
            if tile.count(NONE) == 64:
                last = t if last is None else last
                continue
            if last is not None:
                raise MapError("tile %d is empty (colour 255), but tile %d behind it is not" % (last, t))
            if len({v // row for v in tile}) != 1:
                raise MapError("tile %d (column %d, row %d) has colours of several palettes; a tile has the %d colours of one" % (t, t % columns, t // columns, row))
            if max(tile) >= 8 * row:
                raise MapError("tile %d uses colour %d; the palettes end with %d" % (t, max(tile), 8 * row - 1))
            out += tiles.encode_tile(form, bytes(v % row for v in tile))
        if len(out) // tiles.TILE_BYTES[form] > most:
            raise MapError("at most %d tiles" % most)
    return bytes(out)


def most_used(sets):
    """{tile: palette}: the palette that most tile words give it. sets: [(metatiles, the first tile of their background)]."""
    count = collections.defaultdict(collections.Counter)
    for s, base in sets:
        for four in s:
            for w in four:
                count[(w & 0x3FF) + base][w >> 10 & 7] += 1
    return {t: min(c, key=lambda k: (-c[k], k)) for t, c in count.items()}
