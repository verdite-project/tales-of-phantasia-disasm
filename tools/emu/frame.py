"""What one frame of the game does, in the order in which it happens: the calls of the loop, the interrupts, DMA, HDMA and the picture register.

    python tools/emu/frame.py map|world|menu|battle|scene [--frames 1] [--at N] [--rom ROM] [--poke C7:F999=28,..]
    python tools/emu/frame.py pad [--rom ROM] [--poke ...]

It plays from a start state (docs/emulator-runs.md) and prints the frames behind the frame N, first the mode of the picture and its places in the video memory (words). Each line: line of the picture, what happens, its name in the database.
A call is a JSR or JSL in the loop itself; what is called from there is not shown. A line `dma` shows what one channel sends: from, how many bytes, where to; copies to work RAM that follow each other are one line.
An `hdma` line shows the channels that are switched on, each with its table and its register. `scene` is scene 23, the only one that switches the NMI on. `pad` holds one button after the other
for 60 frames and prints in which of them it counts as pressed (pad1Fresh).
`--poke` plays a copy of the ROM with these bytes changed. See docs/engine.md.
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT, os.path.join(ROOT, "toolkit")]

LOOPS = {"game": (0xC7F73A, 0xC7F84C), "battle": (0xC10000, 0xC10C5D)}         # Game_Run from its first frame on; Battle_Run and what it calls to send
MARKS = {0xC00000: "NMI", 0xC00166: "IRQ", 0xC0019F: "end of the IRQ", 0xC002EA: "end of the IRQ", 0xC7F73A: "---- a new turn of the loop"}
STATES = "build/cmp/states/base/%s.mss"
KEYS = {"profile": "keys", "set": "forced"}
JOBS = {
    "map": (dict(state=STATES % "party", action={"warp": "0032", "at": [7, 13], "face": 0}), 400),
    "world": (dict(state=STATES % "world"), 60),
    "menu": (dict(state=STATES % "party", profile_opt={"keys": "X", "gap": 120, "stop": 1}, **KEYS), 200),
    "battle": (dict(state=STATES % "party", action={"battle": "4"}), 500),
    "scene": (dict(state=STATES % "party", action={"script": "01C0190047FF01C0180001FF01C01500FFFF01C0160000FF", "warp": "0401", "at": [180, 240], "face": 0}), 400),
}
BUTTONS = {"Down": 0x0400, "Left": 0x0200, "R": 0x0010, "Y": 0x4000, "B": 0x8000, "X": 0x0040}
TO = {0x04: "OAM", 0x18: "VRAM", 0x19: "VRAM high", 0x22: "CGRAM", 0x80: "WRAM"}

LUA = """
local out = assert(io.open(OUT_PATH, "wb"))
local cpu, on, vram = emu.memType.snesMemory, false, 0
local function line() return emu.getState()["ppu.scanline"] end
local function say(...) if on then out:write(line(), " ", table.concat({...}, " "), "\\n") end end
local function word(a) return emu.read(a, cpu) | emu.read(a + 1, cpu) << 8 end
local frame = 0
emu.addEventCallback(function() frame = frame + 1; on = frame >= FROM and frame < FROM + COUNT; say("frame", frame)
  if frame == FROM then
    local s = emu.getState()
    local t = {s["ppu.bgMode"], s["ppu.oamBaseAddress"]}
    for i = 0, 3 do for _, k in ipairs({"tilemapAddress", "chrAddress"}) do t[#t + 1] = s["ppu.layers[" .. i .. "]." .. k] end end
    say("picture", table.unpack(t))
  end
end, emu.eventType.startFrame)
for _, r in ipairs({LOOP_RANGES}) do
  emu.addMemoryCallback(function(a)
    local op = emu.read(a, cpu)
    if op == 0x20 then say("call", (a & 0xFF0000) | word(a + 1)) elseif op == 0x22 then say("call", word(a + 1) | emu.read(a + 3, cpu) << 16) end
  end, emu.callbackType.exec, r[1], r[2])
end
for _, a in ipairs({MARK_LIST}) do emu.addMemoryCallback(function() say("mark", a) end, emu.callbackType.exec, a) end
local low, high = 0, 0
for bank = 0, 0xFF do if bank & 0x40 == 0 then
  local b = bank << 16
  emu.addMemoryCallback(function(_, v) low = v end, emu.callbackType.write, b | 0x2116)
  emu.addMemoryCallback(function(_, v) high = v end, emu.callbackType.write, b | 0x2117)
  emu.addMemoryCallback(function(_, v) say("bright", v) end, emu.callbackType.write, b | 0x2100)
  emu.addMemoryCallback(function(_, v) say("nmitimen", v) end, emu.callbackType.write, b | 0x4200)
  emu.addMemoryCallback(function(_, v)
    for c = 0, 7 do if v >> c & 1 == 1 then
      local r = 0x4300 + 16 * c
      say("dma", c, emu.read(r, cpu), emu.read(r + 1, cpu), word(r + 2) | emu.read(r + 4, cpu) << 16, word(r + 5), low | high << 8)
    end end
  end, emu.callbackType.write, b | 0x420B)
  emu.addMemoryCallback(function(_, v)
    say("hdmaen", v)
    for c = 0, 7 do if v >> c & 1 == 1 then
      local r = 0x4300 + 16 * c
      say("hdma", c, emu.read(r, cpu), emu.read(r + 1, cpu), word(r + 2) | emu.read(r + 4, cpu) << 16)
    end end
  end, emu.callbackType.write, b | 0x420C)
end end
emu.addEventCallback(function() out:close() end, emu.eventType.scriptEnded)
"""


def database():
    """{address: name} of all routines, [(first, last, name)] of the work RAM"""
    import glob
    names, ram = {}, []
    for p in sorted(glob.glob(os.path.join(ROOT, "db/modules/*/labels.txt")) + glob.glob(os.path.join(ROOT, "db/modules/*/ram.txt"))):
        for text in open(p, encoding="utf-8"):
            m = re.match(r"([0-9A-F]{2}):([0-9A-F]{4})\s+(\S+)\s+(\S+)(.*)", text)
            if not m:
                continue
            a = int(m[1] + m[2], 16)
            if p.endswith("ram.txt"):
                ram.append((a, a + int(m[3].replace("$", "0x"), 0) - 1, m[4], "in=" in m[5]))
            elif m[3] in ("routine", "entry"):
                names[a] = m[4]
    return names, sorted(ram, key=lambda r: (r[3], r[1] - r[0]))


def changed(rom, pokes):
    from snesdis.c816 import to_off
    with open(rom, "rb") as f:
        d = bytearray(f.read())
    for p in pokes.split(","):
        where, new = p.split("=")
        at, new = to_off(int(where.replace(":", ""), 16)), bytes.fromhex(new)
        d[at:at + len(new)] = new
    path = os.path.join(ROOT, "build", "emu", "poked.sfc")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(d)
    return path


def pad(rom):
    from snesdis.emu import mesen
    out = os.path.join(ROOT, "build", "emu", "frame_pad")
    os.makedirs(out, exist_ok=True)
    m = mesen.Mesen(os.path.join(out, "home"))
    m.load(os.path.abspath(rom), state=os.path.abspath(STATES % "party"))
    seen = {b: [] for b in BUTTONS}
    order = list(BUTTONS)

    def on_frame(m, frame):
        turn, n = divmod(frame, 120)
        if turn >= len(order):
            return True
        b = order[turn]
        w = m.wram()
        if (w[0xA4] | w[0xA5] << 8) & BUTTONS[b]:
            seen[b].append(n)
        m.set_input([b] if n < 60 else [])
        return False
    m.run(on_frame, 120 * len(order) + 10, timeout=300)
    m.close()
    for b, frames in seen.items():
        first = frames[0] if frames else 0
        print("%-6s %s" % (b, " ".join(str(n - first) for n in frames)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=list(JOBS) + ["pad"])
    ap.add_argument("--frames", type=int, default=1)
    ap.add_argument("--at", type=int, help="the first frame to be shown, from the start state on")
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--poke", default="", help="address=bytes, with commas between")
    a = ap.parse_args(argv)
    os.chdir(ROOT)
    if a.poke:
        a.rom = changed(a.rom, a.poke)
    if a.mode == "pad":
        return pad(a.rom)
    from snesdis.emu import jobs, mesen
    job, at = JOBS[a.mode]
    at = a.at or at
    out = os.path.join(ROOT, "build", "emu", "frame_" + a.mode)
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "events.txt").replace("\\", "/")
    m = mesen.Mesen(os.path.join(out, "home"))
    m.load(os.path.abspath(a.rom))
    jobs.use_rom(os.path.abspath(a.rom))
    head = "local OUT_PATH, FROM, COUNT = %s, %d, %d\n" % (json.dumps(path), at, a.frames)
    ranges = ", ".join("{%d, %d}" % r for r in LOOPS.values())
    sid = m.load_script("frame", head + LUA.replace("{LOOP_RANGES}", "{%s}" % ranges).replace("{MARK_LIST}", "{%s}" % ", ".join(map(str, MARKS))))
    jobs.run_job(m, dict(job, id="frame_" + a.mode, frames=at + a.frames + 2, require=[]), None, timeout=600)
    log = m.script_log(sid)
    m.remove_script(sid)
    m.close()
    for text in log.splitlines():
        if "rror" in text:
            print(text)
    names, ram = database()

    def name(x):
        return names.get(x, "%02X:%04X" % (x >> 16, x & 0xFFFF))

    def place(x):
        s = "%02X:%04X" % (x >> 16, x & 0xFFFF)
        if x >> 16 & 0x40 == 0 and x & 0xFFFF < 0x2000:
            x = 0x7E0000 | x & 0xFFFF
        hit = next((r for r in ram if r[0] <= x <= r[1] and not r[3] and (r[0] == x or r[1] - r[0] < 1024)), None)
        return s + (" (%s%s)" % (hit[2], " + %d" % (x - hit[0]) if x > hit[0] else "") if hit else "")
    wram = [0, 0, 0]                    # line, copies, bytes: the copies to work RAM in one line of text
    for text in list(open(path, encoding="utf-8")) + ["0 end"]:
        at, kind, *v = text.split()
        v = [int(x) for x in v]
        if kind == "dma" and v[2] == 0x80:
            wram = [wram[0] or at, wram[1] + 1, wram[2] + (v[4] or 65536)]
            continue
        if wram[1]:
            print("%4s     dma 0   %d times to WRAM, %d bytes" % tuple(wram))
            wram = [0, 0, 0]
        if kind == "end":
            break
        if kind == "frame":
            s = "==== frame %d" % v[0]
        elif kind == "picture":
            maps = ["BG%d map $%04X tiles $%04X" % (i + 1, v[2 + 2 * i], v[3 + 2 * i]) for i in range({0: 4, 1: 3}.get(v[0], 1))]
            s = "mode %d, sprites $%04X, %s" % (v[0], v[1], ", ".join(maps))
        elif kind == "mark":
            s = MARKS[v[0]]
        elif kind == "call":
            s = "  " + name(v[0])
        elif kind == "bright":
            s = "    picture off" if v[0] & 0x80 else "    brightness %d" % (v[0] & 15)
        elif kind == "nmitimen":
            s = "    NMITIMEN $%02X" % v[0]
        elif kind == "hdmaen":
            s = "    HDMAEN $%02X" % v[0]
        elif kind == "hdma":
            s = "      hdma %d  $21%02X  %s" % (v[0], v[2], place(v[3]))
        else:
            to = TO.get(v[2], "$21%02X" % v[2])
            s = "    dma %d   %d bytes  %s -> %s%s" % (v[0], v[4] or 65536, place(v[3]), to, " $%04X" % v[5] if to.startswith("VRAM") else "")
        print("%4s %s" % (at, s))


if __name__ == "__main__":
    main()
