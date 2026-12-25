"""The names of the people who made the game (docs/formats/text.md, "Names of the makers"): in the opening (bank C0) and at the end (bank C8).

Opening: a list of addresses in the order of showing, 0 at its end; each names a length byte, a line, 0, a length byte, a line, 0. The first length
is said once more in front, for the longer line of both. List and lines together keep their size: animations in other banks name places of bank C0
behind them by addresses that no table of db/ has yet, and the bank has no free byte. What is left is filled with 0 at the end. End: strings with 0 behind each; an empty string has a byte of empty lines behind it.
In the files a ” is the sign " of the font.
"""
import re

LIST, LINES, LINES_END = 0xC09F88, 0xC09FB6, 0xC0A295
CAST, ROLL, ROLL_END = 0xC8CBBF, 0xC8CC5E, 0xC8D237
OPENING_LETTERS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz -")
WIDTHS = 0xC8CB09               # two bytes for each letter from $20 to $7A: tile, width in tiles of 8 dots | $80: upper half of the tiles


class CreditsError(Exception):
    """(line or None, reason)"""


def _string(data, at):
    end = data.index(0, at)
    return data[at:end].decode("ascii"), end + 1


def show_opening(rom):
    words = [int.from_bytes(rom[a:a + 2], "little") for a in range(LIST & 0x3FFFFF, LINES & 0x3FFFFF, 2)]
    out = []
    for address in sorted(words[:-1]):
        at = LIST & 0x3F0000 | address
        a, at = _string(rom, at + 2)
        b, at = _string(rom, at + 1)
        out.append('%-3d "%s" "%s"' % (words.index(address) + 1, a, b))
    return out


def pack_opening(text):
    """-> (list, lines, places in the list)"""
    order, lines = {}, bytearray()
    for i, line in enumerate(text.split("\n"), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        m = re.fullmatch(r'(\d+)\s+"([^"]+)"\s+"([^"]+)"', line)
        if not m:
            raise CreditsError(i, 'a line is like  3  "What"  "WHO"')
        for s in m.groups()[1:]:
            if set(s) - OPENING_LETTERS:
                raise CreditsError(i, "the font of the opening has only A-Z, a-z, blank and -, no %s" % sorted(set(s) - OPENING_LETTERS)[0])
            if len(s) > 31:
                raise CreditsError(i, "%d letters; 31 of 8 dots fit on the screen" % len(s))
        n = int(m[1])
        if n in order:
            raise CreditsError(i, "place %d is given twice" % n)
        order[n] = len(lines)
        a, b = m[2], m[3]
        lines += bytes([max(len(a), len(b)), len(a)]) + a.encode() + bytes([0, len(b)]) + b.encode() + b"\0"
    if not order:
        raise CreditsError(None, "no name in the file")
    if sorted(order) != list(range(1, len(order) + 1)):
        raise CreditsError(None, "the numbers in front must be 1, 2, 3 ... without a gap")
    room = LINES_END - LIST - 2 * len(order) - 2
    if len(lines) > room:
        raise CreditsError(None, "%d bytes too long: list and names have %d bytes, and nothing behind them can move" % (len(lines) - room, LINES_END - LIST))
    lines += bytes(room - len(lines))
    first = (LINES & 0xFFFF) + 2 * (len(order) - ((LINES - LIST) // 2 - 1))
    return b"".join((first + order[n]).to_bytes(2, "little") for n in sorted(order)) + b"\0\0", bytes(lines), [order[n] for n in sorted(order)]


def show_end(rom):
    """-> lines of the file: the pages of the actors, then what rolls."""
    out, at = ["pages:"], CAST & 0x3FFFFF
    while rom[at]:
        a, at = _string(rom, at)
        b, at = _string(rom, at)
        out.append('"%s" "%s"' % (a, b))
    out += ["", "roll:"]
    at += 1
    while rom[at] != 0xFF:
        if rom[at] == 0:
            out.append("gap %d" % rom[at + 1])
            at += 2
        else:
            s, at = _string(rom, at)
            out.append('"%s"' % s.replace('"', "”"))
    return out


def widths(rom):
    return {chr(0x20 + i): rom[(WIDTHS & 0x3FFFFF) + 2 * i + 1] & 0x7F for i in range(0x5B)}


def pack_end(text, width):
    """-> (pages, roll)"""
    out, part = {"pages:": bytearray(), "roll:": bytearray()}, None
    for i, line in enumerate(text.split("\n"), 1):
        line = line.split("//")[0].strip()
        if not line:
            continue
        if line in out:
            part = line
            continue
        strings = re.findall(r'"([^"]+)"', line)
        m = re.fullmatch(r"gap (\d+)", line)
        if part == "roll:" and m and 1 <= int(m[1]) <= 255:
            out[part] += bytes([0, int(m[1])])
            continue
        if re.sub(r'"[^"]+"', "", line).strip() or len(strings) != {"pages:": 2, "roll:": 1}.get(part):
            raise CreditsError(i, 'under `pages:` a line is "WHO" "WHO", under `roll:` it is "WORDS" or `gap 1` to `gap 255`')
        for s in strings:
            s = s.replace("”", '"')
            bad = [c for c in s if not width.get(c)]
            if bad:
                raise CreditsError(i, "the font of the credits has no %s" % bad[0])
            if sum(width[c] for c in s) > 63:
                raise CreditsError(i, "%d tiles of 8 dots are too wide: 63 fit on the screen" % sum(width[c] for c in s))
            out[part] += s.encode() + b"\0"
    if not out["pages:"] or not out["roll:"]:
        raise CreditsError(None, "`pages:` and `roll:` need lines")
    return bytes(out["pages:"]) + b"\0", bytes(out["roll:"]) + b"\xff"
