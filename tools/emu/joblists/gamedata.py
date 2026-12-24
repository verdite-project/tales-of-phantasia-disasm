"""What the job lists take from the ROM: the unpacked map records and map scripts, and the commands of the scripts.

    python tools/emu/joblists/gamedata.py                      what there is, in numbers
    python tools/emu/joblists/gamedata.py MAP [ROM]            the commands of the script of one map (hexadecimal), only shown

Packed data (unpacker C7:F4CF): byte 0 kind ($81 LZ with 12-bit distance, $83 the same with runs, else copied), word +1 packed size, word +5 size unpacked, from
+9 on the data. Maps (C6:7049): EF:3800 unpacked is a word B, then one word per map; the record of map m stands at B + that word, its first word is the
number s of the script. Script s (C6:79C1): E8:0000 + 6 * s has a 3-byte pointer to the packed script and one to the packed texts.

A script (work RAM 7E:BFA0): word B, word start (both to be added), then the entries: kind (0 person, 2 floor), number, word offset; FF ends them.
Commands (interpreter C4:0000, table C4:2E5E): OPERANDS. An operand (C4:062B) is Fn (this and the n next are single bytes) or a kind byte: bits 0-1 the size
(0 byte, 1 word, 2 three bytes), bit 7 a variable follows instead of a number.
A byte $81-$FE before a command: so many times, each time with operands of its own. FF: the end.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# how many operands each command has; - : one of the special forms in Script.command()
OPERANDS = {0x08: 7, 0x0A: 5, 0x0F: 1, 0x10: 4, 0x11: 4, 0x12: 2, 0x14: 1, 0x15: 2, 0x16: 0, 0x17: 3, 0x18: 1, 0x19: 4, 0x1D: 3, 0x1E: 2, 0x1F: 4, 0x20: 6, 0x21: 3,
            0x22: 5, 0x23: 1, 0x24: 5, 0x26: 4, 0x28: 3, 0x29: 3, 0x2A: 3, 0x2B: 14, 0x2C: 2, 0x2D: 0, 0x2E: 0, 0x2F: 3, 0x30: 2, 0x31: 1, 0x32: 1, 0x33: 1, 0x34: 0,
            0x35: 2, 0x36: 2, 0x37: 4, 0x38: 2, 0x3A: 3, 0x3B: 5, 0x3D: 4, 0x3F: 3, 0x40: 3, 0x41: 4, 0x42: 1, 0x43: 2, 0x44: 1, 0x45: 1, 0x46: 1, 0x47: 1, 0x48: 2,
            0x49: 1, 0x4A: 2, 0x4B: 2, 0x4C: 2, 0x4D: 2, 0x4E: 0, 0x4F: 1, 0x50: 0, 0x51: 1, 0x52: 2, 0x53: 1, 0x54: 2, 0x55: 1, 0x56: 3, 0x57: 1, 0x58: 1, 0x59: 1,
            0x5A: 1, 0x5B: 1, 0x5C: 1, 0x5D: 3, 0x5E: 3, 0x00: 0, 0x06: 0, 0xFF: 0}
TEXT = (0x0E, 0x25, 0x39, 0x3C)


class Rom:
    def __init__(self, path=None):
        self.d = open(path or os.path.join(ROOT, "baserom.sfc"), "rb").read()

    def at(self, a):
        bank = a >> 16
        return (0 if bank & 0x80 else 0x400000) | (bank & 0x3F) << 16 | a & 0xFFFF

    def bytes(self, a, n):
        return self.d[self.at(a):self.at(a) + n]

    def num(self, a, n=2):
        return int.from_bytes(self.bytes(a, n), "little")

    def unpack(self, a):
        o = self.at(a)
        kind, packed, size = self.d[o], self.num(a + 1), self.num(a + 5)
        if kind not in (0x81, 0x83):
            return self.d[o + 9:o + 9 + size]
        y, end, out, bits = o + 9, o + 9 + packed, bytearray(), 1
        while y < end:
            if bits == 1:
                bits = self.d[y] | 0x100
                y += 1
            flag, bits = bits & 1, bits >> 1
            if flag:
                out.append(self.d[y])
                y += 1
                continue
            lo, hi = self.d[y], self.d[y + 1]
            y += 2
            if kind == 0x83 and hi >= 0xF0:
                if hi & 0x0F:
                    out += bytes([lo]) * ((hi & 0x0F) + 3)
                else:
                    out += bytes([self.d[y]]) * (lo + 0x13)
                    y += 1
                continue
            back = lo | (hi & 0x0F) << 8
            for _ in range((hi >> 4) + 3):
                out.append(out[-back])
        return bytes(out)


class Script:
    def __init__(self, data):
        self.d = data
        self.base, self.main = self.w(0), self.w(2)
        self.entries, p = [], 4
        while data[p] != 0xFF:
            self.entries.append((data[p], data[p + 1], self.w(p + 2) + self.base))
            p += 4
        self.at = {}
        self.bad = []
        todo = [self.base + self.main] + [e[2] for e in self.entries]
        while todo:
            p = todo.pop()
            while p not in self.at:
                try:
                    c, times, q = self.d[p], 1, p + 1
                    if 0x80 < c < 0xFF:             # the command comes once, its operands so many times (C4:0028)
                        c, times, q = self.d[p + 1], c & 0x7F, p + 2
                    for _ in range(times):
                        ops, nxt, jumps, ends = self.command(c, q)
                        self.at[p] = (c, ops)
                        todo += jumps
                        p = q = nxt
                except (IndexError, KeyError) as e:
                    self.bad.append((p, repr(e)))
                    break
                if ends:
                    break

    def w(self, p):
        return self.d[p] | self.d[p + 1] << 8

    def variable(self, p):
        """-> (("var" or "cell", number), next place)"""
        kind, n = "cell" if self.d[p] & 0x40 else "var", self.d[p + 1]
        if n & 0x80:
            return (kind, (n & 0x7F) | self.d[p + 2] << 7), p + 3
        return (kind, n), p + 2

    def operand(self, p):
        b = self.d[p]
        if b & 0x80:
            return self.variable(p)
        n = (1, 2, 3, 3)[b & 3]
        return int.from_bytes(self.d[p + 1:p + 1 + n], "little"), p + 1 + n

    def operands(self, p, n):
        out, raw = [], 0
        while len(out) < n:
            if not raw and self.d[p] >= 0xF0:
                raw = (self.d[p] & 15) + 1
                p += 1
            if raw:
                out.append(self.d[p])
                p, raw = p + 1, raw - 1
            else:
                v, p = self.operand(p)
                out.append(v)
        return out, p

    def command(self, c, p):
        """Command c with operands from p on -> (operands, next place, places it can go to, does it end)"""
        if c == 0x01:
            to, p = self.variable(p)
            ops = [to]
            while self.d[p] != 0xFF:
                if self.d[p] & 0x3C:
                    ops.append("op%02X" % self.d[p])
                    p += 1
                else:
                    v, p = self.operand(p)
                    ops.append(v)
            return ops, p + 1, [], False
        if c in (0x02, 0x03):
            v, p = self.variable(p)
            return [v], p, [], False
        if c == 0x04:
            t = self.base + self.w(p)
            return [t], p + 2, [t], True
        if c == 0x05:
            t = self.base + self.w(p)
            return [t], p + 2, [t], False
        if c == 0x07:
            yes, no = self.base + self.w(p), self.base + self.w(p + 2)
            p += 4
            ops = []
            while True:
                rel = self.d[p]
                a, p = self.operand(p + 1)
                b, p = self.operand(p) if rel != 6 else (None, p)      # 6: the first operand is not 0
                more = self.d[p]
                ops.append((rel, a, b, more))
                p += 1
                if more & 0x80:
                    break
            return [yes, no, ops], p, [yes, no], True
        if c in (0x0D, 0x1A):
            return [self.d[p]], p + 1, [], False
        if c in TEXT:
            n = self.d[p]
            return ([n], p + 1, [], False) if not n & 0x80 else ([n & 0x7F | self.d[p + 1] << 7], p + 2, [], False)
        if c == 0x13:
            v, p = self.operand(p)
            return [v], p, [], False
        if c == 0x1C:
            v, p = self.operands(p, 1)
            return v + [self.d[p]], p + 1, [], False
        ops, p = self.operands(p, OPERANDS[c])
        return ops, p, [], c in (0x06, 0xFF)


class Maps:
    def __init__(self, rom):
        self.rom = rom
        d = self.table = rom.unpack(0xEF3800)
        w = lambda p: d[p] | d[p + 1] << 8
        self.base = w(0)
        self.count = (self.base - 2) // 2
        self.record = [self.base + w(2 + 2 * m) for m in range(self.count)]
        self.script_of = [w(r) for r in self.record]
        self.scripts = {}

    def script(self, m):
        s = self.script_of[m]
        if s not in self.scripts:
            self.scripts[s] = Script(self.rom.unpack(self.rom.num(0xE80000 + 6 * s, 3)))
        return self.scripts[s]


def main():
    rom = Rom(sys.argv[2] if len(sys.argv) > 2 else None)
    maps = Maps(rom)
    if len(sys.argv) > 1:
        s = maps.script(int(sys.argv[1], 16))
        starts = {s.base + s.main: "main"}
        for k, n, p in s.entries:
            starts[p] = starts.get(p, "") + " %s %02X" % ({0: "person", 2: "floor"}.get(k, k), n)
        for p in sorted(s.at):
            c, ops = s.at[p]
            if p in starts:
                print("--", starts[p])
            print("%04X  %02X %s" % (p, c, " ".join("%X" % v if isinstance(v, int) else str(v) for v in ops)))
        for b in s.bad:
            print("BAD %04X %s" % b)
        return
    import collections
    count, bad = collections.Counter(), 0
    for m in range(maps.count):
        maps.script(m)
    for s in maps.scripts.values():
        bad += len(s.bad)
        count.update(c for c, _ in s.at.values())
    print("%d maps, %d scripts, %d commands, %d places not understood" % (maps.count, len(maps.scripts), sum(count.values()), bad))
    print(" ".join("%02X:%d" % kv for kv in sorted(count.items())))


if __name__ == "__main__":
    main()
