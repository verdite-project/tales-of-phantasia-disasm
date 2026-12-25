"""Which code shows which numbered text (docs/formats/text.md, "Who shows them"): the 16-bit constants in front of a call of a routine that takes the
number of a text, and the lists of words of the menus.

A constant in front of `adc` or `lda` can be the start of a row of texts, one less than the first number. Texts whose number comes out of a table or a
record have no line here; sections.txt names their code as well.
"""
import collections
import os
import sys

import textfiles as F
import textsmall as S

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
# routines that take the number of a text, themselves or with a call of another one of these
SHORT = (0xC9CFEB, 0xC9D084, 0xC9D746, 0xC9D80F, 0xC2B575, 0xC2B579, 0xC2B5A4, 0xC1CF3C)
LONG = (0xC9D045, 0xC9D3F2, 0xC9D837, 0xC8EDF0, 0xC8ED60, 0xC2B54B, 0xC1CFA4)
# lists for C2:748B and C2:74B8: colour, number, place; a colour from $80 on ends them
LISTS = (0xC27719, 0xC2775B, 0xC2834B, 0xC2836F, 0xC2837F, 0xC2839E, 0xC28A31, 0xC28AB9, 0xC295D1, 0xC295E6, 0xC2981E, 0xC2A656, 0xC2AAD4, 0xC2B3D6, 0xC6F6EE)
BEFORE = 14                     # so many instructions in front of the call at most, back to the one that loads A


def _constants(program):
    """(set, number, address of the instruction)"""
    from snesdis.c816 import OPS, canon
    name = lambda i: OPS[i.op][0]                       # noqa: E731
    order = program.insn_offs
    for i, off in enumerate(order):
        ins = program.insn[off]
        if name(ins) not in ("JSL", "JSR"):
            continue
        target = ins.val if name(ins) == "JSL" else canon(off) & 0xFF0000 | ins.val
        which = "short" if target in SHORT else "long" if target in LONG else None
        if not which:
            continue
        for back in order[max(i - BEFORE, 0):i][::-1]:
            old = program.insn[back]
            if name(old) in ("JSL", "JSR", "RTS", "RTL", "BRA", "JMP"):
                break
            if old.ln == 3 and OPS[old.op][1] == "im" and name(old) in ("LDA", "ADC"):
                yield which, old.val, canon(back)
            if name(old) in ("LDA", "PLA", "TXA", "TYA"):
                break                           # what A holds comes from here


def lists(rom):
    for start in LISTS:
        at = start & 0x3FFFFF
        while rom[at] < 0x80:
            yield "short", int.from_bytes(rom[at + 1:at + 3], "little"), start
            at += 5


def show(rom):
    sys.path[:0] = [p for p in (os.path.join(ROOT, "tools", "game"),) if p not in sys.path]
    import banks
    found = collections.defaultdict(lambda: collections.defaultdict(set))
    known = {which.name: S.lookup(which, rom) for which in S.SETS}
    other = 0
    for which, number, where in list(_constants(banks.load())) + list(lists(rom)):
        if number not in known[which] and number + 1 not in known[which]:
            other += 1
            continue
        section = next((s for s in F.sections() if s[0] == which and s[1] - 1 <= number <= s[2]), None)
        found[section][number].add(where)
    for section in F.sections():
        numbers = found.get(section, {})
        print("%s %d-%d %s: %d numbers in the code" % (section[0], section[1], section[2], section[3], len(numbers)))
        for n, where in sorted(numbers.items()):
            print("    %5d  %s" % (n, " ".join("%02X:%04X" % (a >> 16, a & 0xFFFF) for a in sorted(where))))
    lost = found.get(None, {})
    print("texts uses: %d numbers, %d without a section, %d constants that are no text" % (sum(map(len, found.values())), len(lost), other))
    return int(bool(lost))
