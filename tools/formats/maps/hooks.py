"""What the generic tools ask the codec of the maps (toolkit/snesdis/codec/registry.py), and the packed blocks it has as files. Nothing in its ranges is an address of the
ROM: the lists of changes count from their own start, and the records of the worlds and the directory of the maps are written as source."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import mapbase as B             # noqa: E402
import maptree as T             # noqa: E402
import mapworld                 # noqa: E402
import packing                  # noqa: E402
from snesdis import profile     # noqa: E402

whole = True


def pointer_fields(_rom):
    return []


def edited_fields(_address, _data, _tree):
    return []


def _tree(top):
    """The tree in top/maps, or None when there is none."""
    folder = os.path.join(top, "maps")
    return T.read(folder, profile.current().read_rom()) if os.path.isdir(folder) and os.listdir(folder) else None


def packed_blocks(top):
    """{number: unpacked bytes} of the maps, metatiles and tiles, and {address: 65,536 cells} of the worlds. top: the asset tree; without maps in it, those of the ROM."""
    rom = profile.current().read_rom()
    try:
        t = _tree(top)
        return {**T.blocks(t, rom), **mapworld.rows(t.world, rom)} if t else {**T.rom_blocks(rom), **mapworld.rows(mapworld.from_rom(rom), rom)}
    except B.MapError as e:
        raise packing.PackError("maps: %s" % e) from None


def change_block(top, number, random):
    """For the test of changed games (packedtest.py): change 64 cells of a layout or 64 pixels of some tiles in their file."""
    import maptmx
    from snesdis.codec import png
    rom, folder = profile.current().read_rom(), os.path.join(top, "maps")
    names = B.Names(rom)
    address = {b.number: b.address for b in T.packed_list.blocks(rom)}[number]
    kind, name = next(k for k, a in names.address.items() if a == address)
    if kind in ("MapLayout", "MapThirdLayout"):
        t = T.read(folder, rom)
        m = T.owners(t)[name]
        path = os.path.join(folder, "map", "%03d.tmx" % m)
        x = maptmx.load(path)
        layer = (x.layout if kind == "MapLayout" else x.own).layers[0]
        at, cells = len(layer.cells) // 2, bytearray(layer.cells)
        for i in range(at, min(at + 64, len(cells))):
            cells[i] = random.choice(layer.cells)
        layer.cells = bytes(cells)
        maptmx.save(path, x, {})
        return
    if kind not in [k for k, _form, _most in T.TILES]:
        raise ValueError("no change is made for %s" % kind)
    path = os.path.join(folder, "tiles", name + ".png")
    width, height, pixels, colours, _ = png.read(path)
    row, pixels = 4 if kind == "MapThirdTiles" else 16, bytearray(pixels)
    for i in range(len(pixels) // 2, len(pixels) // 2 + 64):
        pixels[i] = pixels[i] // row * row + random.randrange(row)
    png.write(path, width, height, bytes(pixels), colours)
