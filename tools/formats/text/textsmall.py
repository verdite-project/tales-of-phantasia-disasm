"""The texts of the menus and battles in bank EF (docs/formats/text.md, "Texts with a number").

Two sets: the short texts have one byte for a letter and are drawn with letters of 8 x 8 or 16 x 16 dots, the long ones two bytes and 16 x 16.
Each set is three things in the ROM: the texts one behind the other, their numbers, and where each text begins.

    entries = decode(set, rom)          [(number, [line, ...] or the number of the entry that it shares its text with)]
    {name: bytes} = encode(set, entries)
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import textletters as L         # noqa: E402

# The letters of one byte. The tiles of the small font (block 61) have this order; from $C0 on a letter is two tiles, the mark above it is the second.
SMALL = ("\u3000！”＃＄％＆’（）＊＋，－．／０１２３４５６７８９：；＜＝＞？（ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ▼○×。「」、・ヲァィゥェォャュョッー"
         "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワンをぁぃぅぇぉゃゅょっ"
         "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわん゛゜")
ACCENT = ("ヴガギグゲゴザジズゼゾダヂヅデドバビブベボ" "がぎぐげござじずぜぞだぢづでどばびぶべぼ" "パピプペポぱぴぷぺぽ")
BLANK = 0xBF                    # the blank that the texts use; code 0 is one as well
NEW_LINE, END = 0xFC, 0xFF
SMALL_LETTER = {i: c for i, c in enumerate(SMALL)}
SMALL_LETTER[0x20] = None       # a second (
SMALL_LETTER.update({0xC0 + i: c for i, c in enumerate(ACCENT)})
SMALL_LETTER[0], SMALL_LETTER[BLANK] = None, "\u3000"
SMALL_CODE = {c: i for i, c in SMALL_LETTER.items() if c}
SMALL_CODE.update({chr(ord(c) - 0xFEE0): i for c, i in list(SMALL_CODE.items()) if 0xFF01 <= ord(c) <= 0xFF5E and c not in "’”"})
SMALL_CODE[" "] = BLANK

FIRST = 0x10                    # code of glyph 0 in a long text
LONG_LINE, INCLUDE, LONG_END = 0x000D, 0x000A, 0xFFFF
SPECIAL = re.compile(r"\{([^{}]*)\}")


class TextError(Exception):
    pass


class Set:
    """name, how the files are called; the three places; head: what lies in front of the texts; tail: behind the last one"""

    def __init__(self, name, texts, ids, offsets, end):
        self.name, self.texts, self.ids, self.offsets, self.end = name, texts, ids, offsets, end
        self.short = name == "short"
        self.head = b"\xff" if self.short else b"\xff\xff"
        self.tail = b"\xff\xff"


SHORT = Set("short", 0xEF7000, 0xEF8A8E, 0xEF9206, 0xEF997C)
LONG = Set("long", 0xEF997C, 0xEFE5DA, 0xEFEAF0, 0xEFF004)
SETS = (SHORT, LONG)


def _word(data, at):
    return int.from_bytes(data[at:at + 2], "little")


def narrow(c):
    """Digits and capital letters as a keyboard writes them."""
    return chr(ord(c) - 0xFEE0) if "０" <= c <= "９" or "Ａ" <= c <= "Ｚ" else c


def show_short(data, at):
    lines = [""]
    while data[at] != END:
        c = data[at]
        at += 1
        if c == NEW_LINE:
            lines.append("")
        else:
            lines[-1] += narrow(SMALL_LETTER.get(c) or "{code %d}" % c)
    return lines, at + 1


def show_long(data, at):
    lines = [""]
    while _word(data, at) != LONG_END:
        c = _word(data, at)
        at += 2
        if c == LONG_LINE:
            lines.append("")
        elif c == INCLUDE:
            lines[-1] += "{text %d}" % _word(data, at)
            at += 2
        elif c < FIRST:
            raise TextError("code $%04X has no meaning" % c)
        else:
            lines[-1] += L.letter(c - FIRST)
    return lines, at + 2


def _pieces(line):
    """[(letter, None) or (word, number)]"""
    at = 0
    for m in SPECIAL.finditer(line):
        yield from ((c, None) for c in line[at:m.start()])
        word, _, n = m[1].partition(" ")
        if not n.strip().isdigit():
            raise TextError("{%s} is not known" % m[1])
        yield word, int(n)
        at = m.end()
    yield from ((c, None) for c in line[at:])


def pack_short(lines):
    out = bytearray()
    for i, line in enumerate(lines):
        if i:
            out.append(NEW_LINE)
        for c, n in _pieces(line):
            if n is None:
                if c not in SMALL_CODE:
                    raise TextError("the small font has no letter %s (U+%04X)" % (c, ord(c)))
                out.append(SMALL_CODE[c])
            elif c == "code" and n < NEW_LINE:
                out.append(n)
            else:
                raise TextError("{%s %d}: a short text knows only {code 0} to {code 251}" % (c, n))
    return bytes(out) + bytes([END])


def pack_long(lines):
    out = bytearray()
    for i, line in enumerate(lines):
        if i:
            out += LONG_LINE.to_bytes(2, "little")
        for c, n in _pieces(line):
            if n is None:
                if c not in L.GLYPH_OF:
                    raise TextError("the font has no letter %s (U+%04X)" % (c, ord(c)))
                out += (L.GLYPH_OF[c] + FIRST).to_bytes(2, "little")
            elif c == "glyph" and n < L.PICTURES:
                out += (n + FIRST).to_bytes(2, "little")
            elif c == "text" and n <= 0xFFFF:
                out += INCLUDE.to_bytes(2, "little") + n.to_bytes(2, "little")
            else:
                raise TextError("{%s %d}: a long text knows {text N} and {glyph N}" % (c, n))
    return bytes(out) + LONG_END.to_bytes(2, "little")


def decode(which, rom):
    at = lambda address: address & 0x3FFFFF         # noqa: E731
    data, out, first, i = rom[at(which.texts):at(which.ids)], [], {}, 0
    while _word(rom, at(which.ids) + 2 * i):
        number, offset = _word(rom, at(which.ids) + 2 * i), _word(rom, at(which.offsets) + 2 * i)
        i += 1
        if offset in first:
            out.append((number, first[offset]))
            continue
        first[offset] = number
        out.append((number, (show_short if which.short else show_long)(data, offset)[0]))
    return out


def short_numbers(assets, rom):
    """The numbers of the short texts: those of `assets`/text/short.txt, or those of the ROM when that file is not there."""
    path = os.path.join(assets, "text", "short.txt")
    if os.path.isfile(path):
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return {int(n) for n in re.findall(r"^\s*(\d+)\s*[\"=]", f.read(), re.M)}
    return {n for n, _lines in decode(SHORT, rom)}


def encode(which, entries):
    texts, offsets, places = bytearray(which.head), [], {}
    for number, lines in entries:
        if isinstance(lines, int):
            offsets.append(lines)
            continue
        places[number] = len(texts)
        offsets.append(None)
        texts += (pack_short if which.short else pack_long)(lines)
    for i, (number, lines) in enumerate(entries):
        offsets[i] = places[lines if isinstance(lines, int) else number]
    texts += which.tail
    if len(texts) > 0xFFFF:
        raise TextError("all texts of the file have %d bytes together; an offset can count 65,535" % len(texts))
    ids = b"".join(n.to_bytes(2, "little") for n, _l in entries) + b"\0\0"
    return {which.name: bytes(texts), which.name + "_numbers": ids, which.name + "_offsets": b"".join(o.to_bytes(2, "little") for o in offsets)}


def lookup(which, rom):
    """{number: lines} with shared texts resolved, for notes in other files."""
    entries = dict(decode(which, rom))
    return {n: entries[t] if isinstance(t, int) else t for n, t in entries.items()}
