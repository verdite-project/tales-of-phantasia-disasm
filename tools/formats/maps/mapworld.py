"""The four world maps, numbers 1024 to 1027 (docs/formats/maps.md):

    world_1024.tmx      256 x 256 metatiles of 16 x 16 pixels
    metatiles.txt       a line for each of the 256 metatiles: its four tiles and the kind of the ground. All four worlds use them
    tiles.png           256 tiles of 256 colours (mode 7); an index of the PNG is the number of the colour
    water.png           eight pictures of tiles 240 to 255, one in each row, which follow each other every eight frames
    battles.txt         which enemies wait where: a number for each square of 16 x 16 metatiles of the first three worlds, and what it means"""
import os
import re

import mapbase as B
import mapcolours
import maptmx
import textfile
from mapbase import At, MapError, number
from snesdis.codec import png
from snesdis.c816 import to_off

FIRST, COUNT, RECORDS, STEP = 1024, 4, 0xCB0000, 24
TILES, WATER, KINDS, METATILES, BATTLES = 0xEDC006, 0xEEA995, 0xEF370C, 0xEF1800, 0xCB20B5
BLOCKS = (TILES, WATER, KINDS)
SIDE, WORLDS_WITH_BATTLES, SQUARES = 256, 3, 16
BATTLES_SIZE = 0x4B0
LISTS = 20                              # of enemies; CA:883B has the address of the first
LISTS_AT = 3 * 256 + 2 * (LISTS + 1)
ENTRY = 5                               # kind of the ground, picture, two bytes for the enemies, steps
PICTURES, SHEET = 8, 16


class World:
    """cells: [bytes, 65,536 each], in the order of their numbers; metatiles: [four tiles]; squares: [256 numbers] of three worlds; zones: [[(kind, picture, enemies, steps)]]."""

    def __init__(self):
        self.cells, self.metatiles, self.kinds, self.tiles, self.water, self.squares, self.zones = [], [], b"", b"", b"", [], []
        self.colours = []


def record(rom, i):
    """{"rows", "colours", "tiles" ...: address} of world i."""
    at = to_off(RECORDS) + STEP * i
    return {n: int.from_bytes(rom[at + k:at + k + 3], "little") for n, k in (("tiles", 2), ("metatiles", 5), ("colours", 8), ("rows", 11), ("water", 14), ("kinds", 17))}


def from_rom(rom):
    import world_rows
    from packing import unpack
    w, rows = World(), {a: d for a, d, _n in world_rows.maps(rom)}
    for i in range(COUNT):
        r = record(rom, i)
        if (r["tiles"], r["metatiles"], r["water"], r["kinds"]) != (TILES, METATILES, WATER, KINDS):
            raise MapError("world %d has tiles of its own" % (FIRST + i))
        w.cells.append(rows[r["rows"]])
    m = rom[to_off(METATILES):to_off(METATILES) + 1024]
    w.metatiles = [tuple(m[i:i + 4]) for i in range(0, 1024, 4)]
    w.tiles, w.water, w.kinds = (unpack(rom, to_off(a))[0] for a in BLOCKS)
    if len(w.kinds) != 256 or len(w.tiles) != 256 * 64 or len(w.water) != PICTURES * SHEET * 64:
        raise MapError("tiles of the world of an unknown size")
    w.squares, w.zones = decode_battles(rom[to_off(BATTLES):to_off(BATTLES) + BATTLES_SIZE])
    w.colours = [record(rom, i)["colours"] for i in range(COUNT)]
    return w


def decode_battles(b):
    grid = SQUARES * SQUARES
    squares = [bytes(b[grid * i:grid * (i + 1)]) for i in range(WORLDS_WITH_BATTLES)]
    at = grid * WORLDS_WITH_BATTLES
    count = max(max(s) for s in squares) + 1
    places = [B.word(b, at + 2 * i) for i in range(count)]
    at += 2 * count
    if places[0] or places[1]:
        raise MapError("the lists of enemies begin elsewhere")
    zones, end = [], 0
    for p in places[1:]:
        if p != end:
            raise MapError("something lies between the lists of enemies")
        zone = []
        while b[at + end] != 0xFF:
            e = b[at + end:at + end + ENTRY]
            zone.append((e[0], e[1], B.word(e, 2), e[4]))
            end += ENTRY
        if b[at + end + 1] != 0xFF:
            raise MapError("a list of enemies without its end")
        end += 2
        zones.append(zone)
    if at + end != len(b):
        raise MapError("%d bytes behind the lists of enemies" % (len(b) - at - end))
    return squares, zones


def encode_battles(w):
    places, body = [0], bytearray()
    for zone in w.zones:
        places.append(len(body))
        for kind, picture, enemies, steps in zone:
            body += bytes((kind, picture)) + enemies.to_bytes(2, "little") + bytes([steps])
        body += b"\xFF\xFF"
    out = b"".join(w.squares) + b"".join(p.to_bytes(2, "little") for p in places) + bytes(body)
    if len(out) > BATTLES_SIZE:
        raise MapError("world/battles.txt: the lists need %d bytes too many; %d lines of kinds of ground have room" % (len(out) - BATTLES_SIZE, (BATTLES_SIZE - LISTS_AT - 2 * LISTS) // ENTRY))
    return out + b"\xFF" * (BATTLES_SIZE - len(out))


# ---- files --------------------------------------------------------------------------------------------------------------------------------------------
def tmx(cells, sheet):
    rows = (",".join(str(c + 1) for c in cells[y:y + SIDE]) for y in range(0, len(cells), SIDE))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<map version="1.10" orientation="orthogonal" renderorder="right-down" width="256" height="256" tilewidth="16" tileheight="16" '
            'infinite="0" nextlayerid="2" nextobjectid="1">\n <tileset firstgid="1" source="../look/%s.tsx"/>\n <layer id="1" name="world" width="256" height="256">\n'
            '  <data encoding="csv">\n%s\n</data>\n </layer>\n</map>\n') % (sheet, ",\n".join(rows))


def read_tmx(path):
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(textfile.read(path, MapError).encode("utf-8"))
    except ET.ParseError as e:
        raise MapError("%s: no TMX file: %s" % (path, e)) from None
    with At(path):
        layers = list(root.iter("layer"))
        if root.tag != "map" or root.get("infinite", "0") != "0" or len(layers) != 1 or layers[0].get("name") != "world":
            raise MapError("no map of fixed size with the one layer world")
        if [n.get(k) for n in (root, layers[0]) for k in ("width", "height")] != ["256"] * 4:
            raise MapError("a world map has 256 x 256 cells")
        first = number(root.find("tileset").get("firstgid"), 1 << 20, "firstgid", 1) if root.find("tileset") is not None else 1
        out = bytearray()
        for i, v in enumerate(maptmx._numbers(layers[0], "world", SIDE * SIDE)):
            if v and not first <= v < first + 256:
                raise MapError("column %d, row %d: %d is no metatile (%d to %d; they cannot be turned over)" % (i % SIDE, i // SIDE, v, first, first + 255))
            out.append(v - first if v else 0)
    return bytes(out)


def palette(colours, address):
    """256 colours: 16 to 143 are those of the world."""
    return [(0, 0, 0)] * 16 + [mapcolours.rgb(c) for c in mapcolours.at(colours, address, 128)] + [(0, 0, 0)] * 112


def _picture(data, columns):
    out = bytearray(len(data))
    for t in range(len(data) // 64):
        at = (t // columns * columns * 8 + t % columns) * 8
        for y in range(8):
            out[at + y * columns * 8:at + y * columns * 8 + 8] = data[64 * t + 8 * y:64 * t + 8 * y + 8]
    return bytes(out)


def _tiles(path, width, height):
    try:
        w, h, pixels, _colours, _ = png.read(path)
    except FileNotFoundError:
        raise MapError("%s is missing" % path) from None
    except OSError as e:
        raise MapError("%s cannot be read: %s" % (path, e.strerror)) from None
    except ValueError as e:
        raise MapError(str(e) if path in str(e) else "%s: %s" % (path, e)) from None
    if (w, h) != (width, height):
        raise MapError("%s: %d x %d pixels, not %d x %d" % (path, w, h, width, height))
    out, columns = bytearray(), width // 8
    for t in range(width * height // 64):
        at = t // columns * width * 8 + t % columns * 8
        out += b"".join(pixels[at + y * width:at + y * width + 8] for y in range(8))
    return bytes(out)


def write_tree(w, top, colours):
    os.makedirs(top, exist_ok=True)
    for i, cells in enumerate(w.cells):
        B.write(os.path.join(top, "world_%d.tmx" % (FIRST + i)), tmx(cells, "world_%d" % (FIRST + i)))
    near = palette(colours, w.colours[0])
    png.write(os.path.join(top, "tiles.png"), 8 * SHEET, 8 * 256 // SHEET, _picture(w.tiles, SHEET), near)
    png.write(os.path.join(top, "water.png"), 8 * SHEET, 8 * PICTURES, _picture(w.water, SHEET), near)
    B.write(os.path.join(top, "metatiles.txt"), "# The metatiles of the worlds (docs/formats/maps.md): number: tiles of the upper left, upper right, lower left, lower right quarter, kind of the ground.\n" +
            "".join("%03d: %3d %3d %3d %3d  %d\n" % (i, *four, w.kinds[i]) for i, four in enumerate(w.metatiles)))
    out = ["# Enemies of the worlds (docs/formats/maps.md): a number for each square of 16 x 16 metatiles, 0 for none, and the lists the numbers stand for.",
           "# A list has for each kind of ground: kind ground=picture behind the fight, enemies=set of groups + 256 x the least steps to a fight, steps (which the game does not read)."]
    for i, s in enumerate(w.squares):
        out.append("world %d" % (FIRST + i))
        out += [" ".join("%2d" % v for v in s[k:k + SQUARES]) for k in range(0, len(s), SQUARES)]
    for i, zone in enumerate(w.zones):
        out.append("list %d" % (i + 1))
        out += [" kind=%d ground=%d enemies=%d steps=%d" % e for e in zone]
    B.write(os.path.join(top, "battles.txt"), "\n".join(out) + "\n")


def read_tree(top):
    w = World()
    w.cells = [read_tmx(os.path.join(top, "world_%d.tmx" % (FIRST + i))) for i in range(COUNT)]
    w.tiles = _tiles(os.path.join(top, "tiles.png"), 8 * SHEET, 128)
    w.water = _tiles(os.path.join(top, "water.png"), 8 * SHEET, 8 * PICTURES)
    path, kinds = os.path.join(top, "metatiles.txt"), bytearray()
    for n, line in B.lines(path):
        with At(path, n):
            m = re.fullmatch(r"(\d{3}): +(\d+) +(\d+) +(\d+) +(\d+) +(\d+)", line)
            if not m or int(m[1]) != len(w.metatiles):
                raise MapError("here must stand %03d: four tiles and the kind of the ground" % len(w.metatiles))
            w.metatiles.append(tuple(number(v, 255, "tile") for v in m.groups()[1:5]))
            kinds.append(number(m[6], 255, "kind of the ground"))
    if len(kinds) != 256:
        raise MapError("%s: %d metatiles, not 256" % (path, len(kinds)))
    w.kinds = bytes(kinds)
    path, grid, zone = os.path.join(top, "battles.txt"), None, None
    for n, line in B.lines(path):
        with At(path, n):
            m = re.fullmatch(r"world (\d+)", line)
            if m:
                if int(m[1]) != FIRST + len(w.squares) or zone is not None:
                    raise MapError("here must stand world %d" % (FIRST + len(w.squares)))
                grid = bytearray()
                w.squares.append(grid)
                continue
            m = re.fullmatch(r"list (\d+)", line)
            if m:
                if int(m[1]) != len(w.zones) + 1:
                    raise MapError("here must stand list %d" % (len(w.zones) + 1))
                zone = []
                w.zones.append(zone)
                continue
            m = re.fullmatch(r"kind=(\d+) ground=(\d+) enemies=(\d+) steps=(\d+)", line)
            if m and zone is not None:
                zone.append((number(m[1], 254, "kind"), number(m[2], B.GROUNDS - 1, "ground"), number(m[3], 0xFFFF, "enemies"), number(m[4], 255, "steps")))
                if zone[-1][2] % 256 >= B.ENEMIES:
                    raise MapError("enemies: there are the sets 0 to %d, not %d" % (B.ENEMIES - 1, zone[-1][2] % 256))
                if len(zone) > 8:
                    raise MapError("the game looks at 8 kinds of ground only")
            elif grid is not None and zone is None:
                grid += bytes(number(v, 255, "square") for v in line.split())
            else:
                raise MapError("%r has no meaning here" % line)
    with At(path):
        if [len(s) for s in w.squares] != [SQUARES * SQUARES] * WORLDS_WITH_BATTLES:
            raise MapError("want %d worlds of %d squares" % (WORLDS_WITH_BATTLES, SQUARES * SQUARES))
        w.squares = [bytes(s) for s in w.squares]
        if len(w.zones) != LISTS:
            raise MapError("there must be %d lists, not %d: the program knows where the first one is" % (LISTS, len(w.zones)))
        if max(max(s) for s in w.squares) > len(w.zones):
            raise MapError("a square has a number without a list")
    return w


# ---- the ROM ------------------------------------------------------------------------------------------------------------------------------------------
def blocks(w):
    return {TILES: w.tiles, WATER: w.water, KINDS: w.kinds}


def rows(w, rom):
    """{address of the rows: 65,536 cells}, for the codec of the packed blocks, which writes them (world_rows.py)."""
    return {record(rom, i)["rows"]: w.cells[i] for i in range(COUNT)}


def ranges(rom):
    out = [(METATILES, "world_metatiles", 1024, "World_Metatiles"), (BATTLES, "world_battles", BATTLES_SIZE, "World_BattleSquares")]
    return [(a, name, bytes(rom[to_off(a):to_off(a) + n]), label) for a, name, n, label in out]


def built(w):
    return {"world_metatiles": b"".join(map(bytes, w.metatiles)), "world_battles": encode_battles(w)}
