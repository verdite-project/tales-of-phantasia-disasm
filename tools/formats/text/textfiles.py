"""The texts of the menus, battles and credits as files, and the ranges of the ROM from the files (docs/formats/text.md).

    assets/text/short.txt, long.txt     numbered texts of bank EF
    assets/text/opening.txt, end.txt    the names of the makers
"""
import functools
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import textcredits as C         # noqa: E402
import textsmall as S           # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import fa, to_off     # noqa: E402

LINE = re.compile(r'(\d+)\s*(=\s*(\d+)|"([^"]*)")')
HEAD = {
    "short": """The short texts: one byte for a letter. docs/formats/text.md

number "text"           further lines on the screen are further strings below it
number = number         the same text as that number has, without bytes of its own
Letters: blank, digits, capital letters, kana, ! ” # $ % & ’ ( ) * + , - . / : ; < = > ? and a few more; {code N} for a tile that is no letter.
""",
    "long": """The long texts: two bytes for a letter, with all letters of the large font. docs/formats/text.md

number "text"           further lines on the screen are further strings below it
number = number         the same text as that number has
{text N} puts the text N in; {glyph N} is a picture of the font without a letter.
""",
    "opening": """The names of the makers in the opening. docs/formats/text.md

place  "what"  "who"    place 1 is shown first. Letters: A-Z, a-z, blank and -
All names together may not get longer than they are; a shorter one makes room for another.
""",
}
END_HEAD = """// The names of the makers at the end of the game. docs/formats/text.md
// pages: two lines, shown for a while. roll: a line that rolls up, or `gap N`, N empty lines.
"""


class FileError(Exception):
    pass


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "text")


@functools.lru_cache(1)
def sections():
    """[(set, first, last, what, places)]"""
    out = []
    with open(os.path.join(HERE, "sections.txt"), encoding="utf-8") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                which, first, last, what, places = [p.strip() for p in line.split("|")]
                out.append((which, int(first), int(last), what, places))
    return out


def comment(text):
    return "".join(("# " + line).rstrip() + "\n" for line in text.rstrip("\n").split("\n"))


def show_set(which, rom):
    out, last = [comment(HEAD[which.name])], None
    for number, lines in S.decode(which, rom):
        here = next((s for s in sections() if s[0] == which.name and s[1] <= number <= s[2]), None)
        if here is None:
            raise FileError("no line of sections.txt has the %s text %d" % (which.name, number))
        if here != last:
            out.append("\n# %d-%d: %s\n" % here[1:4])
            last = here
        if isinstance(lines, int):
            out.append("%d = %d\n" % (number, lines))
        else:
            out.append('%d "%s"\n' % (number, lines[0]) + "".join('%*s"%s"\n' % (len(str(number)) + 1, "", line) for line in lines[1:]))
    return "".join(out)


def parse_set(which, text, path):
    """-> entries for textsmall.encode"""
    out, place = [], {}

    def fail(i, why):
        raise FileError("%s:%d: %s" % (path, i, why))
    for i, raw in enumerate(text.split("\n"), 1):
        line = raw.split("#")[0].strip() if '"' not in raw else raw.strip()
        if not line or line.startswith("#"):
            continue
        more = re.fullmatch(r'"([^"]*)"', line)
        if more:
            if not out or isinstance(out[-1][1], int):
                fail(i, "a second line without a text above it")
            out[-1][1].append(more[1])
        else:
            m = LINE.fullmatch(line)
            if not m:
                fail(i, 'a line is like  3001 "text"  or  3002 = 3001')
            n = int(m[1])
            if not 1 <= n <= 0xFFFF:
                fail(i, "%d is not from 1 to 65535" % n)
            if n in place:
                fail(i, "the number %d stands in line %d as well" % (n, place[n]))
            place[n] = i
            out.append((n, int(m[3]) if m[3] else [m[4]]))
        if not isinstance(out[-1][1], int):
            try:
                (S.pack_short if which.short else S.pack_long)([out[-1][1][-1]])
            except S.TextError as e:
                fail(i, e)
    own = {n for n, lines in out if not isinstance(lines, int)}
    for n, lines in out:
        if isinstance(lines, int) and lines not in own:
            fail(place[n], "the number %d has no text of its own" % lines)
        if not which.short and not isinstance(lines, int):
            for m in re.finditer(r"\{text (\d+)\}", "".join(lines)):
                if int(m[1]) not in place:
                    fail(place[n], "there is no long text %s" % m[1])
    if not out:
        raise FileError("%s: no text in the file" % path)
    return out


def extract(rom, top):
    os.makedirs(top, exist_ok=True)
    files = {which.name + ".txt": show_set(which, rom) for which in S.SETS}
    files["opening.txt"] = comment(HEAD["opening"]) + "\n" + "\n".join(C.show_opening(rom)) + "\n"
    files["end.txt"] = END_HEAD + "\n" + "\n".join(C.show_end(rom)) + "\n"
    for name, text in files.items():
        with open(os.path.join(top, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def read(top, name):
    path = os.path.join(top, name)
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read().replace("\r\n", "\n"), path
    except FileNotFoundError:
        raise FileError("%s is missing" % path) from None
    except UnicodeDecodeError as e:
        raise FileError("%s: byte %d is no UTF-8" % (path, e.start)) from None


def build(rom, top):
    """{name of the built file: bytes}"""
    out = {}
    for which in S.SETS:
        text, path = read(top, which.name + ".txt")
        try:
            out.update(S.encode(which, parse_set(which, text, path)))
        except S.TextError as e:
            raise FileError("%s: %s" % (path, e)) from None
    for name, make in (("opening", C.pack_opening), ("end", lambda text: C.pack_end(text, C.widths(rom)))):
        text, path = read(top, name + ".txt")
        try:
            made = make(text)
        except C.CreditsError as e:
            raise FileError("%s:%s %s" % (path, "" if e.args[0] is None else "%d:" % e.args[0], e.args[1])) from None
        out.update({"opening_list": made[0], "opening": made[1]} if name == "opening" else {"end_pages": made[0], "end_roll": made[1]})
    return out


def ranges():
    """[(address, end, name of the built file, label)]"""
    out = [(C.LIST, C.LINES, "opening_list", "Text_OpeningList"), (C.LINES, C.LINES_END, "opening", "Text_Opening"),
           (C.CAST, C.ROLL, "end_pages", "Text_EndPages"), (C.ROLL, C.ROLL_END, "end_roll", "Text_EndRoll")]
    for w in S.SETS:
        label = "Text_" + w.name.capitalize()
        out += [(w.texts, w.ids, w.name, label), (w.ids, w.offsets, w.name + "_numbers", label + "Numbers"), (w.offsets, w.end, w.name + "_offsets", label + "Offsets")]
    return out


def compare(rom, built):
    return [name for a, b, name, _l in ranges() if built[name] != rom[to_off(a):to_off(b - 1) + 1]]


def manifest():
    lines = ["# The texts of the menus, battles and credits, rebuilt by tools/formats/text/cli.py from assets/text/. What the ranges are: docs/formats/text.md.",
             "# Written by `python tools/formats/text/cli.py manifest`.", "!build {python} tools/formats/text/cli.py build --build-dir {build}", ""]
    lines += ["%s  +$%X  {build}/assets/text/%s.bin  label=%s" % (fa(a), b - a, name, label) for a, b, name, label in ranges()]
    return "\n".join(lines) + "\n"
