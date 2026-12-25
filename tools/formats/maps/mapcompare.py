"""The maps drawn from their files and by the running game, pixel by pixel (docs/map.md).

    python tools/formats/maps/mapcompare.py play OUT --state STATE.mss [--jobs LIST.jsonl ...] [--maps 2 60 ...] [--rom ROM] [--workers 4]
    python tools/formats/maps/mapcompare.py compare OUT [--maps 2 60 ...] [--assets DIR] [--workers 4]

`play` needs the emulator (tools/emu/setup.py) and the action `warp` of tools/game/emu.py. For each job of the
lists that goes to a map the game does so, stands still, and a picture is taken with the sprites switched off
(bit 4 of 7E:13B5, which the game copies to TM). Written are OUT/NNN.png, and OUT/NNN.ram with the work RAM of
the last frames and the colours.

`compare` draws the same screen with maprender.screen() from the files. The point of each layer in the upper left
corner comes from 7E:132E-1338 and 7E:12EF-12FF, the picture that each set of moving tiles shows from 7E:13EB and
every 14 bytes behind it. The 8 columns at each side are black in the game. Compared are the colours as the game
has them, 15 bits. Pixels that differ are counted, and what differs is written as OUT/NNN_diff.png: game, files,
difference.

The world maps on foot are compared too: OUT/world_NNNN_XX_YY. There the sprites cannot be switched off, so the party and the small map in the
corner are left out (HIDDEN).
"""
import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (_ROOT, os.path.join(_ROOT, "tools"), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

FRAMES, EDGE = 330, 8
FIRST, SIZE = 0x12E0, 0x220                             # the part of the work RAM that is kept
# background: cell of the party on it (x, y), what is shown of it (x, y), 24 bits each with 8 behind the point
CELLS = ((0x132E, 0x1330, 0x12EF, 0x12F2), (0x1332, 0x1334, 0x12F5, 0x12F8), (0x1336, 0x1338, 0x12FB, 0x12FE))
MOVING = 0x13EB
WORLD, PERSPECTIVE = 0x400, 0xECD000                    # number of the first world map; the matrix table
HIDDEN = ((116, 88, 140, 120), (182, 146, 248, 222))    # left, top, right, bottom: the party, the small map
NAMES = ("front", "ground", "third")


KINDS = {"colours": "without a different pixel when the colours are those of the running game: a script changed them",
         "scene": "a script or a window stands: persons, texts, another place of the picture",
         "else": "something else", "no picture": "no picture to compare"}


def word(w, a):
    return w[a] | w[a + 1] << 8


def signed(v, bits):
    return v - (1 << bits) if v >> (bits - 1) else v


def play(args):
    n, rom, jobs, out = args
    from snesdis.emu import jobs as J
    from snesdis.emu import mesen
    J.use_rom(rom)
    m = mesen.Mesen(os.path.join(out, "home%d" % n))
    m.load(rom)
    for job in jobs:
        shot, seen = os.path.join(out, job["id"] + ".png").replace("\\", "/"), []
        for old in glob.glob(os.path.join(out, job["id"] + "*.*")):
            os.remove(old)
        scripts = []

        def extra(m, f, w):
            left = FRAMES - f
            if left <= 8:
                m.write(0x7E13B5, w[0x13B5] & ~0x10)
                seen.append(bytes(w[FIRST:FIRST + SIZE]))
            if left == 4:
                scripts.append(m.load_script("shot", 'emu.addEventCallback(function()\n  if done then return end\n  done = true\n  local f = io.open("%s", "wb")\n'
                                             "  f:write(emu.takeScreenshot())\n  f:close()\nend, emu.eventType.endFrame)\n" % shot))
        J.run_job(m, dict(job, frames=FRAMES, profile="none"), on_frame_extra=extra)
        for s in scripts:
            m.remove_script(s)
        with open(shot[:-4] + ".ram", "wb") as f:
            f.write(b"".join(seen) + bytes(m.mem(mesen.MEM_CGRAM)[:512]))
    m.close()


def picture_words(path):
    """The picture of the emulator as words of 15 bits: 256 x 224 of the lines that the game shows."""
    import struct
    import zlib
    with open(path, "rb") as f:
        b = f.read()
    at, data = 8, b""
    while at < len(b):
        n = struct.unpack(">I", b[at:at + 4])[0]
        kind, body = b[at + 4:at + 8], b[at + 8:at + 8 + n]
        if kind == b"IHDR":
            width, height, depth, colour = struct.unpack(">IIBB", body[:10])
        elif kind == b"IDAT":
            data += body
        at += 12 + n
    step = {2: 3, 6: 4}[colour]
    raw, stride, out, before = zlib.decompress(data), width * step, [], bytes(width * step)
    for y in range(height):
        kind, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a, u, c = line[i - step] if i >= step else 0, before[i], before[i - step] if i >= step else 0
            if kind == 1:
                line[i] = line[i] + a & 255
            elif kind == 2:
                line[i] = line[i] + u & 255
            elif kind == 3:
                line[i] = line[i] + (a + u >> 1) & 255
            elif kind == 4:
                p = a + u - c
                line[i] = line[i] + min((a, u, c), key=lambda v: abs(p - v)) & 255
        before = bytes(line)
        out.append([line[i] >> 3 | line[i + 1] >> 3 << 5 | line[i + 2] >> 3 << 10 for i in range(0, stride, step)])
    return width, height, out


def count(mine, game):
    return sum(mine[y * 256 + x] & 0x7FFF != game[y][x] for y in range(224) for x in range(EDGE, 256 - EDGE))


def compare(t, m, out):
    """(map, pixels that differ, note, kind)"""
    import maprender
    from mapcolours import rgb
    shot = os.path.join(out, "%03d.png" % m)
    with open(shot[:-4] + ".ram", "rb") as f:
        ram = f.read()
    ram, own = ram[:-512], [word(ram[-512:], i) for i in range(0, 256, 2)]
    seen = [ram[i:i + SIZE] for i in range(0, len(ram), SIZE)]

    def g(w, a):
        return word(w, a - FIRST)
    state = seen[-3]
    if g(state, 0x1380) != m:
        return m, None, "the game is on map %d" % g(state, 0x1380), "no picture"
    if state[0x142C - FIRST] != 15:
        return m, None, "the picture is dark", "no picture"
    width, height, game = picture_words(shot)
    game = game[(height - 224) // 2:][:224]
    best, tried, around, scenes, coloured = None, set(), [], {}, False
    for w in seen[1:-1]:
        shown = tuple(w[MOVING + 14 * i - FIRST] for i in range(4)) if t.map(m).values.get("moving1") else (0, 0, 0, 0)
        if shown not in scenes:
            scenes[shown] = maprender.Scene(t, m, shown)
        scene = scenes[shown]
        layers = scene.layers
        places = {}
        for bg, (cx, cy, sx, sy) in enumerate(CELLS):
            if bg in layers:
                x, y = (signed(g(w, c), 16) for c in (cx, cy))
                # The scroll begins at -8 and 8, whatever the cell is, and the cell counts on with every 16 pixels: only the rest within a cell is missing.
                places[bg] = (x - 7) * 16 - 8 + (w[sx + 1 - FIRST] + 8 & 15), (y - 8) * 16 + 8 + (w[sy + 1 - FIRST] - 8 & 15)
        key = shown, tuple(sorted(places.items()))
        if key in tried:
            continue
        tried.add(key)
        mine = maprender.screen(scene, places)
        wrong = count(mine, game)
        if best is None or wrong < best[0]:
            best, around = (wrong, places, shown), mine
        if not wrong:
            break
        # With other colours all places and moving tiles are equally wrong, so the game's own colours are tried on each of them.
        scene.words, kept = own, scene.words
        coloured = coloured or own != kept and count(maprender.screen(scene, places), game) == 0
        scene.words = kept
    kind = "same"
    if best[0]:
        if coloured:
            kind = "colours"
        elif state[0x13B4 - FIRST] & 0x8F or state[0x137D - FIRST]:
            kind = "scene"
        else:
            kind = "else"
    if best[0]:
        rows = bytearray()
        for y in range(224):
            for part in (game[y], around[y * 256:y * 256 + 256]):
                rows += b"".join(bytes(rgb(c)) for c in part)
            rows += b"".join(b"\0\0\0" if game[y][x] == around[y * 256 + x] & 0x7FFF else b"\xff\0\0" for x in range(256))
        maprender.write_rgb(os.path.join(out, "%03d_diff.png" % m), 768, 224, bytes(rows))
    return m, best[0], " ".join("%s %d,%d" % (NAMES[bg], *xy) for bg, xy in sorted(best[1].items())), kind


def compare_world(t, rom, shot):
    """(world map, square, pixels that differ of how many)"""
    import mapcolours
    import maprender
    import mapworld
    import packing
    from snesdis.c816 import to_off
    with open(shot[:-4] + ".ram", "rb") as f:
        ram = f.read()[:-512]
    seen = [ram[i:i + SIZE] for i in range(0, len(ram), SIZE)]
    width, height, game = picture_words(shot)
    game = game[(height - 224) // 2:][:224]

    def g(w, a):
        return word(w, a - FIRST)
    i = g(seen[-3], 0x1380) - WORLD
    square = g(seen[-3], 0x132E), g(seen[-3], 0x1330)
    if not 0 <= i < mapworld.COUNT or seen[-3][0x142C - FIRST] != 15 or seen[-3][0x1466 - FIRST]:
        return i + WORLD, square, None, 0
    colours = mapcolours.at(t.colours, mapworld.record(rom, i)["colours"], 128)
    words = maprender.haze_colours(colours, mapcolours.at(t.colours, maprender.HAZE, 128), square)
    scales = maprender.walk_scales(packing.unpack(rom, to_off(PERSPECTIVE))[0])
    shown = [(x, y) for y in range(224) for x in range(256) if not any(a <= x < c and b <= y < d for a, b, c, d in HIDDEN)]
    best = len(shown)
    for w in seen[1:-1]:
        mine = maprender.world_screen(t.world, i, words, scales, (g(w, 0x132E), g(w, 0x1330)), (signed(g(w, 0x1305), 16), signed(g(w, 0x1308), 16)),
                                      (g(w, 0x12EF) + 0x80, g(w, 0x12F2) + 0x70), w[0x13E7 - FIRST])
        best = min(best, sum(mine[y][x] & 0x7FFF != game[y][x] for x, y in shown))
        if not best:
            break
    return i + WORLD, square, best, len(shown)


def work(args):
    maps, assets, out = args
    import maptree as T
    from snesdis import profile
    rom = profile.current().read_rom()
    t = T.read(assets, rom)
    return [compare(t, m, out) if isinstance(m, int) else compare_world(t, rom, m) for m in maps]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("play", "compare"))
    ap.add_argument("out")
    ap.add_argument("--state")
    ap.add_argument("--jobs", nargs="*", default=sorted(glob.glob(os.path.join(_ROOT, "tools", "emu", "joblists", "maps_*.jsonl"))))
    ap.add_argument("--maps", nargs="*", type=int)
    ap.add_argument("--rom", default=os.path.join(_ROOT, "baserom.sfc"))
    ap.add_argument("--assets", default=os.path.join(_ROOT, "assets", "maps"))
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    from concurrent.futures import ProcessPoolExecutor
    if a.command == "play":
        jobs = {}
        for path in a.jobs:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    job = json.loads(line)
                    m = int((job.get("action") or {}).get("warp", "FFFF"), 16)
                    world = WORLD <= m < WORLD + 4
                    name = "world_%d_%03d_%03d" % (m, *job["action"].get("at", (0, 0))) if world else "%03d" % m
                    if (m < 544 or world) and (m, name) not in jobs and (not a.maps or m in a.maps):
                        jobs[m, name] = {"id": name, "state": os.path.abspath(a.state), "action": job["action"], "set": "forced"}
        if not jobs:
            raise SystemExit("mapcompare: no job goes to these maps")
        os.makedirs(out, exist_ok=True)
        lst, n = [jobs[m] for m in sorted(jobs)], min(a.workers, len(jobs))
        with ProcessPoolExecutor(n) as pool:
            list(pool.map(play, [(i, os.path.abspath(a.rom), lst[i::n], out) for i in range(n)]))
        print("mapcompare: %d maps played" % len(jobs))
        return 0
    maps = sorted(int(os.path.basename(p)[:3]) for p in glob.glob(os.path.join(out, "[0-9][0-9][0-9].ram")))
    maps += sorted(glob.glob(os.path.join(out, "world_[0-9][0-9][0-9][0-9]_*_[0-9][0-9][0-9].png")))
    maps = [m for m in maps if not a.maps or (m if isinstance(m, int) else int(os.path.basename(m)[6:10])) in a.maps]
    if not maps:
        raise SystemExit("mapcompare: nothing was played yet")
    n = min(a.workers, len(maps))
    with ProcessPoolExecutor(n) as pool:
        found = sorted(sum(pool.map(work, [(maps[i::n], os.path.abspath(a.assets), out) for i in range(n)]), []), key=lambda r: r[0])
    worlds, found = [r for r in found if isinstance(r[1], tuple)], [r for r in found if not isinstance(r[1], tuple)]
    for m, square, wrong, size in worlds:
        print("world map %d at %d,%d: %s" % (m, *square, "no picture of the walk" if wrong is None else "%d of %d pixels differ" % (wrong, size)))
    if worlds:
        print("mapcompare: %d pictures of world maps; %d without a different pixel" % (len(worlds), sum(r[2] == 0 for r in worlds)))
    if not found:
        return 0
    for m, wrong, note, kind in found:
        if wrong != 0:
            print("map %03d: %s" % (m, note if wrong is None else "%d pixels differ (%s): %s" % (wrong, note, KINDS[kind])))
    print("mapcompare: %d maps; %d without a different pixel of %d" % (len(found), sum(r[3] == "same" for r in found), (256 - 2 * EDGE) * 224))
    for kind, text in KINDS.items():
        print("%5d %s" % (sum(r[3] == kind for r in found), text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
