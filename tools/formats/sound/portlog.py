"""What the main CPU orders from the sound CPU, and what that plays, from a run in the emulator without window or sound.

    python tools/formats/sound/portlog.py ROM INPUTS.inp [--frames N] [--state F.mss] [--notes [VOICE]] [--count] [--no-frames]
    python tools/formats/sound/portlog.py ROM INPUTS.inp --memory FRAME      compares sound memory with the program in the ROM

One line for each command: frame, command, ports 1 to 3, and how often the same command followed. A song or an effect has a
line of its own in front: its number and the address behind the call. What comes before the first of them is the upload of
the program. `--notes` adds a line for each key-on: voice of the
sound chip, slot of the sample, pitch register, volumes. `--count` prints only sums; `--no-frames` leaves the frames out,
to compare two games that do not need the same time.

A moved ROM works too, by the shift-map.tsv beside it. Its addresses are printed as they are there.
"""
import argparse
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packing                      # noqa: E402
import sounddriver as driver        # noqa: E402
import soundlayout as L             # noqa: E402
from snesdis import profile         # noqa: E402
from snesdis.c816 import to_off     # noqa: E402

ROOT = profile.current().root
ENTRIES = {0xC01FB7: "Sound_PlaySong", 0xC02828: "Sound_PlayEffect"}

LUA = """
local out = assert(io.open("%s", "w"))
local frame, dsp, regs, port = 0, 0, {}, {0, 0, 0, 0}
for i = 0, 127 do regs[i] = 0 end
local function read(a) return emu.read(a, emu.memType.snesMemory) end
emu.addMemoryCallback(function(address, value)
  local lo = address & 0xFFFF
  if lo < 0x2140 or lo > 0x2143 or (address & 0x400000) ~= 0 then return end
  port[lo - 0x213F] = value
  if lo == 0x2140 then out:write(string.format("C %%d %%d %%d %%d %%d\\n", frame, value, port[2], port[3], port[4])) end
end, emu.callbackType.write, 0x000000, 0xBFFFFF)
for _, entry in ipairs({%s}) do
  emu.addMemoryCallback(function(address)
    local s = emu.getState()
    local p = s["cpu.sp"]
    out:write(string.format("E %%d %%d %%d %%d\\n", frame, address, s["cpu.a"], read(p + 1) | read(p + 2) << 8 | read(p + 3) << 16))
  end, emu.callbackType.exec, entry, entry)
end
emu.addMemoryCallback(function(address, value)
  if address == 0xF2 then dsp = value & 0x7F return end
  if dsp > 127 then return end
  regs[dsp] = value
  if dsp ~= 0x4C or value == 0 then return end
  for v = 0, 7 do
    if value & (1 << v) ~= 0 then
      local r = v * 16
      out:write(string.format("K %%d %%d %%d %%d %%d %%d\\n", frame, v, regs[r + 4], regs[r + 2] | regs[r + 3] << 8, regs[r], regs[r + 1]))
    end
  end
end, emu.callbackType.write, 0xF2, 0xF3, emu.cpuType.spc, emu.memType.spcMemory)
emu.addEventCallback(function()
  frame = frame + 1
  if frame ~= %d then return end
  local t = {}
  for i = 0, 0xFFFF do t[#t + 1] = string.format("%%02X", emu.read(i, emu.memType.spcMemory)) end
  out:write("M " .. table.concat(t) .. "\\n")
end, emu.eventType.endFrame)
emu.addEventCallback(function() out:close() end, emu.eventType.scriptEnded)
"""


def moved(rom):
    """Function: address in the original -> its address in this ROM."""
    path = os.path.join(os.path.dirname(os.path.abspath(rom)), "shift-map.tsv")
    pieces = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.startswith("#") and line.strip():
                    pieces.append([int(x.replace(":", ""), 16) for x in line.split()[:3]])

    def forth(address):
        for a, b, new in pieces:
            if a <= address < b:
                return new + address - a
        return address
    return forth


def record(rom, inputs, frames, log, home, memory=0, state=None):
    """Plays the ROM and writes the log."""
    from snesdis.emu import inputs as inp
    from snesdis.emu import mesen
    src = inp.InputSource.from_file(inputs)
    forth = moved(rom)

    def pad():
        return inp.mask_to_names(src.next(None)[0] or 0)
    if os.path.isfile(log):
        os.remove(log)               # a script that does not start must not leave the log of the last run
    m = mesen.Mesen(home)
    m.load(os.path.abspath(rom))
    if state:
        m.load_state(os.path.abspath(state))
    m.load_script("ports", LUA % (log.replace("\\", "/"), ", ".join(str(forth(a)) for a in ENTRIES), memory))

    def on_frame(m_, _f):
        m_.set_input(pad())
        return False
    m.set_input(pad())
    m.run(on_frame, frames or src.total_frames(), timeout=600)
    m.close()


def commands():
    """{number: name} from the constants of the database, the one place that has them."""
    out = {}
    with open(os.path.join(ROOT, "db", "modules", "sound", "consts.txt"), encoding="utf-8") as f:
        for line in f:
            t = line.split()
            if len(t) >= 2 and t[0].startswith("SND_"):
                out[int(t[1].lstrip("$"), 16)] = t[0]
    return out


def compare_memory(rom, dump):
    """Sound memory against the blocks of the ROM -> number of different bytes."""
    with open(rom, "rb") as f:
        blocks, _start = driver.read_blocks(packing.unpack(f.read(), to_off(moved(rom)(L.DRIVER)))[0])
    bad = 0
    for at, data in blocks:
        wrong = [i for i, b in enumerate(data) if dump[at + i] != b]
        print("sound memory $%04X-$%04X: %d of %d bytes as in the ROM%s" % (at, at + len(data) - 1, len(data) - len(wrong), len(data),
              ", others at " + " ".join("$%04X" % (at + i) for i in wrong[:8]) if wrong else ""))
        bad += len(wrong)
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom")
    ap.add_argument("inputs")
    ap.add_argument("--frames", type=int)
    ap.add_argument("--state")
    ap.add_argument("--notes", nargs="?", const="all", metavar="VOICE")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--no-frames", action="store_true")
    ap.add_argument("--memory", type=int, default=0, metavar="FRAME")
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "emu", "portlog"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    log = os.path.join(a.out, "ports.log")
    record(a.rom, a.inputs, a.frames, log, os.path.join(a.out, "home"), a.memory, a.state)
    if not os.path.isfile(log):
        raise SystemExit("portlog: the script did not start")
    names, forth = commands(), moved(a.rom)
    entries = {forth(x): n for x, n in ENTRIES.items()}
    count, last, uploaded, sent = collections.Counter(), None, False, 0

    def flush():
        if last and not a.count:
            print("%s%-20s %02X %02X %02X%s" % ("" if a.no_frames else "%6d " % last[0], last[1], *last[2], " x%d" % last[3] if last[3] > 1 else ""))
    if a.memory:
        with open(log, encoding="utf-8") as f:
            return int(compare_memory(a.rom, bytes.fromhex([x for x in f if x.startswith("M")][0][2:])) > 0)
    with open(log, encoding="utf-8") as f:
        for line in f:
            t = line.split()
            v = [int(x) for x in t[1:]]
            front = "" if a.no_frames else "%6d " % v[0]
            if t[0] == "C" and not uploaded:        # the program itself, to the boot ROM of the sound CPU
                sent += 1
                continue
            if t[0] == "E" and not uploaded:
                uploaded = True
                print("the program goes up: %d writes to port 0" % sent)
            if t[0] == "C":
                name = names.get(v[1] & 0x7F, "$%02X" % (v[1] & 0x7F))
                count[name] += 1
                if last and last[1] == name:
                    last[3] += 1
                    continue
                flush()
                last = [v[0], name, v[2:5], 1]
                continue
            if t[0] == "K" and (a.notes is None or a.notes != "all" and v[1] != int(a.notes)):
                continue
            flush()
            last = None
            if t[0] == "E":
                what = "%s %0*X from %02X:%04X" % (entries[v[1]], 2 if "Song" in entries[v[1]] else 3, v[2] & (0xFF if "Song" in entries[v[1]] else 0xFFFF),
                                                   v[3] >> 16, (v[3] & 0xFFFF) + 1)
                count[what] += 1
                if not a.count:
                    print("%s== %s" % (front, what))
            elif not a.count:
                print("%s   voice %d slot %02X pitch %04X volume %02X %02X" % (front, *v[1:]))
    flush()
    for name, n in count.most_common() if a.count else ():
        print("%7d %s" % (n, name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
