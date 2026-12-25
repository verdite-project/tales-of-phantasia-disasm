"""The tree assets/maps/ (it holds the game's content and is not tracked), from the ROM and back (docs/formats/maps.md):

    map/002.tmx ...             a map: its cells, and its record as properties
    metatiles/ground_01.txt     sets of metatiles; front_N, third_N
    tiles/low_01.png ...        tiles; high_N, third_N, moving_N
    palettes/colours_42.txt     the colours, and where each palette begins; colours_da.txt
    changes.txt                 cells that change while the game goes on
    directory.txt               the order of the records
    world/                      the world maps (mapworld.py)
    look/                       pictures for Tiled, made from the rest. Nothing reads them back
"""
import os
import re

import mapbase as B
import mapchanges
import mapcolours
import mapmeta
import maprecord
import maptiles
import maptmx
import mapworld
import packed_list
import textfile
from mapbase import At, MapError
from snesdis import profile
from snesdis.c816 import to_off

TILES = (("MapTiles", "4", 512), ("MapTilesUpper", "4", 1024), ("MapThirdTiles", "2", 512), ("MapMovingTiles", "4", 96))
METATILES = ("MapMetatiles", "MapMetatilesUpper", "MapThirdMetatiles")
# colours 0 to 15 while a map is shown: those of the texts, DA:4940 (C6:6E75). The third layer can use them
TEXT_COLOURS = 0xDA4940
# colours 8 to 15, constants of the program (Map_LoadCommon); colour 0 is black
FIXED_COLOURS = [0x0000, 0xFFFF, 0x0000, 0xFFFF, 0x0000, 0x77FA, 0x04A0, 0x77FA]


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "maps")


class Tree:
    """Everything decoded.
        maps        [Map]; a map that has the record of another one is that number
        order       [number of a map or ("zeros", n)], how the records lie in the directory
        layouts     {"layout_001": Layout}; third_layout_N
        metatiles   {name: [(four words)]};  kinds {"ground_01": bytes}
        tiles       {name: bytes};  colours {"colours_42": bytes}
        slots, lists    the changes;  world: mapworld.World"""

    def __init__(self, names):
        self.names = names
        self.maps, self.order, self.layouts, self.metatiles, self.kinds, self.tiles, self.colours = [], [], {}, {}, {}, {}, {}
        self.slots, self.lists, self.world = [], [], None

    def map(self, m):
        x = self.maps[m]
        return self.maps[x] if isinstance(x, int) else x

    def layers(self, m):
        """The layers front, ground and third of map m; None for a third one that is not shown."""
        v = self.map(m).values
        front, ground, *more = self.layouts[v["layout"]].layers
        third = self.layouts[v["thirdLayout"]].layers[0] if "thirdLayout" in v else more[0] if more else None
        return front, ground, third if "tilesThird" in v else None

    def widths(self, m):
        if m >= len(self.maps):
            raise MapError("there is no map %d" % m)
        v = self.map(m).values
        layers = self.layouts[v["layout"]].layers
        third = self.layouts[v["thirdLayout"]].layers[0].width if "thirdLayout" in v else layers[2].width if len(layers) > 2 else 0
        return layers[0].width, layers[1].width, third

    def words(self, m):
        """The 128 colours of the backgrounds of map m as words."""
        a = self.names.find("colours", self.map(m).values["colours"])
        return [0] + mapcolours.at(self.colours, TEXT_COLOURS, 8)[1:] + FIXED_COLOURS + mapcolours.at(self.colours, a, 112)


def from_rom(rom):
    names = B.Names(rom)
    t = Tree(names)
    d = names.directory
    first = {}
    for m, start in enumerate(d.starts):
        if start in first:
            t.maps.append(first[start])
            continue
        first[start] = m
        values, _end = maprecord.decode(names, start)
        t.maps.append(maptmx.Map(values))
    at = d.base
    for start in sorted(first):
        if start > at:
            t.order.append(("zeros", start - at))
        t.order.append(first[start])
        at = maprecord.decode(names, start)[1]
    for kind in ("MapLayout", "MapThirdLayout"):
        for name, a in names.all(kind):
            t.layouts[name] = maptmx.Layout.decode(names.data(a))
    for kind in METATILES:
        for name, a in names.all(kind):
            t.metatiles[name] = mapmeta.decode(names.data(a))
    for name, _a in names.all("MapMetatilesUpper"):
        t.kinds[name] = names.data(maprecord.kinds_of(names, name))
    for kind, _form, _most in TILES:
        for name, a in names.all(kind):
            t.tiles[name] = names.data(a)
    t.colours = mapcolours.from_rom(rom)
    t.slots, t.lists = mapchanges.decode(mapchanges.from_rom(rom))
    t.world = mapworld.from_rom(rom)
    return t


def owners(t):
    """{name of a layout: number of the map whose file has it}"""
    out = {}
    for m, x in enumerate(t.maps):
        if not isinstance(x, int):
            for key in ("layout", "thirdLayout"):
                if key in x.values:
                    out.setdefault(x.values[key], m)
    return out


def write(t, top, look=True):
    """look: with the pictures for Tiled; without them the files name pictures that are not there."""
    import maprender
    for folder in ("map", "metatiles", "tiles", "palettes", "look", "world"):
        os.makedirs(os.path.join(top, folder), exist_ok=True)
    for name, start, _size in mapcolours.AREAS:
        B.write(os.path.join(top, "palettes", name + ".txt"), mapcolours.show(t.names, t.colours[name], start))
    for kind in METATILES:
        for name, _a in t.names.all(kind):
            B.write(os.path.join(top, "metatiles", name + ".txt"), mapmeta.show(t.metatiles[name], t.kinds.get(name)))
    write_tiles(t, top)
    B.write(os.path.join(top, "changes.txt"), mapchanges.show(t.slots, t.lists, t.widths))
    B.write(os.path.join(top, "directory.txt"), show_order(t))
    owner = owners(t)
    sheets = maprender.sheets(t, os.path.join(top, "look")) if look else {}
    for m, x in enumerate(t.maps):
        if isinstance(x, int):
            continue
        v, picture = dict(x.values), None
        layout, own = v.pop("layout"), v.pop("thirdLayout", None)
        shown = maptmx.Map(v)
        if owner[layout] == m:
            shown.layout = t.layouts[layout]
        else:
            v["cellsOf"] = "%03d" % owner[layout]
            picture = maprender.picture_file(t, m, os.path.join(top, "look")) if look else ("map_%03d" % m, 256, 256)
        if own:
            if owner[own] == m:
                shown.own = t.layouts[own]
            else:
                v["thirdCellsOf"] = "%03d" % owner[own]
        maptmx.save(os.path.join(top, "map", "%03d.tmx" % m), shown, sheets.get(m, {}), picture)
    mapworld.write_tree(t.world, os.path.join(top, "world"), t.colours)


def pictures(t, folder):
    """The pictures of the maps whose cells are in the file of another one."""
    import maprender
    owner = owners(t)
    for m, x in enumerate(t.maps):
        if not isinstance(x, int) and owner[x.values["layout"]] != m:
            maprender.picture_file(t, m, folder)


def write_tiles(t, top):
    """Each set in the colours of the first map that uses it."""
    sets, first = {}, {}
    for m in range(len(t.maps)):
        v = t.map(m).values
        near = [(t.metatiles[v["metatilesFront"]], 0), (t.metatiles[v["metatilesGround"]], maptiles.GROUND_BASE)]
        used = [(v["tilesLow"], near, 0), (v["tilesHigh"], near, 512)]
        for n in range(1, 5):
            name, *rest = v.get("moving%d" % n, "-").split()
            if name != "-":
                place = dict(r.split("=") for r in rest)
                used.append((name, near, int(place["to"][1:], 16) // 16))
                first.setdefault((name, "width"), int(place["bytes"]))
        if "tilesThird" in v:
            used.append((v["tilesThird"], [(t.metatiles[v["metatilesThird"]], 0)], (int(v["thirdTo"][1:], 16) - 0x4000) // 8))
        for name, metatiles, place in used:
            first.setdefault(name, (m, place))
            sets.setdefault(name, {}).update((id(s), (s, base)) for s, base in metatiles)
    for name, data in t.tiles.items():
        m, place = first[name]
        third = name.startswith("third")
        rows = {tile - place: p for tile, p in maptiles.most_used(sets[name].values()).items() if tile >= place}
        columns = maptiles.COLUMNS
        if name.startswith("moving"):       # a picture in each row, and its tiles by the palette of the place where they are shown
            size = first[name, "width"]
            if not size % 32 and size <= 32 * 32:
                columns = size // 32
            rows = {i: rows.get(i % max(1, size // 32), 0) for i in range(len(data) // 32)}
        maptiles.save(os.path.join(top, "tiles", name + ".png"), "2" if third else "4", data, [mapcolours.rgb(w) for w in t.words(m)] + [(255, 0, 255)] * 128, rows, columns)


def show_order(t):
    out = ["# The order of the records in the directory of the maps (docs/formats/maps.md). 543=542: map 543 has the record of map 542. +12: so many bytes that are 0."]
    rows = ["+%d" % x[1] if isinstance(x, tuple) else "%03d" % x for x in t.order] + ["%03d=%03d" % (m, x) for m, x in enumerate(t.maps) if isinstance(x, int)]
    out += [" ".join(rows[i:i + 20]) for i in range(0, len(rows), 20)]
    return "\n".join(out) + "\n"


def read_order(path):
    order, same = [], {}
    for n, line in B.lines(path):
        with At(path, n):
            for item in line.split():
                if re.fullmatch(r"\+\d+", item):
                    order.append(("zeros", int(item)))
                elif re.fullmatch(r"\d{3}=\d{3}", item):
                    same[int(item[:3])] = int(item[4:])
                elif re.fullmatch(r"\d{3}", item):
                    order.append(int(item))
                else:
                    raise MapError("%r: want the number of a map with three digits, 543=542 or +12" % item)
    maps = [x for x in order if isinstance(x, int)] + list(same)
    with At(path):
        if not maps:
            raise MapError("no map stands here; each of the %d maps must be there once" % B.MAPS)
        if sorted(maps) != list(range(B.MAPS)):
            wrong = next((m for m in range(B.MAPS) if maps.count(m) != 1), max(maps))
            raise MapError("map %d is there %d times; each of the %d maps must be there once" % (wrong, maps.count(wrong), B.MAPS))
        for m, x in same.items():
            if x in same or not x < B.MAPS:
                raise MapError("map %d has no record of its own" % x)
    return order, same


def read(top, rom):
    names = B.Names(rom)
    t = Tree(names)
    textfile.only(os.path.join(top, "palettes"), [name + ".txt" for name, _start, _size in mapcolours.AREAS], ".txt", MapError, "list of colours")
    textfile.only(os.path.join(top, "metatiles"), [name + ".txt" for kind in METATILES for name, _a in names.all(kind)], ".txt", MapError, "set of metatiles")
    textfile.only(os.path.join(top, "tiles"), [name + ".png" for kind, _form, _most in TILES for name, _a in names.all(kind)], ".png", MapError, "set of tiles")
    for name, start, size in mapcolours.AREAS:
        t.colours[name] = mapcolours.parse(names, os.path.join(top, "palettes", name + ".txt"), start, size)
    for kind in METATILES:
        for name, _a in names.all(kind):
            tiles, kinds = mapmeta.load(os.path.join(top, "metatiles", name + ".txt"), kind == "MapMetatilesUpper")
            t.metatiles[name] = tiles
            if kinds is not None:
                t.kinds[name] = kinds
    for kind, form, most in TILES:
        for name, _a in names.all(kind):
            t.tiles[name] = maptiles.load(os.path.join(top, "tiles", name + ".png"), form, most)
    t.order, same = read_order(os.path.join(top, "directory.txt"))
    layout_of, blocks = {}, {}
    for m in range(B.MAPS):         # which map has the cells of which block is that of the ROM
        d = names.directory
        v = maprecord.decode(names, d.starts[m])[0]
        layout_of[m] = v["layout"], v.get("thirdLayout")
    owner = {}
    for m, pair in sorted(layout_of.items()):
        for name in pair:
            if name and m not in same:
                owner.setdefault(name, m)
    textfile.only(os.path.join(top, "map"), ["%03d.tmx" % m for m in range(B.MAPS) if m not in same], ".tmx", MapError, "map with a file")
    files = [None if m in same else maptmx.load(os.path.join(top, "map", "%03d.tmx" % m)) for m in range(B.MAPS)]
    for m, x in enumerate(files):
        if x is None:
            t.maps.append(same[m])
            continue
        with At(os.path.join(top, "map", "%03d.tmx" % m)):
            for key, name, has, k in (("cellsOf", "layout", x.layout, 0), ("thirdCellsOf", "thirdLayout", x.own, 1)):
                other = x.values.pop(key, None)
                if has:
                    if other is not None:
                        raise MapError("property %s, but the cells are here" % key)
                    block = layout_of[m][k]
                    if owner.get(block) != m:
                        raise MapError("this file cannot have cells; property %s names the map that has them" % key)
                    x.values[name], t.layouts[block] = block, has
                elif other is not None:
                    n = B.number(other.lstrip("0") or "0", B.MAPS - 1, "property %s" % key)
                    block = layout_of[n][k]
                    if owner.get(block) != n:
                        raise MapError("property %s: map %d has no cells in its file" % (key, n))
                    x.values[name] = block
                elif name == "layout":
                    raise MapError("no layers, and no property cellsOf")
        t.maps.append(x)
    for name in owner:
        if name not in t.layouts:
            raise MapError("%s: its cells are missing" % os.path.join(top, "map", "%03d.tmx" % owner[name]))
    for m, x in enumerate(t.maps):
        if not isinstance(x, int):
            with At(os.path.join(top, "map", "%03d.tmx" % m)):
                check(t, m)
    t.slots, t.lists = mapchanges.load(os.path.join(top, "changes.txt"), t.widths)
    t.world = mapworld.read_tree(os.path.join(top, "world"))
    return t


def check(t, m):
    """That the parts of a map go together."""
    v = t.maps[m].values
    maprecord.encode(t.names, v)
    front, ground, third = t.layers(m)
    if "tilesThird" in v and third is None:
        raise MapError("a third layer without cells")
    for n in range(1, maprecord.SETS + 1):
        name, *rest = v.get("moving%d" % n, "-").split()
        given = dict(r.partition("=")[::2] for r in rest)
        if name != "-" and int(given["bytes"]) * int(given["pictures"]) > len(t.tiles[name]):
            raise MapError("property moving%d: %s pictures of %s bytes, but %s has only %d bytes" % (n, given["pictures"], given["bytes"], name, len(t.tiles[name])))
    for label, layer, name in (("front", front, v["metatilesFront"]), ("ground", ground, v["metatilesGround"]), ("third", third, v.get("metatilesThird"))):
        if layer and max(layer.cells) >= len(t.metatiles[name]):
            i = layer.cells.index(max(layer.cells))
            raise MapError("layer %s, column %d, row %d: metatile %d, but the set %s ends with %d" % (
                label, i % layer.width, i // layer.width, layer.cells[i], name, len(t.metatiles[name]) - 1))
    all_layers = t.layouts[v["layout"]].layers
    size = sum(x.width * x.height + 8 for x in all_layers[:2]) + (third.width * third.height + 8 if third else 0)
    if size > maptmx.MOST_BYTES:
        raise MapError("all layers together need %d bytes; there is room for %d" % (size, maptmx.MOST_BYTES))


def directory(t):
    """The block EF:3800."""
    starts, records = {}, bytearray()
    base = 2 + 2 * B.MAPS
    for x in t.order:
        if isinstance(x, tuple):
            records += bytes(x[1])
            continue
        starts[x] = len(records)
        records += maprecord.encode(t.names, t.maps[x].values)
    room = B.map_directory.SIZE - base
    if len(records) > room:
        raise MapError("the records of the maps need %d bytes; there is room for %d" % (len(records), room))
    for m, x in enumerate(t.maps):
        if isinstance(x, int):
            starts[m] = starts[x]
    return b"".join(v.to_bytes(2, "little") for v in [base] + [starts[m] for m in range(B.MAPS)]) + bytes(records) + bytes(room - len(records))


def blocks(t, rom):
    """{number of a packed block: its bytes}"""
    number = {b.address: b.number for b in packed_list.blocks(rom)}
    out = {number[B.map_directory.ADDRESS]: directory(t)}
    for kind in ("MapLayout", "MapThirdLayout"):
        for name, a in t.names.all(kind):
            out[number[a]] = t.layouts[name].encode()
    for kind in METATILES:
        for name, a in t.names.all(kind):
            out[number[a]] = mapmeta.encode(t.metatiles[name])
    for name, _a in t.names.all("MapMetatilesUpper"):
        out[number[maprecord.kinds_of(t.names, name)]] = t.kinds[name]
    for kind, _form, _most in TILES:
        for name, a in t.names.all(kind):
            out[number[a]] = t.tiles[name]
    out.update((number[a], data) for a, data in mapworld.blocks(t.world).items())
    return out


def rom_blocks(rom):
    """The same from the ROM, without decoding anything."""
    names, number = B.Names(rom), {b.address: b.number for b in packed_list.blocks(rom)}
    addresses = {a for (kind, _n), a in names.address.items() if kind not in B.map_directory.RAW} | {B.map_directory.ADDRESS} | set(mapworld.BLOCKS)
    return {number[a]: names.data(a) for a in addresses}


def ranges(rom):
    """[(address, name of the built file, bytes of the ROM, label)] of what is not packed."""
    out = [(a, name, bytes(rom[to_off(a):to_off(a) + n]), label) for (name, a, n), label in zip(mapcolours.AREAS, ("Map_Colours", "Map_ColoursDA"))]
    out.append((mapchanges.ADDRESS, "changes", mapchanges.from_rom(rom), "Map_Changes"))
    out += mapworld.ranges(rom)
    return sorted(out, key=lambda r: to_off(r[0]))


def built(t):
    """{name of a built file: its bytes}"""
    out = dict(t.colours)
    out["changes"] = mapchanges.encode(t.slots, t.lists)
    out.update(mapworld.built(t.world))
    return out
