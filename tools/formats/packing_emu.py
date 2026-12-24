"""Compare the unpacker of packing.py with the game's own, in the emulator.

    python tools/formats/packing_emu.py play [--inputs inputs/power_on.inp] [--rom ROM] [--list]
        play a ROM and look at work RAM each time the game has unpacked a block, or tile words or a layout from one (packing_forms.py)
    python tools/formats/packing_emu.py all
        every block, once to bank $7F and once to $7E: a copy of the ROM in which Reset jumps to a loop over all of them, put over the
        code of bank C1; the unpacker and the blocks are the original's
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [_ROOT, os.path.join(_ROOT, "toolkit"), HERE]

from snesdis import profile             # noqa: E402
from snesdis.c816 import canon, fa, to_off      # noqa: E402
import packed_list                      # noqa: E402
import packing                          # noqa: E402
import packing_forms                    # noqa: E402

ROOT = profile.current().root
UNPACK = packed_list.UNPACK             # A: bank of the block, Y: its address, data bank and X: where it goes
EXITS = (0xC7F54C, 0xC7F590, 0xC7F5AF, 0xC7F614, 0xC7F697)      # `plp : rtl`, with X behind the last byte
WORDS, WORDS_END = 0xC9D974, 0xC9DA42       # Packing_UnpackTileWords
LAYOUT_END = 0xC67945                       # Map_LoadLayout, its result at 7F:0000
RESET, LOOP = 0x40F01A, 0xC10000
DESTINATIONS = ((0x7F, 0x0000), (0x7E, 0x1000))

# block, destination, bytes written; then the bytes
LUA = """
local out = assert(io.open(OUT_PATH, "wb"))
local mem = emu.memType.snesWorkRam
local block, dest
emu.addMemoryCallback(function()
  local s = emu.getState()
  block = (s["cpu.a"] & 0xFF) << 16 | s["cpu.y"]
  dest = (s["cpu.dbr"] & 1) << 16 | s["cpu.x"]
end, emu.callbackType.exec, %d)
for _, at in ipairs({%s}) do
  emu.addMemoryCallback(function()
    if not block then return end
    local size = (emu.getState()["cpu.x"] - dest) & 0xFFFF
    local t = {}
    for i = 0, size - 1 do t[#t + 1] = string.char(emu.read(dest + i, mem)) end
    out:write(string.pack("<I4I4I4", block, dest, size), table.concat(t))
    block = nil
  end, emu.callbackType.exec, at)
end
-- the other forms: the block is the one whose address is still at $F1; bit 24 or 25 marks them
local function form(mark, at, size)
  local a = emu.read(0xF1, mem) | emu.read(0xF2, mem) << 8 | emu.read(0xF3, mem) << 16
  local t = {}
  for i = 0, size - 1 do t[#t + 1] = string.char(emu.read(at + i, mem)) end
  out:write(string.pack("<I4I4I4", a | mark << 24, at, size), table.concat(t))
end
local words, words_size
emu.addMemoryCallback(function()
  local s = emu.getState()
  local from = 0x10000 | s["cpu.y"]
  words = (s["cpu.dbr"] & 1) << 16 | s["cpu.x"]
  words_size = emu.read(from, mem) | emu.read(from + 1, mem) << 8
end, emu.callbackType.exec, %d)
emu.addMemoryCallback(function() form(1, words, words_size) end, emu.callbackType.exec, %d)
emu.addMemoryCallback(function() form(2, 0x10000, 0x3000) end, emu.callbackType.exec, %d)
emu.addEventCallback(function() out:close() end, emu.eventType.scriptEnded)
""" % (UNPACK, ", ".join(str(a) for a in EXITS), WORDS, WORDS_END, LAYOUT_END)


def loop_program(addresses):
    """Unpack one block after the other, all of them to 7F:0000 and then all to 7E:1000; then set $50 and wait."""
    count = 3 * len(addresses)
    code = bytearray(b"\xC2\x30\xA9\xFF\x01\x1B\xA9\x00\x00\x5B\x64\x50")       # rep #$30 ; stack at $01FF, direct page at 0 ; stz $50
    table = []                                                          # places of the operands that name the table
    for bank, low in DESTINATIONS:
        code += b"\x64\x54"                                             # stz $54
        top = len(code)
        code += b"\xA6\x54\xBF"                                         # ldx $54 ; lda table,x ; tay
        table.append((len(code), 0))
        code += b"\0\0\0\xA8\xE2\x20\xA9" + bytes([bank]) + b"\x48\xAB\xBF"     # sep #$20 ; lda #bank ; pha ; plb ; lda table+2,x
        table.append((len(code), 2))
        code += b"\0\0\0\xA2" + low.to_bytes(2, "little") + b"\x22" + UNPACK.to_bytes(3, "little")
        code += b"\xC2\x30\xA5\x54\x18\x69\x03\x00\x85\x54\xC9" + count.to_bytes(2, "little") + b"\x90"
        code += bytes([(top - len(code) - 1) & 0xFF])
    code += b"\xE6\x50\x80\xFE"                                         # inc $50 ; bra *
    for at, n in table:
        code[at:at + 3] = (LOOP + len(code) + n).to_bytes(3, "little")
    return bytes(code) + b"".join(a.to_bytes(3, "little") for a in addresses)


def run(rom, home, inputs, frames):
    from snesdis.emu import inputs as inp, mesen
    shutil.rmtree(home, ignore_errors=True)
    os.makedirs(home)
    path = os.path.join(home, "blocks.bin").replace("\\", "/")
    m = mesen.Mesen(home)
    m.load(rom)
    sid = m.load_script("unpacked", "OUT_PATH = %r\n" % path + LUA)
    if inputs:
        source = inp.InputSource.from_file(inputs)
        frames = frames or source.total_frames()
        ctx = type("Ctx", (), {})()
        ctx.m, ctx.frame, ctx.rom = m, 0, rom

        def on_frame(m, frame):
            ctx.frame = frame
            m.set_input(inp.mask_to_names(source.next(ctx)[0] or 0))
        on_frame(m, 0)
    else:
        def on_frame(m, frame):
            return bool(m.wram()[0x50])
    n = m.run(on_frame, frames, timeout=600)
    log = m.script_log(sid)
    m.remove_script(sid)
    m.close()
    faults = [line for line in log.splitlines() if line.strip() and not line.startswith(("Loading script", "Registered", "Script loaded"))]
    if faults:
        print("\n".join(faults))
    with open(path, "rb") as f:
        return f.read(), n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("play", "all"))
    ap.add_argument("--inputs", default="inputs/power_on.inp")
    ap.add_argument("--rom", help="play: another ROM, for example a changed one")
    ap.add_argument("--frames", type=int, default=0)
    ap.add_argument("--out", default="build/emu/packing")
    ap.add_argument("--list", action="store_true", help="print each block the game unpacked, in order")
    args = ap.parse_args(argv)
    home = os.path.join(ROOT, args.out, args.mode)
    rom = profile.current().read_rom()
    known = {b.address: b for b in packed_list.blocks(rom)}
    if args.mode == "all":
        changed = bytearray(rom)
        code = loop_program(list(known))
        changed[to_off(RESET):to_off(RESET) + 7] = b"\x78\x18\xFB\x5C" + LOOP.to_bytes(3, "little")         # sei ; clc ; xce ; jml
        changed[to_off(LOOP):to_off(LOOP) + len(code)] = code
        os.makedirs(home + "-rom", exist_ok=True)
        path = os.path.join(home + "-rom", "loop.sfc")
        with open(path, "wb") as f:
            f.write(changed)
        data, frames = run(path, home, None, args.frames or 60000)
    else:
        path = args.rom or profile.current().rom_path
        with open(path, "rb") as f:
            rom = f.read()
        data, frames = run(path, home, os.path.join(ROOT, args.inputs), args.frames)
    seen, bad, calls, longer, p = {}, 0, 0, 0, 0
    forms = {1: 0, 2: 0}
    while p < len(data):
        address, dest, size = (int.from_bytes(data[p + k:p + k + 4], "little") for k in (0, 4, 8))
        got = data[p + 12:p + 12 + size]
        p += 12 + size
        if address >> 24:
            mark, address = address >> 24, address & 0xFFFFFF
            data1 = packing.unpack(rom, to_off(address))[0]
            if mark == 1:
                want = packing_forms.unpack_tile_words(data1)[0]
            else:
                want = packing_forms.write_layers(0, packing_forms.read_layers(data1)[1])
                got = got[:len(want)]
            forms[mark] += 1
            bad += got != want
            if args.list or got != want:
                print("%s %s %s, %s, %d bytes" % ("ok  " if got == want else "BAD ", fa(address), known[address].name if address in known else "-",
                                                  "tile words" if mark == 1 else "layout", len(want)))
            continue
        calls += 1
        seen.setdefault(address, set()).add(dest >> 16)
        want = packing.unpack(rom, to_off(address))[0]
        good = got == want or got == want + b"\xff"
        longer += good and len(got) > len(want)
        bad += not good
        if args.list or not good:
            print("%s %s %s to %02X:%04X, %d bytes" % ("ok  " if good else "BAD ", fa(address), known[address].name if address in known else "-",
                                                       0x7E + (dest >> 16), dest & 0xFFFF, size))
    print("packing_emu %s: %d frames, %d calls, %d different blocks; %d call(s) left other bytes in RAM than packing.py gives; %d wrote the one byte more; "
          "%d times tile words, %d layouts" % (args.mode, frames, calls, len(seen), bad, longer, forms[1], forms[2]))
    wanted = args.mode == "play" or (set(seen) == set(known) and all(len(b) == 2 for b in seen.values()))
    return 0 if calls and not bad and wanted else 1


if __name__ == "__main__":
    sys.exit(main())
