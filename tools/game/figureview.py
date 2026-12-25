"""Draws the figures of the battles from the files, and holds them against the sprites of the running game (docs/figure.md).

    python tools/game/figureview.py draw enemies/skeleton Skeleton1_0 [OUT.png]        a picture; more names, or the start of names with *, make a sheet
    python tools/game/figureview.py check                       every tile that the files name lies in a PNG sheet, every picture can be drawn; no emulator
    python tools/game/figureview.py battle GROUP... [--frames N] [--every N] [--kept] [--rom ROM] [--tree DIR]
                                                                 the battles against these groups (hexadecimal): the sprites of the files against those in
                                                                 OAM and VRAM; the picture of one step goes to build/figureview/

The files are assets/figure/ (poses, pictures) and assets/gfx/ (tiles); --tree takes them from another folder. What the game does with the list of
shown pictures (C1:F55B) is done here once more from the files alone: which sprites, in which order, where, turned, with which attributes, and which 32
bytes each tile has. A script in the emulator keeps the list when the game has built its sprites, and what the PPU holds one step later.
"""
import argparse
import collections
import concurrent.futures as cf
import json
import os
import re
import shutil
import sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(TOOLS)
for _p in (TOOLS, os.path.join(TOOLS, "formats"), os.path.join(TOOLS, "formats", "figure"), os.path.join(TOOLS, "formats", "gfx"),
           os.path.join(TOOLS, "formats", "packing"), os.path.join(TOOLS, "formats", "packed")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import figbase as B             # noqa: E402
import figbuild                 # noqa: E402
import gfxsheets                # noqa: E402
import packed_list              # noqa: E402
import packing                  # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import to_off, to_off as rom_off     # noqa: E402
from snesdis.codec import png, tiles    # noqa: E402

SHOWN, RECORD = 0x65E1, 15
OAM, VRAM, CGRAM = 544, 0x4000, 512
NUMBERS, NUMBERS_SIZE = 0x2F00, 0x280
BIG, SMALL_FIRST = 0xE000, 0x100                # C1:F55B: 16x16 from 7F:E000 on, 8x8 from 7F:FFE0 down with the numbers $FF and lower
STATE = "build/cmp/states/base/party.mss"


class Files:
    """Pictures and tiles of a tree of assets."""

    def __init__(self, top, labels=None):
        self.tree = figbuild.Tree(os.path.join(top, "figure"))
        self.tiles, self.sheets = {}, []
        rom = {s.name: s for s in gfxsheets.sheets() if s.block is None and s.form == "4"}
        for name, s in rom.items():
            path = os.path.join(top, "gfx", s.file)
            self.sheets.append((to_off(s.address), s.length, path, s))
        self.sheets.sort(key=lambda e: e[0])
        self.data = {}
        self.items, self.where = {}, {}
        for file, parts in self.tree.model.items():
            for _part, items in parts:
                for i in items:
                    self.items[file, i.kind, i.name] = i
        for (file, kind, name), (part, at) in self.tree.place.items():
            if kind == "picture":
                self.where[(labels[part.label] if labels else part.address) + at] = file, name

    def tile(self, address):
        """The 32 bytes of a tile, from the PNG it is in; None when no sheet has it."""
        off = to_off(address)
        for start, length, path, s in self.sheets:
            if off is not None and start <= off and off + 32 <= start + length:
                if path not in self.data:
                    self.data[path] = gfxsheets.from_picture(s, path, length)
                return self.data[path][off - start:off - start + 32]
        return None

    def raw(self, rom, address, numbers):
        """A picture that no file has: marks of the battle in bank C1, and the numbers over the figures, whose sprites the game puts together at 7E:2F00."""
        ram = address >> 16 == 0x7E

        def to_off(a):
            return (a & 0xFFFF) - NUMBERS if ram else rom_off(a)
        rom = numbers if ram else rom
        o = to_off(address)
        f = rom[o]
        place = None if f & B.NO_PLACE else (signed(rom[o + 1], 8), signed(rom[o + 2], 8))
        at = to_off(address & 0xFF0000 | word(rom, o + (1 if f & B.NO_PLACE else 3)))
        n, fixed, out = rom[at] & 0x7F, rom[at] >> 7, []
        for k in range(at + 3, at + 3 + n * (8 - fixed), 8 - fixed):
            out.append((rom[k] & 1, rom[k] & 0xC0, signed(word(rom, k + 1)), signed(word(rom, k + 3)), word(rom, k + 5) | (0 if fixed else rom[k + 7] << 16)))
        name = "%02X:%04X" % (address >> 16, address & 0xFFFF)
        self.items[None, "picture", name] = B.Picture(name, place, f & 0xC0, f & 7, name, [])
        self.items[None, "sprites", name] = B.Sprites(name, (rom[at + 1], rom[at + 2]), fixed, out)
        if not ram:
            self.where[address] = None, name
        return None, name

    def sprites(self, file, name):
        """The picture and its list of sprites, or None for a list that is no list of the files."""
        p = self.items[file, "picture", name]
        if not isinstance(p.sprites, str):
            return p, None
        f, _, n = p.sprites.rpartition(":") if file else (None, "", p.sprites)
        return p, self.items.get((f or file, "sprites", n))


def signed(v, bits=16):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


def outside(v, least, end):
    return end <= v & 0xFFFF < (least & 0xFFFF)


class Sprite:
    def __init__(self, x, y, big, word, tiles_):
        self.x, self.y, self.big, self.word, self.tiles = x & 0x1FF, y & 0xFF, big, word & 0xFFFF, tiles_

    def key(self):
        return self.x, self.y, self.big, self.word


def build(files, rom, shown, camera, quake, priority, odd, numbers):
    """What C1:F55B makes of the shown pictures: [(record, file, name, [Sprite])]. A tile is (bytes from a file or b'' for blank).

    odd: what 7E:0029 held before. The routine sets only 7E:0028 (1 for a sprite of 16x16) and asks for both with one word: with a byte in 0029 all
    sprites of 8x8 are taken for big ones, so they get four tiles, and in a picture upside down they stand 8 lines higher."""
    out, made = [], 0
    big_at, big_no, small_at, small_no = BIG, 0, 0x10000, SMALL_FIRST
    for r in shown:
        address = r["picture"]
        if not address & 0xFFFF:
            continue
        file, name = files.where.get(address) or files.raw(rom, address, numbers)
        p, s = files.sprites(file, name)
        entry = (r, file, name, [])
        out.append(entry)
        if s is None:
            continue
        palette = p.palette if r["palette"] & 0x80 else r["palette"]
        shown_attr = r["attributes"]
        if priority and r["scrolls"]:
            shown_attr = shown_attr & 0x0C | priority - 1
        attr = palette << 1 & 0xFF | (shown_attr << 4 & 0xFF) ^ p.flip
        h, v = attr & 0x40, attr & 0x80
        x, y = r["x"], r["y"]
        dx, dy = p.place or (0, 0)
        if p.place is not None:
            x, y = x + (-dx if h else dx), y + (-dy if v else dy)
        if r["scrolls"]:
            x -= camera
        if outside(x, 0xFFC0, 0x120) or outside(y, 0xFFB8, 0xF0):
            continue
        if r["scrolls"]:
            y += quake
        x, y = x + (4 * s.size[0] if h else 0), y + (4 * s.size[1] if v else 0)
        lost, listed = 0, b"".join(bytes((flip | big,)) + (ex & 0xFFFF).to_bytes(2, "little") + (ey & 0xFFFF).to_bytes(2, "little") + (tile & 0xFFFFFF).to_bytes(3, "little")
                                   for big, flip, ex, ey, tile in s.sprites) if not s.fixed else b""
        for k, (big, flip, ex, ey, tile) in enumerate(s.sprites):
            if lost:
                e = listed[8 * k - lost:][:8]
                big, flip, ex, ey, tile = e[0] & 1, e[0] & 0xC0, signed(word(e, 1)), signed(word(e, 3)), word(e, 5) | e[7] << 16

            def tile_at(n):
                return (files.tile(tile + 32 * n) if file and not lost else None) or rom[to_off(tile) + 32 * n:][:32]
            sx = x - ex - (12 if big else 4) if h else x + ex
            sy = y - ey - (12 if big or odd else 4) if v else y + ey
            if outside(sx, 0xFFF0, 0x100):
                continue
            cut = 0
            if not shown_attr & 0x80:
                if sy & 0xFFFF >= 0x8D:
                    continue                            # also what is above the upper edge: negative
                if sy & 0xFFFF >= 0x89:
                    cut = 2 if v else 1
            if s.fixed:
                fixed = tile | attr << 8
                fixed ^= flip << 8
                if cut and (big or odd):
                    down = 0x10 if v else 0
                    pair = (fixed + down + (1 if h else 0), fixed + down + (0 if h else 1))
                    entry[3].append(Sprite(sx, sy, 0, pair[0], None))
                    entry[3].append(Sprite((sx & 0x100 if (sx & 0xFF) < 0xF8 else 0) | sx + 8 & 0xFF, sy, 0, pair[1], None))
                    made, odd = made + 2, 0                 # C1:FA1B clears both cells
                    continue
                entry[3].append(Sprite(sx, sy, big, fixed, None))
            elif big or odd:
                if big_at + 0x240 >= small_at:
                    lost += 3                               # C1:FC9F gives Y back as it was at the address of the tile: all that follows is read 3 bytes too early
                    continue
                number, big_at, big_no = big_no, big_at + 0x40, big_no + 2
                if not big_no & 0xF:
                    big_no, big_at = big_no + 0x10, big_at + 0x200
                four = [tile_at(n) for n in range(4)]
                if cut == 1:
                    four = four[:2] + [b"", b""]
                elif cut == 2:
                    four = [b"", b""] + four[:2]            # C1:FB2C goes on without having sent the first two: they land below
                entry[3].append(Sprite(sx, sy, big, (number | attr << 8) ^ flip << 8, four if big else four[:1]))
            else:
                small_at -= 32
                if small_at < big_at:
                    lost += 3
                    continue
                small_no -= 1
                entry[3].append(Sprite(sx, sy, 0, (small_no | attr << 8) ^ flip << 8, [tile_at(0)]))
            made += 1
            if made == 127:
                return out
    return out


# -- the running game

LUA = r"""
local out = assert(io.open(OUT_PATH, "wb"))
local mem = emu.memType.snesMemory
local function b(a) return emu.read(a, mem) end
local function w(a) return b(a) + 256 * b(a + 1) end
local function block(from, count, kind)
  local v = {}
  for i = 0, count - 1 do v[#v + 1] = string.char(emu.read(from + i, kind)) end
  return table.concat(v)
end
local step, kept, odd = 0, nil, 0
local function on(pc, fn) emu.addMemoryCallback(fn, emu.callbackType.exec, pc, pc, emu.cpuType.snes, mem) end
on(0xC1F55B, function()
  if kept then
    out:write(kept, block(0, 544, emu.memType.snesSpriteRam), block(0xC000, 0x4000, emu.memType.snesVideoRam), block(0, 512, emu.memType.snesCgRam))
    out:flush()
    kept = nil
  end
  odd = b(0x7E0029)
end)
on(0xC1F860, function()
  step = step + 1
  if step % EVERY ~= 0 then return end
  local v, r, n = {}, w(0x7E00A4), 0
  while r ~= 0 and n < 80 do
    v[#v + 1] = block(0x7E0000 + r, 15, mem)
    r = w(0x7E0000 + r); n = n + 1
  end
  kept = "STEP" .. string.pack("<I4I2I2I2I2", step, w(0x7E03D2), w(0x7E00C8), b(0x7E05BA) + 256 * odd, n) .. block(0x7E10AC, 544, mem) .. block(0x7E2F00, 0x280, mem) .. table.concat(v)
end)
"""


def play(job, rom, out, every):
    """Runs a job; the bytes that the script has written."""
    from snesdis.emu import jobs, mesen
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    log = os.path.join(out, "steps.bin")
    m = mesen.Mesen(os.path.join(out, "home"))
    try:
        jobs.use_rom(os.path.abspath(rom))
        m.load(os.path.abspath(rom))
        source = "local OUT_PATH = %s\nlocal EVERY = %d\n%s" % (json.dumps(log.replace("\\", "/")), every, LUA)
        sid = []

        def begin(m_, _f, _w):
            if not sid:                                   # the job loads the ROM anew, and with it the scripts are gone
                sid.append(m_.load_script("figureview", source))
        jobs.run_job(m, job, timeout=900, on_frame_extra=begin)
        text = m.script_log(sid[0])
        if "rror" in text:
            raise RuntimeError(text)
    finally:
        m.close()
    with open(log, "rb") as f:
        return f.read()


def word(b, at):
    return b[at] | b[at + 1] << 8


def steps(data):
    at = 0
    while at + 16 <= len(data):
        if data[at:at + 4] != b"STEP":
            raise RuntimeError("the script lost its place")
        number = int.from_bytes(data[at + 4:at + 8], "little")
        camera, quake, priority, n = (word(data, at + 8 + 2 * i) for i in range(4))
        at += 16
        end = at + OAM + NUMBERS_SIZE + n * RECORD + OAM + VRAM + CGRAM
        if end > len(data):
            return
        buffer, numbers, at = data[at:at + OAM], data[at + OAM:at + OAM + NUMBERS_SIZE], at + OAM + NUMBERS_SIZE
        shown = []
        for i in range(n):
            r = data[at + RECORD * i:at + RECORD * (i + 1)]
            shown.append({"tag": word(r, 2), "order": r[4], "x": word(r, 5), "y": word(r, 7), "scrolls": r[9], "palette": r[10], "attributes": r[11], "picture": word(r, 12) | r[14] << 16})
        at += n * RECORD
        oam, vram, cgram = data[at:at + OAM], data[at + OAM:at + OAM + VRAM], data[at + OAM + VRAM:end]
        at = end
        yield {"step": number, "camera": camera, "quake": quake, "priority": priority & 255, "odd": priority >> 8, "shown": shown, "numbers": numbers, "buffer": buffer, "oam": oam, "vram": vram, "cgram": cgram}


def entry(oam, n):
    high = oam[512 + n // 4] >> 2 * (n % 4) & 3
    return oam[4 * n] | (high & 1) << 8, oam[4 * n + 1], high >> 1, word(oam, 4 * n + 2)


def compare(files, s):
    """[(file, picture, tag, sprites, what is wrong or '')] of a step."""
    out, n = [], 0
    for r, file, name, sprites in build(files, s["rom"], s["shown"], s["camera"], s["quake"], s["priority"], s["odd"], s["numbers"]):
        wrong = ""
        for k, e in enumerate(sprites):
            got = entry(s["oam"], n)
            n += 1
            if got != e.key() and not wrong:
                wrong = "sprite %d is %s and not %s" % (k, "%X,%X,%d,%04X" % got, "%X,%X,%d,%04X" % e.key())
            if e.tiles is None or wrong:
                continue
            first = got[3] & 0xFF
            for number, want in zip((first, first + 1, first + 16, first + 17), e.tiles):
                there = s["vram"][32 * number:32 * number + 32]
                if there != (want or bytes(32)):
                    wrong = "sprite %d: tile $%02X in VRAM is another" % (k, number)
        out.append((file, name, r["tag"], len(sprites), wrong))
    left = [k for k in range(n, 128) if entry(s["oam"], k)[1] < 0xE0]
    if left:
        out.append((None, "sprites that no picture has", 0, len(left), "%d of them, first number %d" % (len(left), left[0])))
    return out


def colours(cgram):
    return [tuple(c << 3 | c >> 2 for c in (v & 31, v >> 5 & 31, v >> 10 & 31)) for v in (word(cgram, 2 * i) for i in range(256))]


def palettes(rom, group):
    """The eight palettes of the sprites in a battle: five of the members and all that is shared (C3:ACF0), three that the group names (C8:01CC)."""
    start = 0x4920                                          # Map_ColoursDA, of the codec maps: taken from the ROM
    ground = rom[to_off(0xDA0000 | start):][:0x17E8]
    number, block = int(group, 16), next(b.off for b in packed_list.blocks(rom) if b.number == 0)
    groups = packing.unpack(rom, block)[0]
    at = word(groups, 2 * number) & 0x3FFF
    while groups[at]:
        at += 7
    return [ground[p:p + 32] for p in (3976, 4200, 4008, 4232, 4168)] + [ground[p - start:][:32] for p in (word(groups, at + 2 + 2 * k) for k in range(3))]


def raster(sprites, tile_of):
    """{(x, y): colour number in CGRAM} of sprites on a screen; the first one lies in front."""
    out = {}
    for e in reversed(sprites):
        size, attr = 16 if e[2] else 8, e[3] >> 8
        for k in range(4 if e[2] else 1):
            t = tile_of(e, k)
            if t is None:
                continue
            px = tiles.decode_tile("4", t, 0)
            for j in range(64):
                if px[j]:
                    x, y = k % 2 * 8 + j % 8, k // 2 * 8 + j // 8
                    x, y = size - 1 - x if attr & 0x40 else x, size - 1 - y if attr & 0x80 else y
                    out[signed(e[0], 9) + x, e[1] + y] = 128 + (attr >> 1 & 7) * 16 + px[j]
    return out


def from_files(files, s):
    """The screen as the files say; sprites with tiles that lie in VRAM all the time are left out."""
    return raster([(*e.key(), e.tiles) for _r, _f, _n, es in build(files, s["rom"], s["shown"], s["camera"], s["quake"], s["priority"], s["odd"], s["numbers"]) for e in es or () if e.tiles], lambda e, k: e[4][k] or None)


def from_ppu(files, s):
    kinds = [e.tiles is not None for _r, _f, _n, es in build(files, s["rom"], s["shown"], s["camera"], s["quake"], s["priority"], s["odd"], s["numbers"]) for e in es or ()]
    return raster([entry(s["oam"], n) for n, kind in enumerate(kinds) if kind],
                  lambda e, k: s["vram"][32 * ((e[3] & 0xFF) + (0, 1, 16, 17)[k]):][:32])


def write_screens(path, screens, cgram):
    pal, across = colours(cgram), 256 * len(screens)
    pixels = bytearray(across * 224)
    for n, seen in enumerate(screens):
        for (x, y), v in seen.items():
            if 0 <= x < 256 and 0 <= y < 224:
                pixels[y * across + 256 * n + x] = v
    png.write(path, across, 224, bytes(pixels), [(40, 40, 60)] + pal[1:])


FILES = None


def battle(group, rom, top, labels, frames, every, kept=False, profile_="fight", state=STATE):
    """A battle: Counter of (file, picture, exact), the reasons, steps, pixels that are the same and not."""
    global FILES
    FILES = FILES or Files(top, labels)
    out = "build/figureview/%s" % group
    spec = {"id": "figure", "state": state, "action": {"battle": group}, "frames": frames, "set": "forced", "profile": profile_, "seed": 5, "input_after": 30}
    if kept:
        with open(os.path.join(out, "steps.bin"), "rb") as f:
            data = f.read()
    else:
        data = play(spec, rom, out, every)
    with open(rom, "rb") as f:
        code = f.read()
    seen, why, count, best = collections.Counter(), collections.Counter(), collections.Counter(), None
    wanted = palettes(code, group)
    for s in steps(data):
        s["rom"] = code
        count["steps"] += 1
        for k, want in enumerate(wanted):
            same = s["cgram"][256 + 32 * k + 2:][:30] == want[2:]
            count["palettes" if same else "other palettes"] += 1
        if s["buffer"] != s["oam"]:
            count["not sent"] += 1
            continue
        for file, name, tag, n, wrong in compare(FILES, s):
            seen[file or "(bank C1)", name, not wrong, n > 0] += 1
            if wrong:
                why["%s %s (tag $%02X): %s" % (file, name, tag, wrong)] += 1
        a, b = from_files(FILES, s), from_ppu(FILES, s)
        same = sum(b.get(p) == v for p, v in a.items())
        count["pixels"] += same
        count["other pixels"] += len(a) - same + sum(p not in a for p in b)
        if best is None or len(a) > best[0]:
            best = len(a), a, b, s["cgram"]
    if best:
        write_screens(os.path.join(out, "screen.png"), best[1:3], best[3])
    shutil.rmtree(os.path.join(out, "home"), ignore_errors=True)
    return group, seen, why, count


def battles(groups, rom, top, labels, frames, every, jobs_=4, kept=False):
    seen, why, count = collections.Counter(), collections.Counter(), collections.Counter()
    with cf.ProcessPoolExecutor(jobs_, max_tasks_per_child=1) as pool:
        todo = [pool.submit(battle, g, rom, top, labels, frames, every, kept) for g in groups]
        for t in todo:
            _g, a, b, c = t.result()
            seen, why, count = seen + a, why + b, count + c
    return seen, why, count


def report(seen, why, count):
    good = {(f, n) for f, n, ok, some in seen if ok and some}
    bad = {(f, n) for f, n, ok, _s in seen if not ok}
    print("steps %d, not sent %d" % (count["steps"], count["not sent"]))
    print("%-24s %8s %8s %8s" % ("file", "pictures", "exact", "not"))
    for f in sorted({f for f, *_ in seen}):
        ok, no = {n for g, n in good if g == f}, {n for g, n in bad if g == f}
        print("%-24s %8d %8d %8d" % (f, len(ok | no), len(ok - no), len(no)))
    total = sum(v for (_f, _n, _ok, some), v in seen.items() if some)
    exact = sum(v for (_f, _n, ok, some), v in seen.items() if ok and some)
    print("pictures on the screen: %d, exact %d; %d different ones, %d always exact" % (total, exact, len(good | bad), len(good - bad)))
    print("pixels: %d the same, %d not" % (count["pixels"], count["other pixels"]))
    print("palettes of the sprites: %d as in the ROM, %d not (the pictures of spells change them)" % (count["palettes"], count["other palettes"]))
    for text, n in why.most_common(12):
        print("%6d  %s" % (n, text))
    return int(bool(bad))


# -- from the files alone

def picture(files, file, name):
    p, s = files.sprites(file, name)
    if s is None or s.fixed:
        return {}
    dx, dy = p.place or (0, 0)
    out = [((dx + x) & 0x1FF, dy + y + 128 & 0xFF, big, flip << 8, [files.tile(t + 32 * k) for k in range(4 if big else 1)]) for big, flip, x, y, t in s.sprites]
    return raster(out, lambda e, k: e[4][k])


def draw(files, file, names, path):
    have = [n for f, k, n in files.items if f == file and k == "picture"]
    if not have:
        raise SystemExit("figureview: there is no file %s with pictures" % file)
    want = [n for w in names for n in have if re.fullmatch(re.escape(w).replace(r"\*", ".*"), n)]
    if not want:
        raise SystemExit("figureview: %s has no picture %s; it has %s ..." % (file, " ".join(names), ", ".join(have[:8])))
    all_ = [picture(files, file, n) for n in want]
    xs, ys = [x for r in all_ for x, _y in r] or [0], [y for r in all_ for _x, y in r] or [0]
    w, h = max(xs) - min(xs) + 3, max(ys) - min(ys) + 3
    columns = max(1, min(len(all_), 640 // w))
    rows = -(-len(all_) // columns)
    pixels = bytearray(w * columns * h * rows)
    for n, r in enumerate(all_):
        for (x, y), v in r.items():
            pixels[(n // columns * h + y - min(ys) + 1) * w * columns + n % columns * w + x - min(xs) + 1] = v & 15
    grey = [(40, 40, 90)] + [(17 * i,) * 3 for i in range(1, 16)]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    png.write(path, w * columns, h * rows, bytes(pixels), grey + [(0, 0, 0)] * 240)
    print("%s: %d pictures of %s, %d x %d each" % (path, len(want), file, w, h))


# Tiles that lie beside the sheets: four behind the end of fighters/FF_A031, the acid of the lizard flies (named with bank 00, which shows 40:F6E0), a spark at the end of 5F.
BESIDE = ((0xFFA137, 0xFFA1B7), (0x00F6E0, 0x00F9E0), (0x5FFF74, 0x5FFFF4))


def check(files):
    count, wrong, beside = collections.Counter(), [], set()
    for (file, kind, name), i in files.items.items():
        if kind != "picture":
            continue
        count["pictures"] += 1
        p, s = files.sprites(file, name)
        if s is None:
            count["with nothing to draw"] += 1
            continue
        if s.fixed:
            count["with tiles that lie in VRAM"] += 1
            continue
        for big, _f, _x, _y, t in s.sprites:
            for k in range(4 if big else 1):
                count["tiles named"] += 1
                if files.tile(t + 32 * k) is None and any(a <= t + 32 * k < b for a, b in BESIDE):
                    beside.add(t + 32 * k)
                elif files.tile(t + 32 * k) is None:
                    wrong.append("%s %s: no sheet has the tile at %02X:%04X" % (file, name, t >> 16, t + 32 * k & 0xFFFF))
        if s.sprites and not picture(files, file, name):
            count["without a pixel"] += 1
    print(", ".join("%s %d" % e for e in count.items()))
    print("\n".join(sorted(set(wrong))))
    print("figureview check: %d tiles beside the sheets that are known, %d more that no sheet has" % (len(beside), len(set(wrong))))
    return wrong


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=("draw", "check", "battle"))
    a.add_argument("names", nargs="*")
    a.add_argument("--tree", default="assets")
    a.add_argument("--rom", default="baserom.sfc")
    a.add_argument("--labels", help="label file of a build with --map, when the ranges of the figures lie elsewhere in the ROM")
    a.add_argument("--frames", type=int, default=1200)
    a.add_argument("--every", type=int, default=7)
    a.add_argument("--jobs", type=int, default=4)
    a.add_argument("--kept", action="store_true", help="reads what the last run of these battles wrote, without the emulator")
    o = a.parse_args()
    labels = None
    if o.labels:
        with open(o.labels, encoding="utf-8") as f:
            labels = {m[2]: int(m[1], 16) for m in re.finditer(r"^al (\w+) \.(\w+)$", f.read(), re.M)}
    if o.what == "battle":
        return report(*battles(o.names, o.rom, o.tree, labels, o.frames, o.every, o.jobs, o.kept))
    files = Files(o.tree, labels)
    if o.what == "check":
        return int(bool(check(files)))
    path = o.names.pop() if o.names[-1].endswith(".png") else "build/figureview/picture.png"
    return draw(files, o.names[0], o.names[1:] or ["*"], path)


if __name__ == "__main__":
    sys.exit(main())
