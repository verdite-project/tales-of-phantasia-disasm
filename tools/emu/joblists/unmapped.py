"""unmapped.py -- code that ran and that the code map does not have, with the instruction that led there.

    python tools/emu/joblists/unmapped.py [FILE.cov.tsv ...] [-o FILE] [--db DIR]        default: the merged runs of build/emu/coverage

One line for each piece: first and last address, bytes, widths of the accumulator and of the index registers at its start, then who led there: the
address of the instruction and what it is (falls: the instruction before it; jump: a branch, jump or call with this target; table: an indirect
jump; return: RTS or RTL with a return address that no call wrote; behind: the call before it came back). The file is made by batch.py.
"""
import argparse
import collections
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from coderun import M, code_ranges, place                              # noqa: E402

BRANCHES = {0x10, 0x30, 0x50, 0x70, 0x80, 0x90, 0xB0, 0xD0, 0xF0}
CALLS = {0x20: 3, 0x22: 4, 0xFC: 3}


def off(a):
    return M.rom_off(a) if a >> 16 not in (0x7E, 0x7F) else None


def show(o):
    return place(o)


def code_map(db):
    have = bytearray(M.size)
    for ranges in code_ranges(db).values():
        for lo, hi in ranges:
            have[lo:hi] = b"\1" * (hi - lo)
    return have


def targets(a, b):
    """Where the instruction with these bytes jumps, as far as the bytes say it."""
    op, bank = b[0], a & 0xFF0000
    if op in BRANCHES:
        return [bank | (a + 2 + (b[1] ^ 0x80) - 0x80) & 0xFFFF]
    if op == 0x82:
        return [bank | (a + 3 + ((b[1] | b[2] << 8) ^ 0x8000) - 0x8000) & 0xFFFF]
    if op in (0x20, 0x4C):
        return [bank | b[1] | b[2] << 8]
    if op in (0x22, 0x5C):
        return [b[1] | b[2] << 8 | b[3] << 16]
    return []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("-o", "--out")
    ap.add_argument("--db", default=os.path.join(ROOT, "db"), help="the code map of another tree")
    a = ap.parse_args()
    files = a.files or [f for f in (os.path.join(ROOT, "build", "emu", "coverage", n) for n in ("merged.cov.tsv", "merged_forced.cov.tsv")) if os.path.exists(f)]
    seen, led = {}, collections.defaultdict(set)
    for f in files:
        with open(f, encoding="utf-8") as s:
            for line in s:
                w = line.rstrip("\n").split("\t")
                if len(w) < 10 or not re.fullmatch(r"[0-9A-Fa-f]{6}", w[0]):
                    continue
                at = int(w[0], 16)
                o = off(at)
                variants = [bytes.fromhex(v) for v in w[2].split("|") if v != "-"]
                for b in variants:
                    for t in targets(at, b):
                        led[off(t)].add((at, "jump"))
                    if o is not None:
                        led[o + len(b)].add((at, "behind" if b[0] in CALLS else "falls"))
                for col, kind in ((8, "table"), (9, "return")):
                    if w[col] != "-":
                        for t in w[col].split(","):
                            t = t.lstrip(">")
                            if re.fullmatch(r"[0-9A-Fa-f]{6}", t):
                                led[off(int(t, 16))].add((at, kind))
                if o is not None and variants:
                    old = seen.get(o)
                    seen[o] = (max(len(v) for v in variants), w[3] if old is None or old[1] == w[3] else old[1] + "," + w[3])
    have = code_map(a.db)
    pieces = []
    for o in sorted(seen):
        n, flags = seen[o]
        if all(have[o:o + n]):
            continue
        if pieces and pieces[-1][1] == o:
            pieces[-1][1] = o + n
        else:
            pieces.append([o, o + n, flags])
    order = {"table": 0, "jump": 1, "return": 2, "behind": 3, "falls": 4}
    lines = []
    for lo, hi, flags in pieces:
        who = sorted(led.get(lo, ()), key=lambda t: (order[t[1]], t[0]))
        who = [t for t in who if t[1] != "return" or not any(k[1] == "behind" for k in who)] or who
        lines.append("%s-%s %5d  %-9s %s" % (show(lo), show(hi - 1), hi - lo, ",".join(sorted(set(flags.split(",")))),
                                              " ".join("%s:%02X:%04X" % (k, p >> 16, p & 0xFFFF) for p, k in who[:4]) or "nothing seen (an interrupt or a jump by RAM)"))
    text = "\n".join(lines) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    print("%d pieces, %d bytes ran and are not in the code map; %d of %d bytes of the map ran" % (
        len(pieces), sum(p[1] - p[0] for p in pieces), sum(1 for o, (n, _) in seen.items() for i in range(n) if o + i < len(have) and have[o + i]), sum(have)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
