"""soundram.py -- does a moved ROM give the sound processor other memory than the original, and does it matter?

    python tools/game/soundram.py ROM_B FRAME... [--inputs SCRIPT]

Plays both ROMs from power-on and compares, at the end of each FRAME, the 64 KB of the sound processor and the registers of its DSP. The
main processor sends samples in blocks of a fixed length, so the bytes behind the last block of a sample come along with it, and those are
other bytes when something else lies there. No voice plays them: a sample ends in a block with bit 0 set. So a difference inside a
sample or in a register is worth a look; it can also be that the music is some samples further, then the buffer of the echo differs as well."""
import argparse
import os
import subprocess
import sys
import tempfile

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "toolkit"))
from snesdis import profile     # noqa: E402

RAM = 0x10000
BLOCK = 9
DIRECTORY, ECHO, DELAY = 0x5D, 0x6D, 0x7D       # DSP: page of the list of samples, of the buffer of the echo, its length in 2 KB


def record(rom, frames, script, out):
    from snesdis.emu import jobs, mesen
    m, got = mesen.Mesen(out + ".home"), {}
    m.load(os.path.abspath(rom))

    def look(m_, frame, _wram):
        if frame in frames:
            got[frame] = m_.mem(mesen.MEM_SPCRAM)[:RAM] + m_.mem(mesen.MEM_DSPREG)[:0x80]
    job = {"id": "soundram", "frames": max(frames) + 2}
    if script:
        job["inputs"] = os.path.abspath(script)
    jobs.use_rom(rom)
    jobs.run_job(m, job, on_frame_extra=look)
    with open(out, "wb") as f:
        f.write(b"".join(got[n] for n in frames))
    m.close()


def samples(ram, page):
    """[(start, end)] of the samples in the list"""
    out = set()
    for at in range(page << 8, min((page << 8) + 0x400, RAM - 3), 4):
        start = end = int.from_bytes(ram[at:at + 2], "little")
        if 0x200 <= start < 0xFF00:
            while end < RAM - BLOCK and not ram[end] & 1:
                end += BLOCK
            out.add((start, end + BLOCK))
    return sorted(out)


def compare(a, b):
    """-> (bytes that differ in the samples, behind them, in the buffer of the echo, elsewhere; registers that differ)"""
    where, echo = samples(a, a[RAM + DIRECTORY]), a[RAM + ECHO] << 8
    count = [0, 0, 0, 0]
    for i in (i for i in range(RAM) if a[i] != b[i]):
        if any(s <= i < e for s, e in where):
            count[0] += 1
        elif echo <= i < echo + max(4, (a[RAM + DELAY] & 15) << 11):
            count[2] += 1
        else:
            count[1 if any(e <= i < e + 0x80 for _s, e in where) else 3] += 1
    return count, [r for r in range(0x80) if a[RAM + r] != b[RAM + r]]


def main():
    if sys.argv[1:2] == ["-record"]:
        rom, frames, script, out = sys.argv[2:6]
        return record(rom, [int(n) for n in frames.split(",")], script, out)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom")
    ap.add_argument("frames", type=int, nargs="+")
    ap.add_argument("--inputs", default="")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        outs = [os.path.join(d, n) for n in "ab"]
        frames = ",".join(map(str, args.frames))
        runs = [subprocess.Popen([sys.executable, __file__, "-record", rom, frames, args.inputs, out], stdout=subprocess.DEVNULL)
                for rom, out in zip((profile.current().rom_path, args.rom), outs)]
        if any([r.wait() for r in runs]):
            raise SystemExit("error: a run failed")
        a, b = (open(o, "rb").read() for o in outs)
    size = RAM + 0x80
    for n, frame in enumerate(args.frames):
        (inside, behind, echo, other), regs = compare(a[n * size:][:size], b[n * size:][:size])
        print("frame %5d: %d byte(s) differ inside a sample, %d behind one, %d in the buffer of the echo, %d elsewhere; registers: %s" % (
            frame, inside, behind, echo, other, " ".join("%02X" % r for r in regs) or "equal"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
