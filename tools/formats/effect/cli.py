"""Pictures out of tiles for the spells of a battle, as text (docs/formats/effect.md).

    python tools/formats/effect/cli.py extract  [--assets assets/effect]
    python tools/formats/effect/cli.py build    [--assets assets/effect] [--build-dir build/default]
    python tools/formats/effect/cli.py verify   [--build-dir build/default]   both, in a fresh directory, the comparison with the ROM, and edits that must be refused
    python tools/formats/effect/cli.py manifest                               write db/assets/effect.txt

`build` extracts the file first when it is missing and never changes one that is there. What each picture is called and where it lies stands in list.txt."""
import argparse
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

from snesdis import profile         # noqa: E402
from snesdis.c816 import to_off     # noqa: E402

FILE = "pictures.txt"
RANGES = ((0xC56A38, 0x1C96, "blocks1", "Effect_Blocks1"), (0xC5F11A, 0xEDA, "blocks2", "Effect_Blocks2"))
HEAD = """# Pictures of the spells out of tiles, rebuilt by tools/formats/effect/cli.py from assets/effect/: docs/formats/effect.md.
# Written by `python tools/formats/effect/cli.py manifest`.
!build {python} tools/formats/effect/cli.py build --build-dir {build}

"""
CELL = re.compile(r"(\d+)/([0-7])(h?)(v?)(!?)")


class EffectError(Exception):
    pass


class Item:
    """One thing of list.txt: words (tile words), packed or bytes (a head that points to lines), lines, flags."""

    def __init__(self, line):
        name, kind, place, size, *more = line.split()
        self.name, self.kind, self.address = name, kind, int(place.replace(":", ""), 16)
        self.width, self.height = map(int, size.split(","))
        self.lines_kind = more[0] if more else None

    def __repr__(self):
        return "%s %s" % (self.kind, self.name)


def items():
    with open(os.path.join(HERE, "list.txt"), encoding="utf-8") as f:
        return [Item(line) for line in f if line.strip() and not line.startswith("#")]


def word(b, at):
    return b[at] | b[at + 1] << 8


def cell_text(w):
    return "%d/%d%s%s%s" % (w & 0x3FF, w >> 10 & 7, "h" if w & 0x4000 else "", "v" if w & 0x8000 else "", "!" if w & 0x2000 else "")


def flag_text(b):
    return "." if b == 0 else "$%02X" % b


# -- out of the ROM

def to_text(rom):
    every = items()
    lines = {i.address: i for i in every if i.kind == "lines"}

    def lines_of(address):
        """name, or name+n for the line n of it"""
        i = max((i for a, i in lines.items() if a <= address), key=lambda i: i.address)
        step = 2 if i.lines_kind == "packed" else 1 + i.width
        n = (address - i.address) // step
        if (address - i.address) % step or n >= i.height or n and i.lines_kind == "packed" and any(rom[to_off(i.address) + 2 * k] == 0 for k in range(n)):
            raise EffectError("%s: no line of it begins at %06X" % (i.name, address))
        return i.name + ("+%d" % n if n else "")
    out = ["# Pictures of the spells out of tiles: docs/formats/effect.md says what the words mean.\n"]
    for i in every:
        o = to_off(i.address)
        if i.kind == "words":
            if (rom[o], rom[o + 1]) != (i.width, i.height):
                raise EffectError("%s is %d,%d" % (i.name, rom[o], rom[o + 1]))
            out.append("\npicture %s %d,%d\n" % (i.name, i.width, i.height))
            for y in range(i.height):
                out.append("  " + " ".join("%-7s" % cell_text(word(rom, o + 2 + 2 * (y * i.width + x))) for x in range(i.width)).rstrip() + "\n")
        elif i.kind in ("packed", "bytes"):
            out.append("\n%s %s %d,%d from %s lines %s\n" % (i.kind, i.name, rom[o], rom[o + 1], cell_text(word(rom, o + 2)), lines_of(i.address & 0xFF0000 | word(rom, o + 4))))
        elif i.kind == "flags":
            out.append("\nflags %s %d,%d\n" % (i.name, i.width, i.height))
            for y in range(i.height):
                out.append("  " + " ".join("%-3s" % flag_text(rom[o + y * i.width + x]) for x in range(i.width)).rstrip() + "\n")
        elif i.lines_kind == "packed":
            out.append("\nlines %s\n" % i.name)
            for _ in range(i.height):
                if rom[o]:
                    if rom[o] != 0xFF and rom[o] != 1:
                        raise EffectError("%s: a run marked %02X" % (i.name, rom[o]))
                    out.append("  run%s %d\n" % ("" if rom[o] == 0xFF else "1", rom[o + 1]))
                    o += 2
                else:
                    out.append("  tiles %s\n" % " ".join("%d" % b for b in rom[o + 1:o + 1 + i.width]))
                    o += 1 + i.width
        else:
            out.append("\nlines %s bytes\n" % i.name)
            for _ in range(i.height):
                out.append("  run %d %s\n" % (rom[o], " ".join(flag_text(b) for b in rom[o + 1:o + 1 + i.width])))
                o += 1 + i.width
    return "".join(out)


def extract(rom, top, only_missing=False):
    path = os.path.join(top, FILE)
    if not (only_missing and os.path.exists(path)):
        os.makedirs(top, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(to_text(rom))


# -- and back

class Tree:
    """data: {address of a range: bytes}; fields: {address: [(offset, target address, form)]}, the pointers from the heads to their lines."""

    def __init__(self, top):
        self.path = os.path.join(top, FILE)
        known = {i.name: i for i in items()}
        found, line_starts = {}, {}
        try:
            with open(self.path, encoding="utf-8-sig") as f:        # an editor may have put a mark in front
                rows = f.read().split("\n")
        except FileNotFoundError:
            raise EffectError("%s is missing" % self.path.replace("\\", "/")) from None
        except UnicodeDecodeError as e:
            raise EffectError("%s: this is not text in UTF-8 (%s)" % (self.path.replace("\\", "/"), e)) from None
        blocks = []
        for n, text in enumerate(rows, 1):
            text = text.split("#")[0].rstrip()
            if not text:
                continue
            if text[0] != " ":
                blocks.append((n, text.split(), []))
            elif not blocks:
                self.fail(n, "a line of a picture before the first picture")
            else:
                blocks[-1][2].append((n, text.split()))
        heads = []
        for n, words, body in blocks:
            kind = {"picture": "words"}.get(words[0], words[0])
            if kind not in ("words", "packed", "bytes", "flags", "lines"):
                self.fail(n, "'%s' is none of picture, packed, bytes, lines, flags" % words[0])
            i = known.get(words[1] if len(words) > 1 else "")
            if i is None or i.kind != kind:
                self.fail(n, "there is no %s %s in the game" % (words[0], words[1] if len(words) > 1 else ""))
            if i.name in found:
                self.fail(n, "%s is already in line %d" % (i.name, found[i.name][0]))
            if kind in ("words", "flags"):
                if len(words) != 3 or words[2] != "%d,%d" % (i.width, i.height):
                    self.fail(n, "%s is %d,%d: the program takes the next one from behind it, so it keeps its size" % (i.name, i.width, i.height))
                data = bytes((i.width, i.height)) if kind == "words" else b""
                self.rows_of(n, i, body, i.height)
                for m, cells in body:
                    if len(cells) != i.width:
                        self.fail(m, "%d places in a line, and %s is %d wide" % (len(cells), i.name, i.width))
                    data += b"".join(self.cell(m, c).to_bytes(2, "little") if kind == "words" else bytes((self.flag(m, c),)) for c in cells)
            elif kind == "lines":
                data, starts = b"", []
                self.rows_of(n, i, body, i.height)
                for m, cells in body:
                    starts.append(len(data))
                    data += self.line(m, i, cells)
                if len(data) != self.length(i, known):
                    self.fail(n, "%s has %d bytes and must keep its %d: as many lines of the kind `tiles` as before" % (i.name, len(data), self.length(i, known)))
                line_starts[i.name] = starts
            else:
                if len(words) != 7 or words[3] != "from" or words[5] != "lines":
                    self.fail(n, "it should be: %s NAME WIDTH,HEIGHT from TILE lines NAME" % words[0])
                m = re.fullmatch(r"(\d+),(\d+)", words[2])
                if not m or not (0 < int(m[1]) <= 32 and 0 < int(m[2]) <= 32):
                    self.fail(n, "'%s' is no size from 1,1 to 32,32" % words[2])
                data = bytes((int(m[1]), int(m[2]))) + self.cell(n, words[4]).to_bytes(2, "little") + bytes(2)
                heads.append((n, i, int(m[1]), int(m[2]), words[6]))
            found[i.name] = n, data
        for i in known.values():
            if i.name not in found:
                self.fail(len(rows), "%s is missing" % i.name)
        self.data, self.fields = {}, {}
        for start, length, _file, _label in RANGES:
            out = bytearray()
            for i in known.values():
                if start <= i.address < start + length:
                    if i.address != start + len(out):
                        raise EffectError("list.txt: %s does not lie at %06X" % (i.name, start + len(out)))
                    out += found[i.name][1]
            if len(out) != length:
                raise EffectError("list.txt: %06X has %d bytes and not %d" % (start, len(out), length))
            self.data[start], self.fields[start] = out, []
        for n, i, width, height, where in heads:
            name, plus, k = where.partition("+")
            to = known.get(name)
            if to is None or to.kind != "lines" or to.lines_kind != i.kind:
                self.fail(n, "%s names the lines %s, and there are none of this kind" % (i.name, name))
            if plus and not re.fullmatch("[0-9]+", k):
                self.fail(n, "'%s' should be a name, or a name, + and the number of a line" % where)
            k = int(k or 0)
            body = next(b for m, w, b in blocks if w[1] == name)
            if k + height > len(body):
                self.fail(n, "%s wants %d lines from line %d of %s, which has %d" % (i.name, height, k, name, len(body)))
            for m, cells in body[k:k + height]:
                wide = len(cells) - (1 if to.lines_kind == "packed" else 2)
                if (cells[0] == "tiles" or to.lines_kind == "bytes") and wide != width:
                    self.fail(m, "a line for %d tiles, and %s (line %d) is %d wide" % (wide, i.name, n, width))
            target = to.address + line_starts[name][k]
            start = next(s for s, length, _f, _l in RANGES if s <= i.address < s + length)
            at = i.address - start + 4
            self.data[start][at:at + 2] = (target & 0xFFFF).to_bytes(2, "little")
            self.fields[start].append((at, target, "ptr16"))
        self.data = {a: bytes(d) for a, d in self.data.items()}

    def fail(self, n, text):
        raise EffectError("%s:%d: %s" % (self.path.replace("\\", "/"), n, text))

    def length(self, i, known):
        after = sorted(j.address for j in known.values() if j.address > i.address)
        end = next(s + length for s, length, _f, _l in RANGES if s <= i.address < s + length)
        return min(after[0] if after else end, end) - i.address

    def rows_of(self, n, i, body, height):
        if len(body) != height:
            self.fail(n, "%s has %d lines and must have %d" % (i.name, len(body), height))

    def cell(self, n, text):
        m = CELL.fullmatch(text)
        if not m or int(m[1]) > 1023:
            self.fail(n, "'%s' is no tile: number from 0 to 1023, /, palette from 0 to 7, then h, v, !" % text)
        return int(m[1]) | int(m[2]) << 10 | (0x4000 if m[3] else 0) | (0x8000 if m[4] else 0) | (0x2000 if m[5] else 0)

    def flag(self, n, text):
        if text == ".":
            return 0
        if not re.fullmatch(r"\$[0-9A-F]{2}", text):
            self.fail(n, "'%s' is neither . nor a number like $40" % text)
        return int(text[1:], 16)

    def number(self, n, text):
        if not re.fullmatch("[0-9]+", text) or int(text) > 255:
            self.fail(n, "'%s' is no number from 0 to 255" % text)
        return int(text)

    def line(self, n, i, cells):
        if i.lines_kind == "bytes":
            if cells[0] != "run" or len(cells) != 2 + i.width:
                self.fail(n, "it should be: run FIRST and %d flags" % i.width)
            return bytes((self.number(n, cells[1]),)) + bytes(self.flag(n, c) for c in cells[2:])
        if cells[0] in ("run", "run1") and len(cells) == 2:
            return bytes((0xFF if cells[0] == "run" else 1, self.number(n, cells[1])))
        if cells[0] == "tiles" and len(cells) == 1 + i.width:
            return bytes(1) + bytes(self.number(n, c) for c in cells[1:])
        self.fail(n, "it should be: run FIRST, or tiles and %d numbers" % i.width)


# what, pattern, what stands there after the edit, words of the message
WRONG = (
    ("a tile too high", r"^(picture Eruption1 .*\n  )\S+", r"\g<1>1024/4", "no tile"),
    ("a palette too high", r"^(picture Eruption1 .*\n  )\S+", r"\g<1>10/8", "no tile"),
    ("a place left out", r"^(picture Eruption1 .*\n  )\S+ +", r"\1", "4 wide"),
    ("a line left out", r"^(picture Eruption1 .*\n)  .*\n", r"\1", "15 lines and must have 16"),
    ("another size", r"^picture Eruption1 4,16", "picture Eruption1 5,16", "keeps its size"),
    ("a picture left out", r"^picture Eruption2 .*\n(  .*\n)+", "", "Eruption2 is missing"),
    ("a picture twice", r"^picture Eruption2 ", "picture Eruption1 ", "is already in line"),
    ("a name that is none", r"^picture Eruption2 ", "picture Vulcan2 ", "there is no picture Vulcan2"),
    ("a word of no meaning", r"^picture Eruption2 ", "image Eruption2 ", "'image' is none of"),
    ("lines that are not there", r"^(packed StoneWall1 .*lines ).*", r"\1Nothing", "names the lines Nothing"),
    ("lines of the other kind", r"^(packed StoneWall1 .*lines ).*", r"\1GodBreathLines1", "none of this kind"),
    ("more lines than there are", r"^(packed StoneWall2 .*lines \w+).*", r"\1+15", "wants 3 lines from line 15"),
    ("a line of tiles for a picture of another width", r"^packed Indignation1 6,", "packed Indignation1 7,", "a line for 6 tiles"),
    ("a flag that is none", r"^(flags ThunderBlade .*\n  )\S+", r"\1h", "neither . nor a number"),
    ("a line of the lines that is no number", r"^(packed StoneWall2 .*lines \w+).*", r"\1+x", "the number of a line"),
    ("a run too high", r"^(lines Steps\n  run1) \d+", r"\1 256", "no number from 0 to 255"),
)
RIGHT = (
    ("another tile", r"^(picture Eruption1 .*\n  )\S+", r"\g<1>7/5hv!"),
    ("another first tile", r"^(packed StoneWall1 .*from )\S+", r"\g<1>7/5"),
    ("a smaller picture out of runs", r"^packed StoneWall9 8,8", "packed StoneWall9 6,5"),
)


def edits(top):
    path, bad = os.path.join(top, FILE), 0
    with open(path, encoding="utf-8") as f:
        before = f.read()
    base = Tree(top).data
    try:
        for what, pattern, after, *message in WRONG + RIGHT:
            text, n = re.subn(pattern, after, before, count=1, flags=re.M)
            if not n:
                raise AssertionError("effect: no place for the edit: %s" % what)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            try:
                got = Tree(top).data
                fine = not message and got != base
                said = "taken"
            except EffectError as e:
                said = str(e)
                fine = bool(message) and message[0] in said and re.search(re.escape(FILE) + r":\d+: ", said)
            if not fine:
                bad += 1
                print("effect: %s: %s" % (what, said))
    finally:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(before)
    print("effect: %d wrong edits refused with file and line, %d right ones taken%s" % (len(WRONG), len(RIGHT), "" if not bad else ": %d NOT AS THEY SHOULD" % bad))
    return int(bool(bad))


def verify(rom, build_dir):
    top = os.path.join(build_dir, "verify", "effect")
    shutil.rmtree(top, ignore_errors=True)
    extract(rom, top)
    data = Tree(top).data
    bad = [label for a, length, _f, label in RANGES if data[a] != rom[to_off(a):to_off(a) + length]]
    print("effect: %d pictures and lists of lines, %d bytes: %s" % (len(items()), sum(r[1] for r in RANGES), "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad)) | edits(top)


def assets_dir():
    return os.path.join(os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets"), "effect")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "manifest"))
    ap.add_argument("--assets", default=assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(profile.current().root, "build", "default"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            extract(rom, a.assets)
        elif a.command == "build":
            extract(rom, a.assets, only_missing=True)
            data = Tree(a.assets).data
            out = os.path.join(a.build_dir, "assets", "effect")
            os.makedirs(out, exist_ok=True)
            for start, _length, file, _label in RANGES:
                with open(os.path.join(out, file + ".bin"), "wb") as f:
                    f.write(data[start])
        elif a.command == "verify":
            return verify(rom, a.build_dir)
        else:
            with open(os.path.join(profile.current().root, "db", "assets", "effect.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(HEAD + "".join("%02X:%04X  +$%X  {build}/assets/effect/%s.bin  label=%s\n" % (s >> 16, s & 0xFFFF, n, file, label) for s, n, file, label in RANGES))
    except EffectError as e:
        print("effect: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
