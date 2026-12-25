"""The table of docs/backdrop.md: the 45 backgrounds of the battles, read out of the routines that load them.

    python tools/game/backdrops.py write      puts it between the marks in docs/backdrop.md
    python tools/game/backdrops.py check      the page has it as it is, and every name the page gives in `code` exists
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [p for p in (ROOT, os.path.join(ROOT, "tools", "game"), os.path.join(ROOT, "tools", "formats"), os.path.join(ROOT, "toolkit"), os.path.join(ROOT, "tools")) if p not in sys.path]
import scenepage

PAGE = os.path.join(ROOT, "docs", "backdrop.md")
TABLE, COUNT = 0x3B1E1, 45
MARKS = "<!-- backgrounds: written by tools/game/backdrops.py -->\n", "<!-- end of backgrounds -->"
UNPACK = re.compile(rb"\xA0(..)\xA9(.)\x22..\xC7", re.S)                # ldy #place, lda #bank, jsl Packing_Unpack
COLOURS = re.compile(rb"\xA9(.)\x8D\x21\x21\xA2(..)\xA9(.)\x22", re.S)  # lda #first, sta CGADD, ldx #place in $DA, lda #count, jsl Text_SetColours
CELL = {name: re.compile(rb"\xA9(.)\x8D" + low + rb"\x03", re.S) for name, low in (("layers", rb"\xDB"), ("speed1", rb"\xCA"), ("speed2", rb"\xCB"))}   # lda #n, sta; else stz
WAYS = re.compile(rb"\xA9.\x8D\x21\x21\xA2..\xA9.\x22...(?:\xC2\x20)?(?:\x80(.)|\x4C(..))", re.S)     # behind the colours a bra or jmp to the common part


def places(rom):
    return sorted({rom[TABLE + 2 * n] | rom[TABLE + 2 * n + 1] << 8 for n in range(COUNT)} | {0xDF45})


def code(rom, at, ends):
    """The bytes of a routine and of the common part that it goes to; a row of short ones, each with other colours, share it"""
    body = rom[0x30000 + at:0x30000 + next(e for e in ends if e > at)]
    m = WAYS.search(body) if len(body) < 24 else None
    if m:
        to = at + m.end() + ((m[1][0] ^ 0x80) - 0x80) if m[1] else m[2][0] | m[2][1] << 8
        return body + rom[0x30000 + to:0x30000 + next(e for e in ends if e > to)]
    return body


def table(rom):
    import packed_list
    label, head = scenepage.names()
    number = {b.address: b.number for b in packed_list.blocks(rom)}
    out = ["| | Routine | What | Blocks | Colours | Speed of the layers 1, 2 | By columns |", "|---|---|---|---|---|---|---|"]
    ends = places(rom)
    for n in range(COUNT):
        a = rom[TABLE + 2 * n] | rom[TABLE + 2 * n + 1] << 8
        body = code(rom, a, ends)
        blocks = [number[m[2][0] << 16 | m[1][1] << 8 | m[1][0]] for m in UNPACK.finditer(body)]
        colours = ["`DA:%04X`" % (m[2][0] | m[2][1] << 8) for m in COLOURS.finditer(body)]
        layers, speed1, speed2 = ((lambda m: m[1][0] if m else 0)(CELL[k].search(body)) for k in ("layers", "speed1", "speed2"))
        by = ("none", "1", "2", "1, 2")[layers]
        text = re.split(r" (?:Called with|In:|Needs|Any widths|Clobbers)\b", head[0xC30000 | a])[0]
        text = re.sub(r"^Background \$?\w+: ", "", text)
        out.append("| $%02X | `%s` `%04X` | %s | %s | %s | %d, %d | %s |" % (n, label[0xC30000 | a], a, text[:1].upper() + text[1:],
                   ", ".join("%04d" % b for b in blocks), ", ".join(colours), speed1, speed2, by))
    return out


def main():
    if sys.argv[1:] not in (["write"], ["check"]):
        raise SystemExit(__doc__)
    from snesdis import profile
    rom = profile.current().read_rom()
    with open(PAGE, encoding="utf-8") as f:
        text = f.read()
    i, j = text.index(MARKS[0]) + len(MARKS[0]), text.index(MARKS[1])
    new = text[:i] + "\n" + "\n".join(table(rom)) + "\n\n" + text[j:]
    if sys.argv[1] == "write" and new != text:
        with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        text = new
    strange = scenepage.unknown(text)
    if strange:
        print("names that the database does not have: " + ", ".join(strange))
    print("backdrops: the table %s, %d strange names" % ("is as in the ROM and the database" if new == text else "DIFFERS: python tools/game/backdrops.py write", len(strange)))
    return int(new != text or bool(strange))


if __name__ == "__main__":
    sys.exit(main())
