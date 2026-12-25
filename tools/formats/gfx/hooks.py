"""What the generic tools ask the codec of the pictures (toolkit/snesdis/codec/registry.py), and the packed blocks it has as files. Tiles hold no address."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import gfxsheets as G           # noqa: E402
import packing                  # noqa: E402
from snesdis import profile     # noqa: E402

whole = True


def pointer_fields(_rom):
    return []


def edited_fields(_address, _data, _tree):
    return []


def packed_blocks(top):
    """{number: unpacked bytes}. top: the asset tree; without pictures in it, those of the ROM."""
    rom, folder = profile.current().read_rom(), os.path.join(top, "gfx")
    number = {s.name: s.block for s in G.sheets() if s.block is not None}
    try:
        if os.path.isdir(folder) and os.listdir(folder):
            data = G.read(folder, rom, True)
        else:
            data = {n: d for n, d in G.from_rom(rom).items() if n in number}
    except G.GfxError as e:
        raise packing.PackError("gfx: %s" % e) from None
    return {number[n]: d for n, d in data.items()}


def change_block(top, number, random):
    """For the test of changed games (packedtest.py): change 64 pixels of a picture."""
    from snesdis.codec import png
    s = next(s for s in G.sheets() if s.block == number)
    path = os.path.join(top, "gfx", *s.file.split("/"))
    width, height, pixels, colours, _ = png.read(path)
    pixels = bytearray(pixels)
    for i in range(len(pixels) // 2, len(pixels) // 2 + 64):
        pixels[i] = random.randrange(G.COLOURS[s.form])
    png.write(path, width, height, bytes(pixels), colours)
