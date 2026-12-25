"""The texts of the maps: their bytes as strings and back (docs/formats/text.md, "Texts of the maps").

    lines = show(data, at)      the strings of one text, one for each line on the screen, and the place behind it
    data = pack(lines)          the bytes; TalkError says what is wrong
"""
import re

import textletters as L

FIRST = 5                       # code of glyph 0
NUMBER, ITEM = 0x4001, 0x4006
NAMED = {2: "name", 3: "speed", 4: "colour"}
CODES = {v: k for k, v in NAMED.items()}
SPECIAL = re.compile(r"\{([^{}]*)\}")


class TalkError(Exception):
    pass


def index(data, at):
    """A number of one byte, or of two from $80 on. -> (number, place behind it)"""
    n = data[at]
    return (n, at + 1) if n < 0x80 else (n & 0x7F | data[at + 1] << 7, at + 2)


def pack_index(n):
    if not 0 <= n < 0x8000:
        raise TalkError("%d is not from 0 to 32767" % n)
    return bytes([n]) if n < 0x80 else bytes([n & 0x7F | 0x80, n >> 7])


def show(data, at, variable):
    """variable(data, at) -> (text, place behind it) reads a variable as the scripts write it."""
    lines, now = [], ""
    while data[at:at + 2] != b"\xff\xff":
        c, at = index(data, at)
        if c == 0:
            lines.append(now)
            now = ""
        elif c == 1:
            lines.append(now + "{page}")
            now = None
        elif c in NAMED:
            now += "{%s %d}" % (NAMED[c], data[at])
            at += 1
        elif c == NUMBER:
            name, at = variable(data, at)
            now += "{number %s}" % name
        elif c == ITEM:
            now += "{item %d}" % int.from_bytes(data[at:at + 2], "little")
            at += 2
        elif c - FIRST >= 0x4000 - FIRST:
            raise TalkError("code $%X has no meaning" % c)
        else:
            now += L.letter(c - FIRST)
        if now is None:                 # a new page begins a new string
            now = ""
            if data[at:at + 2] == b"\xff\xff":
                return lines, at + 2
    return lines + [now], at + 2


def special(s, variable):
    word, _, rest = s.partition(" ")
    rest = rest.strip()
    if word == "page" and not rest:
        return pack_index(1)
    if word == "number":
        return pack_index(NUMBER) + variable(rest)
    if word not in ("glyph", "item", *CODES) or not rest.isdigit():
        raise TalkError("{%s} is not known; there are {page}, {name 1}, {speed 16}, {colour 2}, {number v99.w}, {item 3001} and {glyph 5}" % s)
    n = int(rest)
    most = {"glyph": L.PICTURES, "item": 0xFFFF, "name": 8}.get(word, 256) - 1
    if n > most:
        raise TalkError("{%s}: the number goes from 0 to %d" % (s, most))
    if word == "item":
        return pack_index(ITEM) + n.to_bytes(2, "little")
    return pack_index(n + FIRST) if word == "glyph" else pack_index(CODES[word]) + bytes([n])


def pack(lines, variable):
    """variable(text) -> bytes of a variable."""
    out = b""
    for i, line in enumerate(lines):
        if i and not lines[i - 1].endswith("{page}"):
            out += pack_index(0)
        at = 0
        for m in SPECIAL.finditer(line):
            out += letters(line[at:m.start()]) + special(m[1], variable)
            at = m.end()
            if m[1] == "page" and at != len(line):
                raise TalkError("{page} stands at the end of a string; what follows is a string of its own")
        out += letters(line[at:])
    if out.find(b"\xff\xff") >= 0:
        raise TalkError("two bytes $FF in the text would end it")
    return out + b"\xff\xff"


def letters(s):
    out = b""
    for c in s:
        if c not in L.GLYPH_OF:
            raise TalkError("the font has no letter %s (U+%04X)" % (c, ord(c)))
        out += pack_index(L.GLYPH_OF[c] + FIRST)
    return out
