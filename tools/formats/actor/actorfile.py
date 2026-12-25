"""The files of the codec: lines of numbers under a line with a name (docs/formats/actor.md). Every error names the file and the line."""
import re

TILE = re.compile(r"\$([0-9A-Fa-f]{1,3})/([0-7])/([0-3])(h?)(v?)")


class ActorError(ValueError):
    pass


class Line:
    """number: of the line in the file; words: what stands on it."""

    def __init__(self, path, number, words):
        self.path, self.number, self.words = path, number, words

    def fail(self, text):
        raise ActorError("%s, line %d: %s" % (self.path, self.number, text))

    def want(self, count, what):
        if len(self.words) != count:
            self.fail("%d words and not %d: %s" % (len(self.words), count, what))
        return self.words

    def whole(self, text, low, high, what):
        try:
            v = int(text[1:], 16) if text.startswith("$") else int(text)
        except ValueError:
            self.fail("%s must be a number, not %r" % (what, text))
        if not low <= v <= high:
            self.fail("%s must be from %d to %d, not %s" % (what, low, high, text))
        return v


def blocks(path):
    """[(Line of the head, [Lines below it])]. A head ends with a colon or has one behind its name; what stands behind it are its words."""
    path = path.replace("\\", "/")
    try:
        with open(path, encoding="utf-8-sig") as f:             # an editor may have put a mark in front
            text = f.read().split("\n")
    except FileNotFoundError:
        raise ActorError("%s is missing" % path) from None
    except UnicodeDecodeError as e:
        raise ActorError("%s: %s" % (path, e)) from None
    out = []
    for n, line in enumerate(text, 1):
        line = line.split("#")[0]
        if not line.strip():
            continue
        if ":" in line:
            out.append((Line(path, n, line.replace(":", " : ", 1).split()), []))
        elif not out:
            Line(path, n, []).fail("a line with a name and a colon must come first")
        else:
            out[-1][1].append(Line(path, n, line.split()))
    return out


def number(size, signed=False):
    """(bytes, to text, from text) of a column that is a number."""
    low, high = (-(1 << 8 * size - 1), (1 << 8 * size - 1) - 1) if signed else (0, (1 << 8 * size) - 1)
    return size, lambda b: str(int.from_bytes(b, "little", signed=signed)), \
        lambda line, text, what: line.whole(text, low, high, what).to_bytes(size, "little", signed=signed)


def show_tile(b):
    w = int.from_bytes(b, "little")
    return "$%03X/%d/%d%s%s" % (w & 0x1FF, w >> 9 & 7, w >> 12 & 3, "h" if w & 0x4000 else "", "v" if w & 0x8000 else "")


def read_tile(line, text, what):
    m = TILE.fullmatch(text)
    if not m or int(m[1], 16) > 0x1FF:
        line.fail("%s must be a tile like $0A0/6/2hv (tile $000 to $1FF, palette 0 to 7, priority 0 to 3, h and v turned over), not %r" % (what, text))
    return (int(m[1], 16) | int(m[2]) << 9 | int(m[3]) << 12 | (0x4000 if m[4] else 0) | (0x8000 if m[5] else 0)).to_bytes(2, "little")


def low_tile():
    return 1, lambda b: "$%02X" % b[0], lambda line, text, what: bytes([line.whole(text, 0, 255, what)])


BYTE, SBYTE, WORD, SWORD, TILES, LOW = number(1), number(1, True), number(2), number(2, True), (2, show_tile, read_tile), low_tile()
