"""Pictures as PNG and tile maps as text, by the list sheets.txt (docs/formats/gfx.md): from the ROM to a tree, and from a tree to the bytes.

An index of a PNG is the value of the pixel in the game, whatever the palette shows. Index 255 fills the place behind the last tile; so the sheets with 256
colours have as many tiles as places."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packed_list              # noqa: E402
import packing                  # noqa: E402
import textfile                 # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import to_off     # noqa: E402
from snesdis.codec import png, tiles    # noqa: E402

LIST = os.path.join(HERE, "sheets.txt")
NONE = 255
COLOURS = {"4": 16, "2": 4, "1": 2, "8": 256, "m7": 256}
TILE = re.compile(r"(\d+)/([0-7])(h?)(v?)(!?)")


class GfxError(Exception):
    pass


class Sheet:
    """name; block: number or None; address, length of plain tiles; form; width in tiles; cell (width, height, by columns); palette (first, address, count) or None."""

    def __init__(self, line):
        name, source, form, width, cell, palette = line.split()[:6]
        self.name, self.form, self.width = name, form, int(width)
        self.block = self.address = self.length = self.palette = None
        m = re.fullmatch(r"(\w\w):(\w{4})\+(\w+)", source)
        if m:
            self.address, self.length = int(m[1] + m[2], 16), int(m[3], 16)
        else:
            self.block = int(source)
        m = re.fullmatch(r"(\d+)x(\d+)(c?)", cell)
        self.cell = (int(m[1]), int(m[2]), bool(m[3])) if m else (1, 1, False)
        m = re.fullmatch(r"(?:(\d+):)?(\w\w):(\w{4})(?:\*(\d+))?", palette)
        if m:
            self.palette = int(m[1] or 0), int(m[2] + m[3], 16), int(m[4] or 16)
        elif palette != "grey":
            raise GfxError("%s: %s is no palette" % (name, palette))
        if self.width % self.cell[0]:
            raise GfxError("%s: the cells do not fill the width" % name)

    @property
    def file(self):
        return self.name + (".txt" if self.form == "map" else ".png")

    @property
    def label(self):
        return "Gfx_" + "".join(p[:1].upper() + p[1:] for p in re.split(r"[/_]", self.name))


def sheets():
    out = []
    with open(LIST, encoding="utf-8") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                out.append(Sheet(line))
    return out


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "gfx")


def from_rom(rom):
    """{name: bytes}"""
    offsets, out = {b.number: b.off for b in packed_list.blocks(rom)}, {}
    for s in sheets():
        out[s.name] = packing.unpack(rom, offsets[s.block])[0] if s.block is not None else bytes(rom[to_off(s.address):to_off(s.address) + s.length])
    return out


def places(s, count):
    """[place of each tile, counted row by row in the picture], number of rows"""
    w, h, columns = s.cell
    across, out = s.width // w, []
    for t in range(count):
        cell, inside = divmod(t, w * h)
        x, y = (inside // h, inside % h) if columns else (inside % w, inside // w)
        out.append((cell // across * h + y) * s.width + cell % across * w + x)
    return out, -(-count // (across * w * h)) * h


def palette(s, rom):
    n = COLOURS[s.form]
    if s.palette is None:
        out = [(255 * i // (n - 1),) * 3 for i in range(n)]
    else:
        first, address, count = s.palette
        o, out = to_off(address), [(0, 0, 0)] * first
        for i in range(count):
            w = rom[o + 2 * i] | rom[o + 2 * i + 1] << 8
            out.append(tuple((v << 3 | v >> 2) for v in (w & 31, w >> 5 & 31, w >> 10 & 31)))
        out += [(0, 0, 0)] * (n - len(out))
    return out + [(255, 0, 255)] * (256 - len(out))


def to_picture(s, data):
    """(width, height, pixels)"""
    size = tiles.TILE_BYTES[s.form]
    if len(data) % size:
        raise GfxError("%s: %d bytes are no whole number of tiles" % (s.name, len(data)))
    where, rows = places(s, len(data) // size)
    across = s.width * 8
    out = bytearray([NONE]) * (across * rows * 8)
    for t, p in enumerate(where):
        tile = tiles.decode_tile(s.form, data, t * size)
        at = p // s.width * across * 8 + p % s.width * 8
        for y in range(8):
            out[at + y * across:at + y * across + 8] = bytes(tile[8 * y:8 * y + 8])
    return across, rows * 8, bytes(out)


def from_picture(s, path, length):
    try:
        width, height, pixels, _colours, _ = png.read(path)
    except FileNotFoundError:
        raise GfxError("%s is missing" % path) from None
    except OSError as e:
        raise GfxError("%s cannot be read: %s" % (path, e.strerror)) from None
    except ValueError as e:
        raise GfxError(str(e) if path in str(e) else "%s: %s" % (path, e)) from None
    size, out = tiles.TILE_BYTES[s.form], bytearray()
    where, rows = places(s, length // size)
    if (width, height) != (8 * s.width, 8 * rows):
        raise GfxError("%s: the picture is %d x %d, not %d x %d" % (path, width, height, 8 * s.width, 8 * rows))
    for p in where:
        at = p // s.width * width * 8 + p % s.width * 8
        tile = b"".join(pixels[at + y * width:at + y * width + 8] for y in range(8))
        if max(tile) >= COLOURS[s.form]:
            raise GfxError("%s: the tile in column %d, row %d has colour %d; the picture has the colours 0 to %d" % (path, p % s.width, p // s.width, max(tile), COLOURS[s.form] - 1))
        out += tiles.encode_tile(s.form, tile)
    if s.form not in ("8", "m7"):
        rest = set(range(s.width * rows)) - set(where)
        for p in sorted(rest):
            at = p // s.width * width * 8 + p % s.width * 8
            if any(pixels[at + y * width + x] != NONE for y in range(8) for x in range(8)):
                raise GfxError("%s: column %d, row %d is behind the last of the %d tiles; it must stay empty (colour 255)" % (path, p % s.width, p // s.width, len(where)))
    return bytes(out)


def show_map(s, data):
    words = [data[i] | data[i + 1] << 8 for i in range(0, len(data) - 1, 2)]
    if len(data) % 2:
        raise GfxError("%s: half a word" % s.name)
    out = ["# A tile map: number/palette of each tile, h v turned over, ! in front; %d in a line (docs/formats/gfx.md)." % s.width]
    for y in range(0, len(words), s.width):
        out.append(" ".join("%-7s" % ("%d/%d%s%s%s" % (w & 0x3FF, w >> 10 & 7, "h" if w & 0x4000 else "", "v" if w & 0x8000 else "", "!" if w & 0x2000 else "")) for w in words[y:y + s.width]).rstrip())
    return "\n".join(out) + "\n"


def read_map(path, length):
    out = bytearray()
    text = textfile.read(path, GfxError).split("\n")
    for n, line in enumerate(text, 1):
        for word in line.split("#")[0].split():
            m = TILE.fullmatch(word)
            if not m or int(m[1]) > 1023:
                raise GfxError("%s, line %d: %r is no tile like 114/2 or 114/2hv! (0 to 1023, palette 0 to 7)" % (path, n, word))
            w = int(m[1]) | int(m[2]) << 10 | (0x4000 if m[3] else 0) | (0x8000 if m[4] else 0) | (0x2000 if m[5] else 0)
            out += w.to_bytes(2, "little")
    if len(out) != length:
        raise GfxError("%s: %d tiles, not %d" % (path, len(out) // 2, length // 2))
    return bytes(out)


def write(top, rom):
    data = from_rom(rom)
    for s in sheets():
        path = os.path.join(top, *s.file.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if s.form == "map":
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(show_map(s, data[s.name]))
        else:
            png.write(path, *to_picture(s, data[s.name]), palette(s, rom))


def read_one(s, top, length):
    path = os.path.join(top, *s.file.split("/"))
    return read_map(path, length) if s.form == "map" else from_picture(s, path, length)


def read(top, rom, packed):
    """{name: bytes} of the packed sheets or of the others. A picture has as many tiles as in the ROM: the loaders copy a fixed number."""
    lengths = {b.number: b.length for b in packed_list.blocks(rom)}
    files = [s.file for s in sheets()]
    for folder in sorted({os.path.dirname(f) for f in files}):
        for ending in (".png", ".txt"):
            textfile.only(os.path.join(top, folder), [os.path.basename(f) for f in files if os.path.dirname(f) == folder], ending, GfxError, "picture")
    return {s.name: read_one(s, top, lengths[s.block] if s.block is not None else s.length) for s in sheets() if (s.block is not None) == packed}
