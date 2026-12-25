"""coderun.py -- how much of the code in the database ran in the jobs, from the code/data log that jobcmp.py keeps.

    python tools/emu/joblists/coderun.py OUT... [--missing] [--routines [FILE]] [--db DIR]

OUT is a folder of `jobcmp.py run`, with or without moved ROMs: the original's log of its jobs lies there. Printed is,
for all folders together, how many bytes of the code map (`code` lines of db/modules/*/code.txt) were executed, in all
and per module, and how many executed bytes the code map does not have. --missing prints the ranges of the latter. --routines lists
every routine (code from one label to the next) of which no byte ran, the longest first, to FILE when one is given.
No trace is needed: the original alone plays all jobs in some minutes. Which instruction ran with which register
widths only a trace says (batch.py, coverage.py).
"""
import argparse
import bisect
import glob
import os
import re
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))


sys.path.insert(0, os.path.join(ROOT, "tools"))
from snesdis.emu.env import M                                          # noqa: E402


def code_ranges(db):
    """{module: [(first file offset, end)]} of the code map"""
    out = {}
    for f in sorted(glob.glob(os.path.join(db, "modules", "*", "code.txt"))):
        with open(f, encoding="utf-8") as s:
            out[os.path.basename(os.path.dirname(f))] = [
                (M.rom_off(int(b0 + a0, 16)), M.rom_off(int(b1 + a1, 16) - 1) + 1) for b0, a0, b1, a1 in re.findall(r"^code (\w\w):(\w{4})-(\w\w):(\w{4,5})", s.read(), re.M)]
    return out


def place(o):
    a = M.canon(o)
    return "%02X:%04X" % (a >> 16, a & 0xFFFF)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="+")
    ap.add_argument("--missing", action="store_true")
    ap.add_argument("--routines", nargs="?", const="-", metavar="FILE")
    ap.add_argument("--db", default=os.path.join(ROOT, "db"), help="the code map of another tree (not for --routines)")
    a = ap.parse_args()
    ran = None
    for d in a.out:
        files = glob.glob(os.path.join(d, "cdl_base_*.bin"))
        if not files:
            raise SystemExit("no code/data log in %s" % d)
        for f in files:
            x = np.fromfile(f, np.uint8) & 1
            ran = x if ran is None else ran | x
    every = np.zeros(len(ran), bool)
    rows = []
    for name, ranges in code_ranges(a.db).items():
        m = np.zeros(len(ran), bool)
        for lo, hi in ranges:
            m[lo:hi] = True
        rows.append((name, m))
        every |= m
    for name, m in rows + [("all", every)]:
        if m.any():
            print("%-12s %7d of %7d bytes  %5.1f %%" % (name, ran[m].sum(), m.sum(), 100.0 * ran[m].sum() / m.sum()))
    other = np.flatnonzero((ran != 0) & ~every)
    print("executed and not in the code map: %d bytes" % len(other))
    if a.missing and len(other):
        cut = np.flatnonzero(np.diff(other) > 1) + 1
        for r in np.split(other, cut):
            print("  %s-%s %d" % (place(int(r[0])), place(int(r[-1])), len(r)))
    if a.routines:
        never(ran, a.routines)
    return 0


def never(ran, path):
    from snesdis.emu import dbreport
    static = dbreport.Static()
    places = {M.rom_off(at): at for at in static.labels if M.rom_off(at) is not None}
    starts = sorted(places)
    rows, total = [], 0
    for lo, hi, _m, _x, _tier, module in static.ranges:
        cuts = [lo] + starts[bisect.bisect_right(starts, lo):bisect.bisect_left(starts, hi)] + [hi]
        for b, e in zip(cuts, cuts[1:]):
            total += 1
            if not ran[b:e].any():
                rows.append((e - b, b, module, static.label_at(M.canon(b)) or "(no name)"))
    rows.sort(reverse=True)
    lines = ["%s %5d  %-12s %s" % (dbreport.fa(M.canon(b)), n, module, name) for n, b, module, name in rows]
    print("routines of which nothing ran: %d of %d, %d bytes" % (len(rows), total, sum(r[0] for r in rows)))
    if path == "-":
        print("\n".join(lines))
    else:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
