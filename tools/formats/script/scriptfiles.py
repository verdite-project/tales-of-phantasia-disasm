"""The event scripts as files, and the unpacked blocks from the files (docs/script.md).

    assets/script/NN.txt        script NN: its events, commands and texts
    assets/script/names.txt     names for the numbers of flags, chests, changes of maps and persons
"""
import functools
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE, os.path.join(os.path.dirname(HERE), "text")):
    if _p not in sys.path:
        sys.path.append(_p)

import scriptlang as S          # noqa: E402
import scriptrom as R           # noqa: E402
import textsmall                # noqa: E402
import texttalk                 # noqa: E402
from snesdis import profile     # noqa: E402

NAMES = "names.txt"
HEAD = """# Script %d. %s
# The commands: docs/formats/script-commands.md. How a script is built: docs/script.md.

"""


class FileError(Exception):
    pass


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "script")


def file_name(number):
    return "%02d.txt" % number


def spans(numbers):
    out = []
    for n in sorted(numbers):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else "%d-%d" % (a, b) for a, b in out)


def whose(number, rom):
    maps = R.users(rom).get(number, [])
    worlds = [m for m in maps if m >= R.FIRST_WORLD]
    maps = [m for m in maps if m < R.FIRST_WORLD]
    if worlds:
        return "The world maps, %s." % spans(worlds)
    return "Map%s %s." % ("s" if len(maps) > 1 else "", spans(maps)) if maps else "No map has it."


@functools.lru_cache(1)
def words(rom):
    return textsmall.lookup(textsmall.SHORT, rom), textsmall.lookup(textsmall.LONG, rom)


def notes(rom):
    """-> f(op), the names of what a command deals with. They stand behind a # and are not read."""
    short, long = words(rom)

    def name(kind, n):
        if not isinstance(n, int):
            return ""
        if kind == "item" and n:
            return "".join(short.get(2999 + n if n < 400 else 3000 + n, []))
        if kind == "skill":
            return "".join(short.get(2000 + n, []) if n < 100 else long.get(n, []))
        return ""

    def of(op):
        c = S.COMMANDS[op.code]
        if op.group or c.form:
            return ""
        if c.name == "place_chest":         # chests 768-1022 hold money
            return name("item", op.args[3]) if not isinstance(op.args[0], int) or not 768 <= op.args[0] < 1023 else ""
        return ", ".join(filter(None, (name(kind, v) for (_n, kind), v in zip(c.params, op.args) if kind in ("item", "skill"))))
    return of


def shown(number, rom, names):
    events, texts = R.unpacked(rom)[number]
    try:
        return HEAD % (number, whose(number, rom)) + S.show(S.decode(events, texts), names, notes(rom))
    except (S.ScriptError, texttalk.TalkError) as e:
        raise FileError("script %d: %s" % (number, e)) from None


def given_names():
    with open(os.path.join(HERE, NAMES), encoding="utf-8") as f:
        return f.read()


def extract(rom, top):
    os.makedirs(top, exist_ok=True)
    text = given_names()
    names = S.Names(text)
    with open(os.path.join(top, NAMES), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    for i in range(R.COUNT):
        with open(os.path.join(top, file_name(i)), "w", encoding="utf-8", newline="\n") as f:
            f.write(shown(i, rom, names))


def read(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read().replace("\r\n", "\n")
    except FileNotFoundError:
        raise FileError("%s is missing" % path) from None
    except UnicodeDecodeError as e:
        raise FileError("%s: byte %d is no UTF-8" % (path, e.start)) from None


def fail(path, e):
    m = re.match(r"(\d+): (.*)", str(e), re.S)
    raise FileError("%s:%s: %s" % (path, m[1], m[2]) if m else "%s: %s" % (path, e)) from None


def names_of(top):
    path = os.path.join(top, NAMES)
    try:
        return S.Names(read(path))
    except S.ScriptError as e:
        fail(path, e)


def assemble(path, names, items):
    """-> (events, texts, addresses); items: the numbers of the short texts, which {item N} may name"""
    text = read(path)
    for i, line in enumerate(text.split("\n"), 1):
        for n in re.findall(r"\{item (\d+)\}", line) if line.strip().startswith('"') else ():
            if int(n) not in items and int(n) < 0xFFFF:
                raise FileError("%s:%d: {item %s}: assets/text/short.txt has no text %s" % (path, i, n, n))
    try:
        events, texts, addresses = S.assemble(S.parse(text, names))
    except S.ScriptError as e:
        fail(path, e)
    size = len(events) + len(texts)
    if size > R.LIMIT:
        raise FileError("%s: %d bytes of commands and %d of texts are %d bytes together; there is room for %d at %06X" % (
            path, len(events), len(texts), size, R.LIMIT, R.RAM))
    if len(texts) > 0xFFFF:
        raise FileError("%s: more than 65,535 bytes of texts" % path)
    return events, texts, addresses


@functools.lru_cache(4)
def _built(top, _stamp):
    names, items = names_of(top), textsmall.short_numbers(os.path.dirname(top), profile.current().read_rom())
    return [assemble(os.path.join(top, file_name(i)), names, items) for i in range(R.COUNT)]


def build(top):
    """[(events, texts, addresses)] of all scripts"""
    stamp = tuple((e.name, e.stat().st_mtime_ns, e.stat().st_size) for e in sorted(os.scandir(top), key=lambda e: e.name))
    items = os.path.join(os.path.dirname(os.path.abspath(top)), "text", "short.txt")
    stamp += (os.stat(items).st_mtime_ns, os.stat(items).st_size) if os.path.isfile(items) else ()
    return _built(os.path.abspath(top), stamp)
