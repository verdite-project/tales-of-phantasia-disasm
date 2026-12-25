"""Draws the persons and things of the maps from the files, and holds them against the running game (docs/actor.md, "Proof").

    python tools/game/actorview.py draw PICTURE [OUT.png]            all poses of a picture, from pictures.txt and the PNG sheets
    python tools/game/actorview.py check                             every pose can be drawn, every list too; no emulator
    python tools/game/actorview.py maps [MAP...|all] [--every N] [--frames N] [--rom ROM] [--tree DIR]
                                                                     the sprites of these maps (hexadecimal; without one: a choice of 64) against
                                                                     smallSprites, OAM, VRAM and CGRAM; a picture of the last step in build/actorview/maps_*/
    python tools/game/actorview.py walk [MAP...|all] [--rom ROM] [--tree DIR]
                                                                     where the persons and the player go, pose by pose, against the records in work RAM

The files are assets/actor/ and assets/gfx/; --tree takes them from another folder. What the game does with a record (C2:03B4 on, and the lists of
sprites C6:5ECC, C6:515E) is done here once more: which sprites, in which order, where, with which tiles. A script in the emulator keeps the records at
the call, the sprites when the frame is made, and what the PPU holds one frame later.
"""
import argparse
import collections
import concurrent.futures as cf
import glob
import json
import os
import shutil
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(TOOLS)
for _p in (HERE, TOOLS, os.path.join(TOOLS, "formats"), os.path.join(TOOLS, "formats", "actor"), os.path.join(TOOLS, "formats", "gfx")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import actorlists as L          # noqa: E402
import actorpictures as P       # noqa: E402
import actortree as A           # noqa: E402
import gfxsheets                # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import to_off     # noqa: E402
from snesdis.codec import png, tiles    # noqa: E402

STATE = "build/cmp/states/base/party.mss"
RECORD, PLAYER = 80, 0x2140
OAM, SPRITE_TILES, CGRAM = 544, 0x2000, 512
SHADOWS = 0xC21100              # three tile words, of the module system: from the ROM
OUT = "build/actorview"          # "maps" and "walk" have a folder of their own in it for each run


def word(b, at):
    return b[at] | b[at + 1] << 8


def signed(v, bits=16):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


def outside(y):
    """The test in front of a sprite: y + 16 is negative or $F1 and more."""
    y = y + 16 & 0xFFFF
    return y >= 0xF1


class Files:
    """The tables of a tree, as the game has them, and the tiles out of the PNGs."""

    def __init__(self, top, rom):
        self.rom, self.top, self.sheets = rom, top, {}
        self.built = A.build(os.path.join(top, "actor"))
        data = self.built["pictures"]
        self.pictures = {n: (data[s:s + P.HEAD], P.poses(data, s, e)) for n, s, e in P.records(data) if s}
        self.lists = {l.address: l for l in L.SPRITES}
        self.starts = [word(self.built["animations"], a) for a in range(0, len(self.built["animations"]), 2)]
        self.beside = 0

    def tiles(self, address, count):
        """count tiles from an address on; from the ROM where no sheet has them."""
        found = P.sheets().find(address)
        if not found or address + 32 * count > found[0].address + found[0].length:
            self.beside += 1
            o = to_off(address)
            return bytes(32 * count) if o is None else bytes(self.rom[o:o + 32 * count])     # two poses that nobody uses have the address 0
        s = found[0]
        if s.name not in self.sheets:
            self.sheets[s.name] = gfxsheets.from_picture(s, os.path.join(self.top, "gfx", *s.file.split("/")), s.length)
        at = address - s.address
        return self.sheets[s.name][at:at + 32 * count]


# -- the sprites of a frame

class Frame:
    """What Object_Draw and the two routines for lists make: entries of smallSprites and the tiles that belong to them."""

    def __init__(self, files, call):
        self.f, self.sprites, self.tiles = files, [], {}
        self.count, self.copies, self.quarter, self.quarter_place = call["count"], call["copies"], call["quarter"], call["quarter_place"]
        self.mirror, self.bright, self.lift, self.frame = call["mirror"], call["bright"], call["lift"], call["frame"]

    def take(self):
        if self.count & 0x80:
            return False
        self.count += 1
        return True

    def put(self, x, y, tile, depth, flags):
        self.sprites.append((x & 0xFF, y & 0xFF, tile & 0xFFFF, depth & 0xFF, flags))

    def place(self):
        return (self.copies & 0xF8) * 4 + (self.copies & 7) * 2

    def copy(self, tile, address):
        """Sprites_CopyPiece: 16x16 pixels, in the copy two rows of 16 tiles."""
        data = self.f.tiles(address, 4)
        for k, t in enumerate((tile, tile + 1, tile + 16, tile + 17)):
            self.tiles[t] = data[32 * k:32 * k + 32]
        self.copies += 1

    def object(self, x_address, r, x, y):
        """Object_Draw. r: the record; x and y: $20 and $22."""
        flags = r[0x0F]
        if flags & 4 or flags & 8 and self.frame & 1:
            return
        head, poses = self.f.pictures[r[0x08]]
        if r[0x0C] >= len(poses):
            raise LookupError("picture %d has no pose %d" % (r[0x08], r[0x0C]))
        address, turned, w, h = poses[r[0x0C]]
        depth = min(63, (r[0x07] >> 2) + r[0x0B] & 0xFF)
        attr = (r[0x0D] & 3) << 3 | turned | r[0x09]
        if not r[0x0D] & 8:
            attr = attr - 4 & 0xFF
        self.r, self.player = r, x_address == PLAYER
        if r[0x0E] & 0x80:
            self.stretched(address, attr, w, h, x, y)
        elif w == 0:
            self.small(address, attr, depth, x, y)
        elif w == 1 and h == 1:
            self.single(address, attr, depth, x, y)
        elif w == 1:
            self.tall(address, attr, depth, h, x, y, turned & 0x40)
        else:
            self.wide(address, attr, depth, w, h, x, y)

    def mirrored(self, attr):
        """The high byte of the tile word of a picture in a mirror; attr is shifted already."""
        a = (attr & 0xF1 | self.r[0x09] << 1) & 0xFF
        a = (a ^ 0x80) & 0xCF | 0x10
        return a + (0x10 if self.bright & 0x10 else 0) & 0xFF

    def mirror_y(self, y, more):
        return y + 2 * (self.mirror + self.r[0x07] & 0xFF) + more & 0xFFFF

    def shadow(self, attr, x, y):
        if not self.r[0x0D] & 0x10:
            return
        height = self.r[0x07]
        y = y + height & 0xFFFF
        if outside(y):
            return
        x = x - (height >> 1) & 0xFFFF
        if self.take():
            self.put(x, y, 0xE4 | (attr & 0xF8 | 6) << 8, self.r[0x0B] - 8, x >> 8 & 1 | 0x82)

    def small(self, address, attr, depth, x, y):
        if self.copies >= 0x2F:
            return
        if not self.quarter:
            self.quarter_place = self.copies
            self.copies += 1
        p = self.quarter_place
        tile = (p & 0xF8) * 4 + (p & 7) * 2 + self.quarter + (14 if self.quarter >= 2 else 0) & 0xFF
        attr = attr << 1 & 0xFF
        if not outside(y):
            if self.take():
                x = x + 4 & 0xFFFF
                self.put(x, y + 4, tile | attr << 8, depth, x >> 8 & 1 | 0x80)
                self.tiles[tile] = self.f.tiles(address, 1)
                self.quarter = self.quarter + 1 & 3
        else:
            self.tiles[tile] = self.f.tiles(address, 1)
            self.quarter = self.quarter + 1 & 3
        if self.r[0x0E] & 4:
            y = self.mirror_y(y, 10)
            if not outside(y) and self.take():
                self.put(x, y, tile | self.mirrored(attr) << 8, self.r[0x0B] - 32, x >> 8 & 1 | 0x80)

    def single(self, address, attr, depth, x, y):
        if self.copies >= 0x2F:
            return
        attr, tile = attr << 1 & 0xFF, self.place()
        if outside(y) or self.take():
            if not outside(y):
                self.put(x, y, tile | attr << 8, depth, x >> 8 & 1 | 0x82)
            self.copy(tile, address)
            tile += 2
        if self.r[0x0E] & 4:
            low = self.mirror_y(y, 6)
            if not outside(low) and self.take():
                self.put(x, low, tile - 2 | self.mirrored(attr) << 8, self.r[0x0B] - 32 - (self.r[0x07] >> 2), x >> 8 & 1 | 0x82)
        self.shadow(attr, x, y)

    def tall(self, address, attr, depth, h, x, y, upside_down):
        if self.copies + 1 >= 0x2F:
            return
        attr, tile, first, flags, top = attr << 1 & 0xFF, self.place(), self.place(), x >> 8 & 1 | 0x82, y
        for k in range(h):
            if tile & 0x10:
                tile += 0x10
            seen = not outside(y) if upside_down else y + 16 & 0x8000 == 0
            if not seen or self.take():
                if seen:
                    self.put(x, y, tile | attr << 8, depth, flags)
                    flags |= 0x40
                self.copy(tile, address + 0x80 * (k if upside_down else h - 1 - k))
                tile += 2
            y = y - 16 & 0xFFFF
        if self.r[0x0E] & 4:
            y, tile, flags = self.mirror_y(top, 6), first, x >> 8 & 1 | 0x82
            if self.player and not upside_down:
                y = y - 2 * self.lift & 0xFFFF
            for k in range(h):
                if not outside(y):
                    if not self.take():
                        break
                    if tile & 0x10:
                        tile += 0x10
                    self.put(x, y, tile | self.mirrored(attr) << 8, depth - 32, flags)
                    flags |= 0x40
                y = y + (-16 if upside_down else 16) & 0xFFFF
                tile += 2
        self.shadow(attr, x, top)

    def wide(self, address, attr, depth, w, h, x, y):
        if self.copies >= 0x31 - w * h:
            return
        depth += 4 * (h - 1)
        left, top, half, across, down = x, y, 8 * (w - 1), 16 * (w - 1), 16 * (h - 1)
        x, y, dx, dy = x - half, y - down, 16, 16
        if attr & 0x20:
            x, dx = x + across, -16
        if attr & 0x40:
            y, dy = y + down, -16
        attr, tile, flags = attr << 1 & 0xFF, self.place(), 0x82
        high = attr if self.r[0x10] & 0x20 else attr | 0x30
        for row in range(h, 0, -1):
            if row < 3:
                high = high & 0xCF | attr
            line = x
            for _k in range(w):
                if tile & 0x10:
                    tile += 0x10
                seen = not outside(y)
                if not seen or self.take():
                    if seen:
                        self.put(line, y, tile | high << 8, depth, line >> 8 & 1 | flags)
                        flags |= 0x40
                    self.copy(tile, address)
                    tile += 2
                address, line = address + 0x80, line + dx & 0xFFFF
            y = y + dy & 0xFFFF
        if self.r[0x0E] & 4:
            y, x, dx, dy, flags = self.mirror_y(top, 6), left - half, 16, 16, 0x82
            if not attr & 0x40:
                x, dx = x + across, -16
            if attr & 0x80:
                y, dy = y + down, -16
            tile, low = tile - 2, self.mirrored(attr)
            for _row in range(h):
                line = x
                for _k in range(w):
                    if not outside(y):
                        if not self.take():
                            raise LookupError("no room for the picture in a mirror: the game stops here (C2:0CBF)")
                        self.put(line, y, 0, depth - 32, line >> 8 & 1 | flags)
                        flags |= 0x40
                        if tile & 0x10:
                            tile += 0x10
                        self.sprites[-1] = self.sprites[-1][:2] + (tile & 0xFF | low << 8,) + self.sprites[-1][3:]
                    line, tile = line + dx & 0xFFFF, tile - 2
                y = y + dy & 0xFFFF
        if self.r[0x0D] & 0x10:
            height = self.r[0x07]
            y = top + height & 0xFFFF
            if outside(y):
                return
            x, flags = left - (height >> 1) & 0xFFFF, None
            flags, n = x >> 8 & 1 | 0x82, self.r[0x0A]
            for k in range(n + 1):
                if not self.take():
                    break
                shadow = word(self.f.rom, to_off(SHADOWS) + 2 * (n + k))
                self.put(x, y, shadow | (attr & 0xF0 | 0x0E) << 8, self.r[0x0B] - 8, flags)
                flags, x = flags | 0x40, x + 16 & 0xFFFF

    def stretched(self, address, attr, w, h, x, y):
        """Object_DrawStretched: a line of the sprite takes line n * scale / 256 of the picture."""
        scale, depth0 = word(self.r, 0x15), self.r[0x0B]
        x, step = x - 8 * (w - 1), 16
        if attr & 0x20:
            x, step = x + 16 * (w - 1), -16
        attr, tile, flags, depth = attr << 1 & 0xFF, self.place(), x >> 8 & 1 | 0x82, depth0
        for column in range(w):
            if self.count & 0x80:
                return
            size, o = 0x80 * w * h, to_off(address)
            data = self.f.tiles(address, 4 * w * h) + bytes(self.f.rom[o + size:o + size + 0x100])      # a large step reads a little too far
            made, at, line, lower, left, lines, k = [], 0x80 * column, 0, False, h, 0, 16
            while left:
                if k == 16:
                    if tile & 0x10:
                        tile += 0x10
                    if not self.take():
                        raise LookupError("no room for a scaled picture: the game stops here (C2:1017)")
                    made.append((x, tile, flags))
                    flags |= 0x40
                    four = [bytearray(32) for _ in range(4)]
                    self.copies += 1
                    k = 0
                n = at + 2 * (line >> 8)
                for i, to in enumerate((0, 16)):            # two bit planes and two more
                    for side in (0, 1):
                        q = to + 2 * (k & 7)
                        four[side + 2 * (k >> 3)][q:q + 2] = data[n + 32 * side + 16 * i:][:2]
                k, lines, line = k + 1, lines + 1, line + scale
                if not lower and line >> 8 >= 8:
                    at, lower = at + 0x30, True
                elif lower and line >> 8 >= 16:
                    at, left, line, lower = at + 0x80 * w - 0x30, left - 1, line - 0x1000, False
                if k == 16 or not left:
                    for i, t in enumerate((tile, tile + 1, tile + 16, tile + 17)):
                        self.tiles[t] = bytes(four[i])
                    tile += 2
            pieces = len(made)
            last = lines - 16 * (pieces - 1)
            line_y = y - ((pieces - 1) * 16 + last - 16) & 0xFFFF
            depth, left = depth + 2 * pieces & 0xFF, pieces
            for x0, t, f in made:
                a = t | attr << 8
                if outside(line_y):
                    self.sprites.append((x0 & 0xFF, 0xE1, a, None, f))
                else:
                    self.put(x0, line_y, a | (0x3000 if left >= 4 else 0), depth, f)
                line_y, depth, left = line_y + 16 & 0xFFFF, depth - 2 & 0xFF, left - 1
            x = x + step & 0xFFFF

    def drawn(self, name, x, y, count, high):
        """Sprites_DrawList and Sprites_DrawBytes."""
        address = name
        items = self.f.lists[address]
        data, flags = self.f.built[items.name], 0x82
        if items.counted:
            rows, at, depth = data[0], 2, data[1]
        else:
            rows, at, depth = count, 0, None
            if items.name == "Machine_Part1Sprites":
                data += self.f.built["Machine_Part3Sprites"]            # it says four and has one
        for k in range(rows):
            dx, dy, tile = (word(data, at + 6 * k + 2 * i) for i in range(3))
            if items.counted and self.count == 0x80:
                return
            px, py = x + dx & 0xFFFF, y + dy & 0xFFFF
            if 0xF8 <= px < 0xFFF8 or 0xE0 <= py < 0xFFF0:
                continue
            if items.counted:
                self.put(px, py, tile, depth, px >> 8 & 1 | flags)
                flags |= 0x40
            else:
                self.put(px, py, tile & 0xFF | high << 8, tile >> 8, px >> 8 & 1 | flags)
            self.count += 1


def order(sprites):
    """Sprites_BuildList: the 544 bytes for OAM."""
    levels, last = collections.defaultdict(list), None
    for x, y, tile, depth, flags in sprites:
        if last is None or not flags & 0x40:
            last = [(x, y, tile, flags)]
            levels[((y + 16 & 0xFF) >> 2) + depth & 0xFF].append(last)
        else:
            last.append((x, y, tile, flags))
    low, high = bytearray(), []
    for level in range(127, -1, -1):
        for group in reversed(levels.get(level, [])):
            for x, y, tile, flags in group:
                low += bytes([x, y, tile & 0xFF, tile >> 8])
                high.append(flags & 3)
    return bytes(low), high


def entries(oam):
    """The sprites of OAM up to the last that is not below the picture."""
    return [(oam[4 * n], oam[4 * n + 1], word(oam, 4 * n + 2), oam[512 + n // 4] >> 2 * (n % 4) & 3) for n in range(128)]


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
local step, calls, kept, from, made = 0, nil, nil, 0, 0
local function now() return emu.getState()["ppu.frameCount"] end
local function on(pc, fn) emu.addMemoryCallback(fn, emu.callbackType.exec, pc, pc, emu.cpuType.snes, mem) end
on(0xC1FD44, function()
  if kept then
    out:write(kept, string.pack("<I2", math.min(now() - made, 999)), block(0, 544, emu.memType.snesSpriteRam), block(0xC000, 0x2000, emu.memType.snesVideoRam), block(0, 512, emu.memType.snesCgRam))
    out:flush()
    kept = nil
  end
  step = step + 1
  calls = nil
  if step % EVERY == 0 then calls, from = {}, w(0x7E1380) end
end)
local function call(kind, a, data)
  calls[#calls + 1] = string.pack("<BI2I2I2BBBBBBBB", kind, a, w(0x7E0020), w(0x7E0022), b(0x7E13B1), b(0x7E13AF), b(0x7E1431), b(0x7E1432), b(0x7E13CC), b(0x7E139C), b(0x7E1470), b(0x7E13B0)) .. data
end
on(0xC203B4, function()
  if not calls then return end
  local x = emu.getState()["cpu.x"]
  call(0, x, block(0x7E0000 + x, 80, mem))
end)
local function list(kind)
  return function()
    if calls then call(kind, w(0x7E0010), string.pack("<BB", b(0x7E0002), b(0x7E0006)) .. string.rep("\0", 78)) end
  end
end
on(0xC65ECC, list(1))
on(0xC6515E, list(2))
on(0xC20187, function()
  if not calls then return end
  kept = "STEP" .. string.pack("<I4I2I2I2I2", step, from, w(0x7E1380), b(0x7E13B1), #calls) .. block(0x7E2F00, 768, mem) .. table.concat(calls)
  calls, made = nil, now()
end)
"""


EMULATOR = None


def own_folder(path):
    """In each process of a run: everything goes to the folder of the run."""
    global OUT
    OUT = path


def begin_run(command):
    """A new folder for this run, so that several can go at the same time; what finished runs of the command have left is taken away."""
    for old in glob.glob(os.path.join(OUT, command + "_*")):
        if os.path.exists(os.path.join(old, "finished")) or time.time() - os.path.getmtime(old) > 86400:
            shutil.rmtree(old, ignore_errors=True)
    path = os.path.join(OUT, "%s_%d" % (command, os.getpid()))
    shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path)
    own_folder(path)


def end_run():
    with open(os.path.join(OUT, "finished"), "w"):
        pass
    print("what was written: %s" % OUT.replace("\\", "/"))


def emulator(rom):
    """The one emulator of this process: its library can be started only once."""
    global EMULATOR
    from snesdis.emu import jobs, mesen
    if EMULATOR is None:
        home = os.path.abspath(os.path.join(OUT, "home%d" % os.getpid()))
        shutil.rmtree(home, ignore_errors=True)
        EMULATOR = mesen.Mesen(home)
        jobs.use_rom(os.path.abspath(rom))
        EMULATOR.load(os.path.abspath(rom))
    return EMULATOR


def play(job, rom, out, source):
    """Runs a job with a script beside it; what the script has written."""
    from snesdis.emu import jobs
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    log, m, sid = os.path.join(out, "steps.bin"), emulator(rom), []

    def begin(m_, _f, _w):
        if not sid:                                       # the job loads the ROM anew, and with it the scripts are gone
            sid.append(m_.load_script("actorview", "local OUT_PATH = %s\n%s" % (json.dumps(os.path.abspath(log).replace("\\", "/")), source)))
    jobs.run_job(m, job, timeout=900, on_frame_extra=begin)
    text = m.script_log(sid[0])
    if "rror" in text:
        raise RuntimeError(text)
    m.load(os.path.abspath(rom))                          # closes the file of the script
    with open(log, "rb") as f:
        return f.read()


HEAD, CALL = 16, 15 + RECORD


def steps(data):
    at = 0
    while at + HEAD <= len(data):
        if data[at:at + 4] != b"STEP":
            raise RuntimeError("the script lost its place")
        number, here, after, count, n = int.from_bytes(data[at + 4:at + 8], "little"), *(word(data, at + k) for k in (8, 10, 12, 14))
        end = at + HEAD + 768 + n * CALL + 2 + OAM + SPRITE_TILES + CGRAM
        if end > len(data):
            return
        at += HEAD
        small, at, calls = data[at:at + 768], at + 768, []
        for _ in range(n):
            c = data[at:at + CALL]
            calls.append({"kind": c[0], "address": word(c, 1), "x": word(c, 3), "y": word(c, 5), "count": c[7], "copies": c[8], "quarter": c[9],
                          "quarter_place": c[10], "mirror": c[11], "bright": c[12], "lift": c[13], "frame": c[14], "record": c[15:]})
            at += CALL
        later, at = word(data, at), at + 2
        yield {"step": number, "map": here, "after": after, "later": later, "count": count, "small": [small[6 * k:6 * k + 6] for k in range(count)], "calls": calls,
               "oam": data[at:at + OAM], "vram": data[at + OAM:at + OAM + SPRITE_TILES], "cgram": data[at + OAM + SPRITE_TILES:end]}
        at = end


def compare(files, s):
    """[(what, picture or list, sprites, tiles, what is wrong or "")], and the sprites and tiles of the files."""
    out, all_, known = [], [], 0
    for c in s["calls"]:
        f, r = Frame(files, c), c["record"]
        try:
            if c["kind"] == 0:
                name = "picture %d" % r[8]
                f.object(c["address"], r, c["x"], c["y"])
            else:
                address = 0xC60000 | c["address"]
                name = files.lists[address].name if address in files.lists else "list $%06X" % address
                f.drawn(address, c["x"], c["y"], r[0], r[1])
        except LookupError as e:
            out.append((c["kind"], name, 0, 0, str(e)))
            continue
        wrong = ""
        for k, (x, y, tile, depth, flags) in enumerate(f.sprites, c["count"]):
            got = s["small"][k] if k < len(s["small"]) else None
            want = bytes([x, y, tile & 0xFF, tile >> 8, got[4] if depth is None and got else depth or 0, flags])
            if got != want and not wrong:
                wrong = "sprite %d is %s and not %s" % (k - c["count"], got.hex() if got else "not there", want.hex())
        for t, bytes_ in f.tiles.items():
            if s["vram"][32 * t:32 * t + 32] != bytes_ and not wrong:
                wrong = "tile $%02X in VRAM is another" % t
        known += len(f.sprites)
        all_.append(f)
        out.append((c["kind"], name, len(f.sprites), len(f.tiles), wrong))
    return out, all_, known


def oam_wrong(s):
    """The order in OAM as Sprites_BuildList makes it of smallSprites."""
    low, high = order([(e[0], e[1], word(e, 2), e[4], e[5]) for e in s["small"]])
    got = entries(s["oam"])
    for n in range(len(low) // 4):
        want = low[4 * n], low[4 * n + 1], word(low, 4 * n + 2), high[n]
        if got[n] != want:
            return "sprite %d in OAM is %s and not %s" % (n, got[n], want)
    return "" if all(y >= 0xE0 for _x, y, _w, _h in got[len(low) // 4:]) else "more sprites in OAM"


def colours(cgram):
    return [tuple(c << 3 | c >> 2 for c in (v & 31, v >> 5 & 31, v >> 10 & 31)) for v in (word(cgram, 2 * i) for i in range(256))]


def raster(sprites, tile_of):
    """{(x, y): colour number in CGRAM}; the first sprite lies in front."""
    out = {}
    for x, y, tile, high in reversed(sprites):
        size, x = 16 if high & 2 else 8, signed(x | (high & 1) << 8, 9)
        for k in range(4 if size == 16 else 1):
            data = tile_of((tile & 0x1FF) + (0, 1, 16, 17)[k])
            if data is None:
                continue
            px = tiles.decode_tile("4", data, 0)
            for j in range(64):
                if px[j]:
                    a, b = k % 2 * 8 + j % 8, k // 2 * 8 + j // 8
                    a, b = size - 1 - a if tile & 0x4000 else a, size - 1 - b if tile & 0x8000 else b
                    out[x + a, (y + b) & 0xFF] = 128 + (tile >> 9 & 7) * 16 + px[j]
    return out


def screens(s, frames):
    """The screen with the tiles of the files, and with those of VRAM; only sprites that Object_Draw made."""
    mine = {}
    for f in frames:
        mine.update(f.tiles)
    shown = [e for e in entries(s["oam"]) if e[1] < 0xE0 or e[1] >= 0xF0]
    shown = [e for e in shown if e[2] & 0x1FF in mine]
    return raster(shown, mine.get), raster(shown, lambda t: s["vram"][32 * t:32 * t + 32] if t in mine else None)


def write_screens(path, pictures, cgram):
    pal, across = colours(cgram), 256 * len(pictures)
    pixels = bytearray(across * 224)
    for n, seen in enumerate(pictures):
        for (x, y), v in seen.items():
            if 0 <= x < 256 and y < 224:
                pixels[y * across + 256 * n + x] = v
    png.write(path, across, 224, bytes(pixels), [(40, 40, 60)] + pal[1:])


FILES = None


def files_of(rom, top):
    global FILES
    if FILES is None:
        with open(rom, "rb") as f:
            FILES = Files(top, f.read())
    return FILES


def one_map(spec, rom, top, every):
    files, out = files_of(rom, top), os.path.join(OUT, spec["id"])
    seen, why, count, best = collections.Counter(), collections.Counter(), collections.Counter(), None
    for s in steps(play(spec, rom, out, "local EVERY = %d\n%s" % (every, LUA))):
        if s["map"] >= 0x400:
            continue
        if s["after"] != s["map"] or s["later"] > 3:       # the list was made for the next map, or another screen came in between
            count["frames of a change"] += 1
            continue
        count["frames"] += 1
        count["most sprites"] = max(count["most sprites"], s["count"])
        rows, frames, known = compare(files, s)
        for kind, name, sprites, tiles_, wrong in rows:
            seen[kind, name, not wrong] += 1
            count["sprites"] += sprites
            count["tiles"] += tiles_
            if wrong:
                why["map %04X, %s: %s" % (s["map"], name, wrong)] += 1
        count["other sprites"] += s["count"] - known
        wrong = oam_wrong(s)
        count["OAM exact" if not wrong else "OAM not"] += 1
        if wrong:
            why["map %04X: %s" % (s["map"], wrong)] += 1
        a, b = screens(s, frames)
        same = sum(b.get(p) == v for p, v in a.items())
        count["pixels"] += same
        count["other pixels"] += len(a) - same + sum(p not in a for p in b)
        if best is None or len(a) > best[0]:
            best = len(a), a, b, s["cgram"]
    if best:
        write_screens(os.path.join(out, "screen.png"), best[1:3], best[3])
    os.remove(os.path.join(out, "steps.bin"))
    return spec["id"], seen, why, count


def in_blocks(a, function, *rest):
    """function(job, ...) for each map in processes of their own; a new pool for each 64, because a process keeps what the emulator took."""
    todo = jobs_of(a.names, a.frames)
    for at in range(0, len(todo), 64):
        block = todo[at:at + 64]
        with cf.ProcessPoolExecutor(a.jobs, initializer=own_folder, initargs=(OUT,)) as pool:
            yield from list(pool.map(function, block, *([v] * len(block) for v in rest)))
        for home in glob.glob(os.path.join(OUT, "home*")):
            shutil.rmtree(home, ignore_errors=True)


def jobs_of(maps, frames, ids=None):
    """The jobs of the maps from tools/emu/joblists: a way in, walks, talks."""
    all_ = {}
    for name in ("maps_a", "maps_b", "maps_c"):
        with open(os.path.join(ROOT, "tools", "emu", "joblists", name + ".jsonl"), encoding="utf-8") as f:
            for line in f:
                j = json.loads(line)
                if j["id"].startswith("map_") and len(j["id"]) == 8:
                    all_[int(j["id"][4:], 16)] = j
    want = sorted(all_) if maps == ["all"] else [int(m, 16) for m in maps] or sorted(all_)[::len(all_) // 64][:64]
    missing = [m for m in want if m not in all_]
    if missing:
        raise SystemExit("actorview: there is no job for map %04X" % missing[0])
    out = []
    for m in want:
        j = dict(all_[m])
        j.pop("require", None)
        out.append({**j, "frames": frames or j["frames"]})
    return out


def run_maps(a, rom, top):
    seen, why, count, bad = collections.Counter(), collections.Counter(), collections.Counter(), 0
    for _id, x, y, z in in_blocks(a, one_map, rom, top, a.every):
        most = max(count["most sprites"], z["most sprites"])
        seen, why, count = seen + x, why + y, count + z
        count["most sprites"] = most
    for kind, what in enumerate(("pictures", "lists (C6:5ECC)", "lists (C6:515E)")):
        good, not_ = (sum(v for (k, _n, ok), v in seen.items() if k == kind and ok == w) for w in (True, False))
        names = {n for (k, n, _ok) in seen if k == kind}
        print("%-16s drawn %6d, exact %6d, not %4d; %3d different ones" % (what, good + not_, good, not_, len(names)))
        bad += not_
    print("; ".join("%s %d" % (k, count[k]) for k in ("frames", "frames of a change", "sprites", "tiles", "other sprites", "OAM exact", "OAM not", "pixels", "other pixels", "most sprites")))
    for text, n in why.most_common(20):
        print("%6d  %s" % (n, text))
    return int(bool(bad or count["OAM not"]))


# -- how they go

WALK_LUA = r"""
local out = assert(io.open(OUT_PATH, "wb"))
local mem = emu.memType.snesMemory
local function b(a) return emu.read(a, mem) end
local function w(a) return b(a) + 256 * b(a + 1) end
local function on(pc, fn) emu.addMemoryCallback(fn, emu.callbackType.exec, pc, pc, emu.cpuType.snes, mem) end
local function block(from, count)
  local v = {}
  for i = 0, count - 1, 4 do v[#v + 1] = string.pack("<I4", emu.read32(from + i, mem) & 0xFFFFFFFF) end
  return table.concat(v)
end
local changed, numbers, running = true, true, false
emu.addMemoryCallback(function() changed = true end, emu.callbackType.write, 0x7E9E4B, 0x7EAE4A, emu.cpuType.snes, mem)
emu.addMemoryCallback(function() numbers = true end, emu.callbackType.write, 0x7FCF00, 0x7FD0FF, emu.cpuType.snes, mem)
local function state(mark)
  local list = {}
  for i = 0, 47 do
    if b(0x7E2000 + 80 * i) ~= 0 then list[#list + 1] = string.char(i) .. block(0x7E2000 + 80 * i, 80) end
  end
  out:write(mark, string.pack("<I2I2I2I2I2I2I2I2I2I2I2BBBBBBBBBI2I2I2I2BB", w(0x7E1380), w(0xA6), w(0xA2), w(0x93), w(0x97), w(0x7E145E), w(0x8C), w(0x8E),
    w(0x7E1326), w(0x7E1328), 0, b(0x90), b(0x7E137D), b(0x7E137E), b(0x7E13B4), b(0x7E145D), b(0x7E13B0), b(0x7E130B), b(0x7E130E), b(0x7E133C),
    16 * w(0x7E1332) + b(0x7E130C), 16 * w(0x7E1334) + b(0x7E130F), w(0x7E1346), w(0x7E1348), b(0x7E133E), #list), table.concat(list))
end
on(0xC1FD44, function()
  if changed then out:write("GRND", block(0x7E9E4B, 4096)); changed = false end
  if numbers then out:write("NUMB", block(0x7FCF00, 512)); numbers = false end
  running = true
  state("OPEN")
end)
local function random()
  local s = emu.getState()
  if running then out:write("RAND", string.pack("<I2B", s["cpu.x"], s["cpu.a"] & 255)) end
end
on(0xC8D4DE, function()                                     -- Window_Close lets the speaker go
  if running then out:write("FREE", string.pack("<I2B", emu.getState()["cpu.x"], b(0x7E13C8))) end
end)
on(0xC67089, function() if running then out:write("LOAD") end end)
on(0xC6E07E, random)
on(0xC6E087, random)
on(0xC1FD95, function()
  if running then state("DONE") end
  running = false
end)
"""
STATE_FORM = "<11H9B4H2B"
STATE_NAMES = ("map", "buttons", "pressed", "yes", "menu", "ignored", "step", "held", "speed_x", "speed_y", "_", "left", "script", "scene", "window", "fast",
               "frame", "moved_x", "moved_y", "width", "centre_x", "centre_y", "camera_x", "camera_y", "height", "n")


def walk_frames(data):
    """[(state at the start, records, state at the end, records)] with kinds of ground, numbers and random numbers in the first."""
    at, kinds, numbers, opened, drawn, let_go, loaded, size = 0, None, None, None, {}, {}, False, struct.calcsize(STATE_FORM)
    while at + 4 <= len(data):
        mark, at = data[at:at + 4], at + 4
        if mark == b"GRND":
            kinds, at = data[at:at + 4096], at + 4096
        elif mark == b"NUMB":
            numbers, at = struct.unpack("<256H", data[at:at + 512]), at + 512
        elif mark == b"RAND":
            x, v = struct.unpack("<HB", data[at:at + 3])
            drawn.setdefault((x - 0x2000) // RECORD, []).append(v)
            at += 3
        elif mark == b"FREE":
            x, v = struct.unpack("<HB", data[at:at + 3])
            let_go[(x - 0x2000) // RECORD] = v
            at += 3
        elif mark == b"LOAD":
            loaded = True
        elif mark in (b"OPEN", b"DONE"):
            if at + size > len(data):
                return
            o = dict(zip(STATE_NAMES, struct.unpack(STATE_FORM, data[at:at + size])))
            at += size
            records = bytearray(RECORD * 48)
            for _ in range(o["n"]):
                records[RECORD * data[at]:RECORD * data[at] + RECORD] = data[at + 1:at + 1 + RECORD]
                at += 1 + RECORD
            if mark == b"OPEN":
                o.update(kinds=kinds, numbers=numbers)
                opened, drawn, let_go, loaded = (o, bytes(records)), {}, {}, False
            else:
                yield {**opened[0], "random": drawn, "let_go": let_go, "loaded": loaded}, opened[1], o, bytes(records)
        else:
            raise RuntimeError("the script lost its place")


def one_walk(spec, rom, top):
    import actorsteps as S
    files, out = files_of(rom, top), os.path.join(OUT, spec["id"])
    tables = {n: files.built[n] for n in ("Person_StepFrames", "Object_FloatHeights")}
    tables["Animations"], tables["Animation_Steps"] = files.built["animations"], files.built["steps"]
    count, why, taken, runs = collections.Counter(), collections.Counter(), collections.Counter(), {}
    longest, moved, w, last = collections.Counter(), collections.Counter(), None, None
    for o, before, end, after in walk_frames(play(spec, rom, out, WALK_LUA)):
        if o["map"] >= 0x400 or o["map"] != end["map"] or o["loaded"]:
            w = None
            continue
        if w is None or last[0]["map"] != o["map"]:
            w, runs = S.Walk(tables, before, o), {}
            count["maps"] += 1
        else:                                             # only what has changed since the end of the last frame is given to the model
            for k in range(0, len(before), RECORD):
                if before[k:k + RECORD] != last[1][k:k + RECORD]:
                    count["records changed from outside"] += 1
                    for j in range(k, k + RECORD):
                        if before[j] != last[1][j]:
                            w.r[j] = before[j]
            if any(o[n] != last[0][n] for n in ("left", "step", "held", "centre_x", "centre_y")):
                w.take_player(o)
                count["steps of the player changed from outside"] += 1
        try:
            handed = w.frame({**o, "end": end, "camera_x": end["camera_x"], "camera_y": end["camera_y"]}, after)
        except AssertionError as e:
            why["%s, map %04X: %s" % (spec["id"], o["map"], e)] += 1
            count["wrong"] += 1
            w, last = None, (end, after)
            continue
        for n in range(48):
            r = after[RECORD * n:RECORD * n + RECORD]
            if r[0] not in (0x0C, 0x0D) or (r[0] == 0x0C) != (n == S.PLAYER):
                continue
            who = "player" if n == S.PLAYER else "persons"
            if n in handed:
                taken[who + ": " + handed[n]] += 1
                runs[n] = 0
                continue
            mine = w.r[RECORD * n:RECORD * n + RECORD]
            bad = [t for f, size, t in S.COMPARED if mine[f:f + size] != r[f:f + size]]
            count[who] += 1
            count[who + " moving"] += r[1:7] != before[RECORD * n + 1:RECORD * n + 7]
            if bad:
                count["wrong"] += 1
                why["%s, map %04X slot %d steps %d frame %d: %s" % (spec["id"], o["map"], n, r[S.STEPS], o["frame"], ", ".join(bad))] += 1
                w.r[RECORD * n:RECORD * n + RECORD] = r
                runs[n] = 0
                if n == S.PLAYER:
                    w.take_player(end)
            else:
                runs[n] = runs.get(n, 0) + 1
                longest[who] = max(longest[who], runs[n])
        last = end, after
    os.remove(os.path.join(out, "steps.bin"))
    return spec["id"], count, why, taken, longest


def run_walk(a, rom, top):
    count, why, taken, longest = (collections.Counter() for _ in range(4))
    for _id, c, y, t, l in in_blocks(a, one_walk, rom, top):
        count, why, taken = count + c, why + y, taken + t
        longest |= l
    for who in ("player", "persons"):
        print("%-8s %7d places told, %6d of them of one that moves; the longest run without help %d frames" % (who, count[who], count[who + " moving"], longest[who]))
    print("%d wrong; %d maps; %d records changed from outside, the step of the player %d times" % (
        count["wrong"], count["maps"], count["records changed from outside"], count["steps of the player changed from outside"]))
    for t, n in taken.most_common():
        print("%7d taken from the game, %s" % (n, t))
    for t, n in why.most_common(20):
        print("%7d  %s" % (n, t))
    return int(bool(count["wrong"]))


# -- from the files alone

def picture(files, number):
    """The poses side by side: width, height, pixels of the sheet."""
    rows = []
    for address, turned, w, h in files.pictures[number][1]:
        r, seen = bytearray(RECORD), {}
        r[8], r[0x0C], r[0x0D] = number, len(rows), 8
        f = Frame(files, dict.fromkeys(("count", "copies", "quarter", "quarter_place", "mirror", "bright", "lift", "frame"), 0))
        f.object(0, bytes(r), 100, 100)
        seen = raster([(x, y, t, fl & 3) for x, y, t, _d, fl in f.sprites], f.tiles.get)
        rows.append({(x - 100 + 32, y - 100 + 48): v for (x, y), v in seen.items()})
    return rows


def draw(files, number, path):
    rows, cell, across = picture(files, number), (80, 72), 8
    height = -(-len(rows) // across) * cell[1]
    pixels = bytearray(cell[0] * across * height)
    for n, seen in enumerate(rows):
        for (x, y), v in seen.items():
            pixels[(n // across * cell[1] + y) * cell[0] * across + n % across * cell[0] + x] = v & 15
    png.write(path, cell[0] * across, height, bytes(pixels), [(40, 40, 60)] + [(17 * i,) * 3 for i in range(1, 16)] + [(0, 0, 0)] * 240)
    print("%s: %d poses of picture %d, 8 in a row; grey, the colours come from the map" % (path, len(rows), number))


def check(files):
    empty, poses = [], 0
    for n in files.pictures:
        for k, seen in enumerate(picture(files, n)):
            poses += 1
            if not seen:
                empty.append("%d/%d" % (n, k))
    lists = 0
    for address, l in files.lists.items():
        if l.columns == L.XYT or l.columns == L.XYB:
            f = Frame(files, dict.fromkeys(("count", "copies", "quarter", "quarter_place", "mirror", "bright", "lift", "frame"), 0))
            f.drawn(address, 128, 112, l.rows, 0)
            lists += 1
    print("actorview check: %d poses of %d pictures and %d lists can be drawn; %d poses are empty: %s" % (poses, len(files.pictures), lists, len(empty), ", ".join(empty)))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("draw", "check", "maps", "walk"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--every", type=int, default=8)
    ap.add_argument("--frames", type=int)
    ap.add_argument("--rom")
    ap.add_argument("--tree", default=os.path.dirname(A.assets_dir()))
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    rom = a.rom or os.path.join(ROOT, "baserom.sfc")
    if a.command in ("maps", "walk"):
        begin_run(a.command)
        bad = (run_maps if a.command == "maps" else run_walk)(a, rom, a.tree)
        end_run()
        return bad
    files = files_of(rom, a.tree)
    if a.command == "check":
        return check(files)
    os.makedirs(OUT, exist_ok=True)
    draw(files, int(a.names[0], 0), a.names[1] if len(a.names) > 1 else os.path.join(OUT, "picture%03d.png" % int(a.names[0], 0)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
