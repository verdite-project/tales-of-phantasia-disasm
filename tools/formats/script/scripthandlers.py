"""Compares commands.txt with the code of the interpreter (C4:0000): every path through the handler of a command (table C4:2E5E) is followed, with the
place in the script that Y holds. A path counts the operands it takes (calls of C4:062B and C4:0652), the bytes it takes itself, and says how it ends:

    next    behind all operands of commands.txt
    waits   at the command itself, so that it runs again in a later frame ($13C0 frames on)

Handlers with a form of their own (assignment, ++, --, if) and those that jump are not compared; the round trip of all scripts proves these. A routine of another
bank (jsl) is taken to keep Y, as the convention of the game has it.
"""
import scriptlang as S
from snesdis.c816 import OPLEN, OPS

BANK, TABLE, END = 0x40000, 0x2E5E, 0x2D70
OPERAND = {0x062B, 0x0652}
FORMS = {0x01, 0x02, 0x03, 0x07}
OTHER_WAY = {0x13, 0x30}        # `wait` writes its frames into $13C0 and goes on behind it; `choose` keeps the place of the command in $30


class Walk:
    def __init__(self, rom):
        self.rom = rom

    def word(self, a):
        return int.from_bytes(self.rom[BANK + a:BANK + a + 2], "little")

    def paths(self, start):
        """{(operands, bytes) or None, None: Y was not followed}"""
        out, seen, work = set(), set(), [(start, 0, 0, (0, 0), (), ())]
        while work:
            state = work.pop()
            if state in seen or len(seen) > 40000:
                continue
            seen.add(state)
            pc, m, x, y, back, stack = state
            name, mode = OPS[self.rom[BANK + pc]]
            size = OPLEN[self.rom[BANK + pc]][m * 2 + x]
            arg = int.from_bytes(self.rom[BANK + pc + 1:BANK + pc + size], "little")
            after = pc + size

            def go(to, m=m, x=x, y=y, back=back, stack=stack):
                work.append((to, m, x, y, back, stack))
            if name == "RTS":
                if back:
                    go(back[-1], back=back[:-1])
                else:
                    out.add(y)
            elif name == "JSR" and mode == "a" and arg in OPERAND:
                go(after, y=y and (y[0] + 1, y[1]))
            elif name == "JSR" and mode == "a" and len(back) < 5:
                go(arg, back=back + (after,))
            elif name == "JMP" and mode == "a":
                go(arg)
            elif name in ("JMP", "JML"):
                out.add(None)
            elif name == "BRL":
                go(after + (arg ^ 0x8000) - 0x8000)
            elif mode == "r":
                go(after + (arg ^ 0x80) - 0x80)
                if name != "BRA":
                    go(after)
            elif name in ("REP", "SEP"):
                v = int(name == "SEP")
                go(after, m=v if arg & 0x20 else m, x=v if arg & 0x10 else x)
            elif name in ("INY", "DEY"):
                go(after, y=y and (y[0], max(-3, min(3, y[1] + (1 if name == "INY" else -1)))))
            elif name in ("LDY", "TAY", "TXY"):
                go(after, y=None)
            elif name in ("PHP", "PHY", "PHA", "PHX", "PHB", "PEI", "PEA", "PER", "PHD", "PHK"):
                go(after, stack=stack + ((name[-1], (m, x), y),))
            elif name == "PLY":
                go(after, y=stack[-1][2] if stack and stack[-1][0] == "Y" else None, stack=stack[:-1])
            elif name == "PLP":
                go(after, m=stack[-1][1][0], x=stack[-1][1][1], stack=stack[:-1]) if stack else go(after)
            elif name in ("PLA", "PLX", "PLB", "PLD"):
                go(after, stack=stack[:-1])
            else:
                go(after)
        return out


def main(rom):
    walk, bad, count, unseen = Walk(rom), [], 0, []
    empty = [n for n in range(256) if not walk.word(TABLE + 2 * n)]
    for n in empty:
        if n in S.COMMANDS:
            bad.append("%02X stands in commands.txt, but the table has no handler for it" % n)
    for n, c in sorted(S.COMMANDS.items()):
        kinds = [k for _n, k in c.params]
        if n in FORMS or "jumps" in c.flow or "ends" in c.flow or n in empty:
            continue
        # the number of a text and a cell are read by the handler itself; a number from $80 on has a second byte
        own = sum(k in ("byte", "cell", "text") for k in kinds)
        want = {(len(kinds) - own, own)} | ({(len(kinds) - own, 2)} if "text" in kinds else set())
        found = walk.paths(walk.word(TABLE + 2 * n))
        count += len(found)
        for y in found:
            if y is None:
                unseen.append(n)
            elif y == (0, -1):
                if not c.waits:
                    bad.append("%02X %s: waits, but commands.txt says %s" % (n, c.name, c.flow))
            elif y not in want:
                bad.append("%02X %s: a path takes %d operands and %d bytes, commands.txt has %s" % (n, c.name, *y, sorted(want)))
        if c.waits and (0, -1) not in found and n not in OTHER_WAY:
            bad.append("%02X %s: no path waits, but commands.txt says %s" % (n, c.name, c.flow))
    without = [n for n in range(256) if n not in empty and n not in S.COMMANDS]
    if without:
        bad.append("handlers without a line in commands.txt: " + " ".join("%02X" % n for n in without))
    print("\n".join(bad))
    print("handlers: %d commands, %d numbers without a handler, %d ends of paths, %d do not agree with commands.txt; Y not followed to the end: %s" % (
        len(S.COMMANDS), len(empty), count, len(bad), " ".join("%02X" % n for n in unseen) or "none"))
    return int(bool(bad))
