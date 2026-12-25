"""Pictures of the maps, drawn from a tree as the game draws them (docs/map.md): the sheets of metatiles for Tiled, whole maps to look at, and a screen at given
positions of the layers, to compare with the running game.

The picture has the backgrounds of mode 1: front to back BG1 and BG2 with priority, BG1, BG2 without, BG3. On a map with `thirdAdded` BG3 is the sub screen too and is added to the
layers that `colourMath` names. Persons are not in it, nor what changes while the game goes on."""
import os
import struct
import zlib

import mapcolours
import maprecord
import maptiles
import mapworld
from mapbase import number
from snesdis.codec import png, tiles

ORDER = ((0, 1), (1, 1), (0, 0), (1, 0), (2, 1), (2, 0))        # background, priority; front to back
SHEET, SIDE = 16, 256
FRONT, GROUND, THIRD = 0, 1, 2
BACK = 5                                # the bit of the colour math for the colour behind all layers


class Painter:
    """Draws metatiles. A pixel is the number of its colour (0: clear), or that + 128 with priority. base: tile 0 of this background among the tiles of BG1."""

    def __init__(self, metatiles, pixels, step, base=0):
        self.metatiles, self.pixels, self.step, self.base, self.cache = metatiles, pixels, step, base, {}

    def tile(self, w):
        p = self.pixels.get((w & 0x3FF) + self.base) or bytes(64)
        rows = [p[i:i + 8] for i in range(0, 64, 8)]
        if w & 0x8000:
            rows.reverse()
        if w & 0x4000:
            rows = [r[::-1] for r in rows]
        base = (w >> 10 & 7) * self.step + (128 if w & 0x2000 else 0)
        return [bytes(v and v + base for v in r) for r in rows]

    def cell(self, n):
        """16 rows of 16 pixels."""
        if n not in self.cache:
            a, b, c, d = [self.tile(w) for w in self.metatiles[n]] if n < len(self.metatiles) else [[bytes(8)] * 8] * 4
            self.cache[n] = [x + y for x, y in zip(a, b)] + [x + y for x, y in zip(c, d)]
        return self.cache[n]


class Pixels(dict):
    """{number: 64 pixels} of the tiles in a piece of the video memory; a tile is decoded when it is asked for."""

    def __init__(self, form, memory):
        super().__init__()
        self.form, self.memory, self.size = form, memory, tiles.TILE_BYTES[form]

    def get(self, n, default=None):
        if n not in self:
            at = n * self.size
            if at + self.size > len(self.memory):
                return default
            self[n] = tiles.decode_tile(self.form, self.memory, at)
        return self[n]


def memory(t, v, shown):
    """The first 40 KB of the video memory, as the loader and the moving tiles leave them. A set of moving tiles may end in the middle of a tile, and may lie among those of the
    third layer. `keep`: the tiles of the map before stay; here they are empty."""
    out = bytearray(0xA000)

    def put(word, data):
        out[2 * word:2 * word + len(data)] = data
    put(0, t.tiles[v["tilesLow"]])
    if v["tilesHigh"] != "keep":
        put(0x2000, t.tiles[v["tilesHigh"]])
    if v.get("tilesThird"):
        put(number(v["thirdTo"], 0xFFFF, "thirdTo"), t.tiles[v["tilesThird"]][number(v.get("thirdFrom", "0"), 0xFFFF, "thirdFrom"):])
    for n in range(1, maprecord.SETS + 1):
        name, *rest = v.get("moving%d" % n, "-").split()
        if name != "-":
            p = {k: number(x, 0xFFFF, k) for k, x in (r.split("=") for r in rest)}
            put(p["to"], t.tiles[name][shown[n - 1] * p["bytes"]:][:p["bytes"]])
    return bytes(out[:0xA000])


def scene_key(t, m):
    """What the pictures of the metatiles of a map depend on: for front and ground, and for the third layer."""
    v = t.map(m).values
    moving = tuple(v.get("moving%d" % n, "-") for n in range(1, maprecord.SETS + 1))
    return (v["tilesLow"], v["tilesHigh"], v["colours"], moving), (v.get("tilesThird"), v.get("thirdTo"), v.get("thirdFrom"), v["colours"], moving)


class Scene:
    """What a map draws with: painters and layers for BG1 to BG3. shown: the picture that each of the four sets of moving tiles shows."""

    def __init__(self, t, m, shown=(0, 0, 0, 0)):
        v = t.map(m).values
        vram = memory(t, v, shown)
        near = Pixels("4", vram[:0xC000])
        self.words = t.words(m)
        front, ground, third = t.layers(m)
        self.layers = {FRONT: front, GROUND: ground}
        self.painters = {FRONT: Painter(t.metatiles[v["metatilesFront"]], near, 16), GROUND: Painter(t.metatiles[v["metatilesGround"]], near, 16, maptiles.GROUND_BASE)}
        if third:
            self.layers[THIRD] = third
            self.painters[THIRD] = Painter(t.metatiles[v["metatilesThird"]], Pixels("2", vram[0x8000:]), 4)
        flags = v["flags"].split()
        self.math = number(v["colourMath"], 255, "colourMath") if third and "thirdAdded" in flags else 0
        self.around = {k: "%sRepeats" % n in flags for k, n in ((FRONT, "front"), (GROUND, "ground"), (THIRD, "third"))}

    def words_of(self, found):
        """The colours (words) of some pixels from the values of each background there: {background: bytes}."""
        size, words = len(next(iter(found.values()))), self.words
        top, source = bytearray(size), bytearray([BACK]) * size
        for bg, prio in reversed(ORDER):
            if bg in found:
                for i, x in enumerate(found[bg]):
                    if x and x >> 7 == prio:
                        top[i], source[i] = x & 127, bg
        if not self.math & 0x3F or THIRD not in found:
            return [words[c] for c in top]
        out = []
        for c, bg, other in zip(top, source, found[THIRD]):
            w = words[c]
            if self.math >> bg & 1 and other:       # where BG3 is clear, the fixed colour is black, and nothing is halved
                w = add(w, words[other & 127], self.math & 0x80, self.math & 0x40)
            out.append(w)
        return out


def add(a, b, minus, half):
    out = 0
    for shift in (0, 5, 10):
        x, y = a >> shift & 31, b >> shift & 31
        v = max(x - y, 0) if minus else x + y
        out |= min(v >> 1 if half else v, 31) << shift
    return out


def picture(t, m):
    """(width, height, RGB bytes) of a map; all layers begin at the upper left corner."""
    s = Scene(t, m)
    width, height = (max(getattr(s.layers[bg], n) for bg in (FRONT, GROUND)) for n in ("width", "height"))
    cache, out = {}, bytearray()
    for y in range(height):
        row = []
        for x in range(width):
            key = tuple((bg, layer.cells[y * layer.width + x] if x < layer.width and y < layer.height else 0) for bg, layer in s.layers.items())
            if key not in cache:
                pixels = b"".join(bytes(mapcolours.rgb(w)) for w in s.words_of({bg: b"".join(s.painters[bg].cell(n)) for bg, n in key}))
                cache[key] = [pixels[i:i + 48] for i in range(0, 768, 48)]
            row.append(cache[key])
        for line in range(16):
            out += b"".join(c[line] for c in row)
    return 16 * width, 16 * height, bytes(out)


def screen(s, places, width=256, height=224):
    """The words of the colours of a screen of a Scene. places: {background: (x, y)}, the point of each layer in the upper left corner."""
    found = {}
    for bg, layer in s.layers.items():
        left, top = places[bg]
        out = bytearray()
        for y in range(top, top + height):
            line, row = bytearray(), y >> 4
            for column in range(left >> 4, (left + width - 1 >> 4) + 1):
                if s.around[bg]:
                    n = layer.cells[row % layer.height * layer.width + column % layer.width]
                else:
                    n = layer.cells[row * layer.width + column] if 0 <= row < layer.height and 0 <= column < layer.width else 0
                line += s.painters[bg].cell(n)[y & 15]
            out += line[left & 15:(left & 15) + width]
        found[bg] = bytes(out)
    return s.words_of(found)


def walk_scales(block):
    """The number that each two lines of the walk on a world map have for M7A and M7D, from the block EC:D000 (World_BuildWalkTables, CA:958C)."""
    line, place, out = 0x1300, 0x26, []
    for _ in range(0x71):
        line += 0xE0
        out.append(int.from_bytes(block[0x2400 + place:0x2402 + place], "little"))
        place = (line >> 8) * 2
    return out[::-1]


HAZE = 0x420C90                         # 128 colours


def haze_colours(full, haze, square):
    """The 256 colours of a world map while the party stands on this square: near 64,240 the land goes over to the haze in 16 steps (World_MakeFade, CA:7C04; World_RunParty, CA:8250)."""
    across, down = (abs((v & 255) - 128) for v in (square[0] + 64, square[1] - 112))
    far = max(across, down) + min(across, down) // 4
    if far >= 32:
        return [0] * 16 + list(full) + [0] * 112
    step, out = 15 - max(0, far - 16), []
    for a, b in zip(full, haze):
        if step == 15:
            out.append(b)
            continue
        c = 0
        for mask, up in ((0x001F, 8), (0x03E0, 0), (0x7C00, 0)):
            x, y = (a & mask) << up, (b & mask) << up
            c |= (x - step * (x - y >> 4)) >> up & mask
        out.append(c)
    return [out[100 - 16]] + [0] * 15 + out + [0] * 112


def world_screen(world, i, words, scales, square, moved, middle, water):
    """The screen of world map i on foot, a list of 224 lines of 256 colours, 15 bits. words: the colours; square: that of the party; moved: pixels since that square; middle: M7X, M7Y;
    water: number of the picture of the tiles 240 to 255. The numbers are cut off as the PPU does it."""
    cells, out, (cx, cy) = world.cells[i], [], middle
    left, top = square[0] * 16 + 8 + moved[0] - cx, square[1] * 16 + 8 + moved[1] - cy
    for y in range(1, 225):
        a = scales[(y - 1) // 2]
        down, row = (((cy << 8) + (a * -112 & ~63) + (a * y & ~63)) >> 8) + top, []
        start = (cx << 8) + (a * -128 & ~63)
        for x in range(256):
            right = (start + a * x >> 8) + left
            tile = world.metatiles[cells[(down >> 4 & 255) * 256 + (right >> 4 & 255)]][(down >> 3 & 1) * 2 + (right >> 3 & 1)]
            at = (down & 7) * 8 + (right & 7)
            value = world.water[(water * 16 + tile - 240) * 64 + at] if tile >= 240 else world.tiles[tile * 64 + at]
            row.append(words[value] if value else 0)
        out.append(row)
    return out


# ---- pictures for Tiled -------------------------------------------------------------------------------------------------------------------------------
def tsx(name, title, kinds=None):
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<tileset version="1.10" name="%s" tilewidth="16" tileheight="16" tilecount="256" columns="%d">' % (title, SHEET),
           ' <image source="%s.png" trans="FF00FF" width="%d" height="%d"/>' % (name, 16 * SHEET, 16 * SIDE // SHEET)]
    for i, k in enumerate(kinds or ()):
        if k:
            out.append(' <tile id="%d">\n  <properties>\n   <property name="kind" type="int" value="%d"/>\n  </properties>\n </tile>' % (i, k))
    return "\n".join(out) + "\n</tileset>\n"


def sheet(painter, words, path):
    """The metatiles of a set, 16 in a row, with the colours of a map. Index 128: clear."""
    lines = []
    for y in range(0, SIDE, SHEET):
        cells = [painter.cell(i) for i in range(y, y + SHEET)]
        lines += [b"".join(c[line] for c in cells) for line in range(16)]
    pixels = b"".join(lines).translate(bytes((i & 127) or 128 for i in range(256)))
    png.write(path, 16 * SHEET, 16 * SIDE // SHEET, pixels, [mapcolours.rgb(w) for w in words] + [(255, 0, 255)])


def sheets(t, folder):
    """Write the sheets, and return for each map {"front": name of its TSX file ...}. Maps with the same tiles, metatiles and colours have the same ones."""
    from mapbase import write
    seen, out = {}, {}
    for m, x in enumerate(t.maps):
        if isinstance(x, int):
            out[m] = out[x]
            continue
        v, (near, third), scene = x.values, scene_key(t, m), None
        out[m] = {}
        for label, bg, key in (("front", FRONT, (near, v["metatilesFront"])), ("ground", GROUND, (near, v["metatilesGround"])), ("third", THIRD, (third, v.get("metatilesThird")))):
            if key[1] is None:
                continue
            if (label, key) not in seen:
                name = seen[label, key] = "%s_%03d" % (label, m)
                scene = scene or Scene(t, m)
                sheet(scene.painters[bg], scene.words, os.path.join(folder, name + ".png"))
                write(os.path.join(folder, name + ".tsx"), tsx(name, "%s %s" % (label, key[1]), t.kinds[key[1]] if label == "ground" else None))
            out[m][label] = seen[label, key]
    if t.world:
        world_sheets(t, folder)
    return out


def world_sheets(t, folder):
    from mapbase import write
    w = t.world
    p = Painter([], {}, 0)
    for n, four in enumerate(w.metatiles):
        a, b, c, d = ([w.tiles[64 * i + 8 * y:64 * i + 8 * y + 8] for y in range(8)] for i in four)
        p.cache[n] = [x + y for x, y in zip(a, b)] + [x + y for x, y in zip(c, d)]
    for i, address in enumerate(w.colours):
        name = "world_%d" % (mapworld.FIRST + i)
        lines = [b"".join(p.cache[n][line] for n in range(y, y + SHEET)) for y in range(0, SIDE, SHEET) for line in range(16)]
        png.write(os.path.join(folder, name + ".png"), 256, 256, b"".join(lines), mapworld.palette(t.colours, address))
        write(os.path.join(folder, name + ".tsx"), tsx(name, name, w.kinds))


def picture_file(t, m, folder):
    """A picture of a map whose cells are in the file of another one."""
    name = "map_%03d" % m
    width, height, data = picture(t, m)
    write_rgb(os.path.join(folder, name + ".png"), width, height, data)
    return name, width, height


def write_rgb(path, width, height, data):
    """A PNG without a palette: a sum of two screens can have more than 256 colours."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    raw = b"".join(b"\0" + data[y:y + 3 * width] for y in range(0, len(data), 3 * width))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
