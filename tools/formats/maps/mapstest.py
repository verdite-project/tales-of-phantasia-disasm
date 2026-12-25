"""Tests of the codec of the maps: edits that must be refused, edits that must arrive, and counts of what the maps have (cli.py errors, cli.py stats)."""
import collections
import os
import shutil
import tempfile

import mapbase as B
import mapchanges
import mapcolours
import mapmeta
import maptiles
import maptmx
import maptree as T
import mapworld
from mapbase import MapError
from snesdis.codec import png


def errors(rom):
    """Every edit below damages one file of a fresh tree, reads this file, and wants an error with these words in it."""
    top = tempfile.mkdtemp(prefix="maps-")
    bad, count = [], 0
    try:
        t = T.from_rom(rom)
        T.write(t, top, look=False)
        plain = next(m for m, x in enumerate(t.maps) if not isinstance(x, int) and T.owners(t)[x.values["layout"]] == m and "tilesThird" in x.values and "thirdLayout" not in x.values)
        other = next(m for m, x in enumerate(t.maps) if not isinstance(x, int) and T.owners(t)[x.values["layout"]] != m)
        owned = T.owners(t)

        def path(*names):
            return os.path.join(top, *names)
        tmx, meta, tiles, colours, changes, world = (path("map", "%03d.tmx" % plain), path("metatiles", "ground_01.txt"), path("tiles", "low_01.png"), path("palettes", "colours_42.txt"),
                                                     path("changes.txt"), path("world"))

        def record(m):
            """Read one map file and put its record together, as T.read does it for all."""
            x = maptmx.load(path("map", "%03d.tmx" % m))
            x.values.pop("cellsOf", None)
            x.values.pop("thirdCellsOf", None)
            for key in ("layout", "thirdLayout"):
                if key in t.maps[m].values:
                    x.values[key] = t.maps[m].values[key]
            old, layouts = t.maps[m], dict(t.layouts)
            try:
                t.maps[m] = x
                if x.layout:
                    t.layouts[x.values["layout"]] = x.layout
                T.check(t, m)
                if x.layout:
                    x.layout.encode()
            finally:
                t.maps[m], t.layouts = old, layouts

        def text(file, old, new, read, want, many=1):
            nonlocal count
            with open(file, encoding="utf-8") as f:
                before = f.read()
            if old not in before:
                bad.append("%r is not in %s" % (old, os.path.basename(file)))
                return
            B.write(file, before.replace(old, new, many))
            check("%s: %r for %r" % (os.path.basename(file), new, old), read, want)
            B.write(file, before)

        def check(what, read, want):
            nonlocal count
            count += 1
            try:
                read()
            except MapError as e:
                if want is None or want not in str(e):
                    bad.append("%s: %s" % (what, e))
                return
            if want is not None:
                bad.append("%s: not refused" % what)
        read_map = lambda: record(plain)
        v = t.maps[plain].values

        def prop(name, new, want):
            text(tmx, 'name="%s" value="%s"' % (name, v[name]), 'name="%s" value="%s"' % (name, new), read_map, want)
        prop("script", v["script"], None)
        prop("script", "50", "not in 0 to 49")
        prop("battleGround", "45", "not in 0 to 44")
        prop("enemies", "80", "not in 0 to 79")
        prop("script", "x", "is no number")
        prop("tilesLow", "low_99", "is none of")
        prop("tilesThird", "low_01", "is none of")
        prop("colours", "sprites_001", "is none of")
        prop("spriteColours", "-", "want 7 names")
        prop("flags", "nonsense", "is none of")
        prop("speedFront", "512", "want two numbers")
        text(tmx, 'name="script"', 'name="scripts"', read_map, "property script is missing")
        text(tmx, "<properties>", '<properties>\n  <property name="extra" value="1"/>', read_map, "property extra")
        text(tmx, 'name="ground" width', 'name="floor" width', read_map, "there is no layer floor")
        text(tmx, 'name="front" width', 'name="ground" width', read_map, "is there twice")
        text(tmx, 'infinite="0"', 'infinite="1"', read_map, "fixed size")
        ground = t.layouts[v["layout"]].layers[1]
        row = ",".join(str(c + 257) for c in ground.cells[:ground.width])
        for new, want in ((row + ",300", "cells, not"), (row.replace(row.split(",")[0], "1", 1), "no metatile of this layer"), (row.replace(row.split(",")[0], "2147483905", 1), "turned over"),
                          (row.replace(row.split(",")[0], "512", 1), "ends with"), (row.replace(row.split(",")[0], "0", 1), None)):
            text(tmx, "\n" + row, "\n" + new, read_map, want)
        text(tmx, "</map>", "", read_map, "no TMX file")
        text(path("map", "%03d.tmx" % other), 'name="cellsOf" value="', 'name="cellsOf" value="9', lambda: T.read(top, rom), "property cellsOf")
        text(meta, "001: ", "002: ", lambda: mapmeta.load(meta, True), "here must stand 001:")
        text(meta, "001: ", "001: 1024/0 ", lambda: mapmeta.load(meta, True), "want four tiles")
        with open(meta, encoding="utf-8") as f:
            line = next(x for x in f if x.startswith("000: "))
        text(meta, line, "000: 1024/0 0/0 0/0 0/0 0\n", lambda: mapmeta.load(meta, True), "is no tile")
        text(meta, line, "000: 1/0 0/8 0/0 0/0 0\n", lambda: mapmeta.load(meta, True), "is no tile")
        text(meta, line, "000: 1/0 0/0 0/0 0/0 200\n", lambda: mapmeta.load(meta, True), "not in 0 to 127")
        text(meta, line, "000: 1/0 0/0 0/0 0/0 21\n", lambda: mapmeta.load(meta, True), "no routine for 21 to 30")
        text(meta, line, "000: 1/0 0/0 0/0 0/0 31\n", lambda: mapmeta.load(meta, True), None)
        text(meta, line, "000: 1/0hv! 0/0 0/0 0/0 5\n", lambda: mapmeta.load(meta, True), None)
        area = mapcolours.AREAS[0]
        read_colours = lambda: mapcolours.parse(t.names, colours, area[1], area[2])
        first = mapcolours.show_colour(B.word(t.colours[area[0]], 0))
        text(colours, first, first + " #000000", read_colours, "there must be")
        text(colours, first, "#00000", read_colours, "is no colour")
        text(colours, "[map_01]\n", "", read_colours, "marks of the palettes")
        text(colours, first, "#F8F8F8", read_colours, None)
        read_changes = lambda: mapchanges.load(changes, t.widths)
        text(changes, "change 5: ", "change 6: ", read_changes, "here must stand change 5")
        text(changes, "change 5: ", "change 5: 999", read_changes, "there is no list")
        text(changes, "list 1 map=", "list 1 map=9", read_changes, "there is no map")
        text(changes, "\n ground ", "\n ground 900,0=1 ", read_changes, "column 900")
        text(changes, "\n ground ", "\n ground 0,0=256 ", read_changes, "not in 0 to 255")
        text(changes, "\n ground ", "\n ground 0,0=3+1*4 1,1=5:_:6/2 ", read_changes, None)
        moves = next(m for m, x in enumerate(t.maps) if not isinstance(x, int) and x.values.get("moving1", "-") != "-")
        text(path("map", "%03d.tmx" % moves), " pictures=", " pictures=9", lambda: record(moves), "has only")
        text(path("directory.txt"), " 007 ", " 007 007 ", lambda: T.read_order(path("directory.txt")), "map 7 is there 2 times")
        text(os.path.join(world, "battles.txt"), "list 2", "list 3", lambda: mapworld.read_tree(world), "here must stand list 2")
        text(os.path.join(world, "battles.txt"), "\nlist 20\n", "\n", lambda: mapworld.read_tree(world), "there must be 20 lists")
        text(os.path.join(world, "battles.txt"), "\nlist 2\n", "\n kind=9 ground=1 enemies=1 steps=1\nlist 2\n", lambda: mapworld.built(mapworld.read_tree(world)), "5 bytes too many")
        text(os.path.join(world, "battles.txt"), " enemies=1", " enemies=8", lambda: mapworld.read_tree(world), "there are the sets 0 to 79")
        text(os.path.join(world, "metatiles.txt"), "007: ", "007: 300 0 0 0 0 # ", lambda: mapworld.read_tree(world), "not in 0 to 255")
        text(os.path.join(world, "world_1025.tmx"), 'csv">\n', 'csv">\n1,', lambda: mapworld.read_tree(world), "cells, not")

        def picture(change, want, form="4"):
            width, height, pixels, palette, _ = png.read(tiles)
            width, height, new = change(width, height, bytearray(pixels))
            png.write(tiles, width, height, bytes(new), palette)
            check("low_01.png, %s" % (want or "good"), lambda: maptiles.load(tiles, form, 512), want)
            png.write(tiles, width := 128, len(pixels) // width, pixels, palette)

        def put(at, value):
            def change(w, h, p):
                p[at] = value
                return w, h, p
            return change
        shutil.copy(tiles, path("tiles", "low_1.png"))
        check("tiles/low_1.png beside low_01.png", lambda: T.read(top, rom), "the game has no set of tiles of this name")
        os.remove(path("tiles", "low_1.png"))
        width, height, pixels, _palette, _ = png.read(tiles)
        picture(put(0, (pixels[1] // 16 * 16 + 16) % 128), "colours of several palettes")
        picture(put(0, pixels[1] // 16 * 16 + 15), None)
        picture(lambda w, h, p: (w, h, bytes([200]) * len(p)), "the palettes end with")
        picture(lambda w, h, p: (w, h - 1, p[:w * (h - 1)]), "multiples of 8")
        picture(lambda w, h, p: (w, 2 * h, p + p), "at most 512 tiles")
        picture(lambda w, h, p: (w, h, bytes(b"".join((b"\xff" * 8 if x == 0 and y < 8 else bytes(p[y * w + 8 * x:y * w + 8 * x + 8])) for y in range(h) for x in range(w // 8)))), "behind it is not")
        if any(owned[x.values["layout"]] is None for x in t.maps if not isinstance(x, int)):
            bad.append("a layout without a file")
        now = T.read(top, rom)
        if T.blocks(now, rom) != T.rom_blocks(rom):
            bad.append("the tree is not as before after the tests")
    finally:
        shutil.rmtree(top, ignore_errors=True)
    print("\n".join(bad[:20]))
    print("maps errors: %d edits, %d not as expected" % (count, len(bad)))
    return int(bool(bad))


def stats(t):
    maps = [x for x in t.maps if not isinstance(x, int)]
    flags = collections.Counter(f for x in maps for f in x.values["flags"].split())
    layouts = [b for n, b in t.layouts.items() if n.startswith("layout")]
    print("%d maps with %d records; %d layouts, %d with cells in squares; %d third layouts" % (len(t.maps), len(maps), len(layouts), sum(b.side != 0 for b in layouts), len(t.layouts) - len(layouts)))
    print("maps with a third layer: %d, of them added %d, with cells of its own %d; with moving tiles: %d" % (
        sum("tilesThird" in x.values for x in maps), flags["thirdAdded"], sum("thirdLayout" in x.values for x in maps), flags["movingTiles"]))
    print("flags: " + ", ".join("%s %d" % (n, c) for n, c in sorted(flags.items())))
    print("sets of metatiles: %s" % ", ".join("%s %d with %d" % (k, len(s), sum(map(len, s))) for k in ("front", "ground", "third") for s in [[v for n, v in t.metatiles.items() if n.startswith(k)]]))
    print("tiles: %s" % ", ".join("%s %d sets, %d tiles" % (k, len(s), sum(map(len, s)) // (16 if k == "third" else 32)) for k in ("low", "high", "third", "moving") for s in [[v for n, v in t.tiles.items() if n.startswith(k)]]))
    kinds = collections.Counter(k for v in t.kinds.values() for k in v)
    print("kinds of ground (metatiles that have them): " + ", ".join("%d: %d" % k for k in sorted(kinds.items())))
    cells = collections.Counter(t.kinds[x.values["metatilesGround"]][c] for x in maps for c in t.layouts[x.values["layout"]].layers[1].cells if c < len(t.kinds[x.values["metatilesGround"]]))
    print("cells of the maps: " + ", ".join("%d: %d" % k for k in sorted(cells.items())))
    print("changes: %d numbers, %d with a list; %d lists, %d of them moved copies" % (len(t.slots), sum(s not in (None, 0) for s in t.slots), len(t.lists) - 1, sum(bool(x.base) for x in t.lists[1:])))
    w = t.world
    print("worlds: %d; squares with enemies: %s; %d lists of enemies" % (len(w.cells), " ".join(str(sum(v != 0 for v in s)) for s in w.squares), len(w.zones)))
