#!/usr/bin/env python3
"""What each bank of the ROM holds as far as the database knows: python tools/game/banks.py [BANK ...]

    code      instructions found by the trace (db/modules/*/code.txt)
    pointers  tables of code addresses, and addresses in data
    rebuilt   ranges that a codec builds from files (db/assets/)
    free      `filler` lines of db/seeds.txt, and runs of one byte at the end of a file
    rest      data that is still a slice of the ROM

With banks named, also what lies between the code of each: every stretch of data from 64 bytes, with the places in it that the code names and who names them."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import snesdis  # noqa: E402,F401  (finds the toolkit)

BANK = 0x10000


def load():
    from snesdis import db
    from snesdis.model import analysis
    from snesdis.trace import run
    os.chdir(ROOT)
    d = db.DB()
    return analysis.Program(run.load_image(d), d)


def kinds(p, size):
    """One letter for each byte of the ROM."""
    from snesdis.c816 import to_off
    out = bytearray(b"r" * size)

    def put(start, end, letter):
        if start < size:
            out[start:min(end, size)] = letter * (min(end, size) - start)
    for start, end, *_ in p.db.fillers:
        put(to_off(start), to_off(start) + end - start, b"f")
    for reg in p.regions:                       # the free end of a file
        last = p.img[reg.offend - 1]
        at = reg.offend
        while at > reg.off and p.img[at - 1] == last and p.kind[at - 1] == 0 and last in (0, 0xFF):
            at -= 1
        if reg.offend - at >= 16:
            put(at, reg.offend, b"f")
    for o, (n, *_) in p.ptr_fields.items():
        put(o, o + n, b"p")
    for o, e, _asset in p.assets:
        put(o, e, b"a")
    for o, tb in p.table_at.items():
        put(o, o + tb.end - tb.start, b"p")
    for o in range(size):
        if p.kind[o]:
            out[o] = ord("c")
    return out


def main(argv):
    from snesdis.c816 import canon, fa
    from snesdis.mapping import M
    p = load()
    k = kinds(p, M.size)
    print("bank    code pointers rebuilt    free    rest")
    total = [0] * 5
    chosen = [int(a, 16) for a in argv]
    for b in range(M.size // BANK):
        row = [k[b * BANK:(b + 1) * BANK].count(c) for c in b"cpafr"]
        total = [t + n for t, n in zip(total, row)]
        if not chosen or canon(b * BANK) >> 16 in chosen:
            print("%02X   %7d %8d %7d %7d %7d" % (canon(b * BANK) >> 16, *row))
    print("all  %7d %8d %7d %7d %7d" % tuple(total))
    for b in range(M.size // BANK):
        if canon(b * BANK) >> 16 not in chosen:
            continue
        print()
        o = b * BANK
        while o < (b + 1) * BANK:
            e = o
            while e < (b + 1) * BANK and k[e] not in b"c":
                e += 1
            if e - o >= 64:
                named = [t for t in sorted(p.refs) if o <= t < e]
                print("%s-%s  %d" % (fa(canon(o)), fa(canon(e - 1)), e - o))
                for t in named[:24]:
                    by = sorted({fa(canon(s)) for s, _kind in p.refs[t]})
                    print("    %s  %s%s" % (fa(canon(t)), ", ".join(by[:4]), " and %d more" % (len(by) - 4) if len(by) > 4 else ""))
                if len(named) > 24:
                    print("    and %d more" % (len(named) - 24))
            o = max(e, o + 1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
