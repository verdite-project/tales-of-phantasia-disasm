"""The tables of docs/menu.md that come out of the ROM and the database: buttons, things that can be used, fields of a save.

    python tools/game/menupage.py write      puts them between the marks in docs/menu.md
    python tools/game/menupage.py check      the page has them as they are, and every name the page gives in `code` exists
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (ROOT, os.path.join(ROOT, "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from tools.game import saveslot     # noqa: E402

PAGE = os.path.join(ROOT, "docs", "menu.md")
STATES, COUNT = 0x215E8, 86
KEYS = ("confirm", "cancel", "menu", "target", "L", "R", "up", "down", "left", "right")
THINGS = 0x6F7FD


def lines(pattern):
    for path in sorted(glob.glob(os.path.join(ROOT, "db", *pattern.split("/")))):
        with open(path, encoding="utf-8") as f:
            for line in f:
                yield line.rstrip("\n")


def names():
    """{address: label}, {address: header}"""
    label, head = {}, {}
    for line in lines("modules/*/labels.txt"):
        p = line.split("#")[0].split()
        if len(p) == 3 and p[1] != "local":
            label[int(p[0].replace(":", ""), 16)] = p[2]
    for line in lines("modules/menu/comments.txt"):
        a, kind, text = line.split(" ", 2) if line.count(" ") > 1 else ("", "", "")
        if kind == "head":
            a = int(a.replace(":", ""), 16)
            head[a] = (head.get(a, "") + " " + text).strip()
    return label, head


def cells():
    """[(address, size, name)] of the work RAM that all code calls so"""
    out = []
    for line in lines("modules/*/ram.txt"):
        m = re.match(r"7E:(\w{4})\s+(\$?\w+)\s+(\w+)(.*)", line)
        if m and " in=" not in m[4].split("note=")[0]:
            out.append((int(m[1], 16), int(m[2][1:], 16) if m[2][0] == "$" else int(m[2]), m[3]))
    return out


def fields(struct):
    out, on = [], False
    for line in lines("modules/*/structs.txt"):
        p = line.split("#")[0].split()
        if p[:1] == ["struct"]:
            on = p[1] == struct
        elif on and len(p) > 2 and p[0][0] == "$" and "view=enemy" not in p:
            out.append((int(p[0][1:], 16), int(p[1]), p[2]))
    return out


def called(a, known):
    for at, size, name in sorted(known, key=lambda k: (k[0] != a, k[1])):
        if at <= a < at + size:
            return "`%s`" % name + ("+%d" % (a - at) if a > at else "")
    return ""


def buttons(rom, label, _head):
    state = {}
    for line in lines("modules/menu/consts.txt"):
        p = line.split("#")[0].split()
        if len(p) == 3 and p[2] == "MenuState":
            state[int(p[1].strip("$"), 16)] = p[0]
    out = ["| State | | Buttons |", "|---|---|---|"]
    for s in range(COUNT):
        do = []
        for k, key in enumerate(KEYS):
            o = STATES + 20 * s + 2 * k
            name = label[0xC20000 | rom[o] | rom[o + 1] << 8]
            if name != "Menu_NoButton":
                do.append((key, name[5:]))
        text = []
        for name in dict.fromkeys(n for _k, n in do):
            text.append("%s `%s`" % (", ".join(k for k, n in do if n == name), name))
        out.append("| `$%02X` | `%s` | %s |" % (s, state[s], "; ".join(text)))
    return out


def things(rom, label, head):
    out, o = ["| Thing | Routine | |", "|---|---|---|"], THINGS
    while rom[o] | rom[o + 1] << 8 != 0xFFFF:
        n, a = rom[o] | rom[o + 1] << 8, 0xC60000 | rom[o + 2] | rom[o + 3] << 8
        text = re.split(r" (?:In|Out|Clobbers|Needs)[: ]", re.sub(r"^Thing \$\w+: ", "", head[a]))[0]
        out.append("| `$%X` | `%s` | %s |" % (n, label[a], re.sub(r" ?\((?:Menu_\w+)\)", "", text)))
        o += 4
    return out


def rows(entries, known, at):
    """Table rows of fields one behind the other from byte `at` on, and the next free byte"""
    out, bit = [], 0
    for a, size, width in entries:
        if size:
            at, bit = at + (bit > 0), 0
            place, count = "%d" % at, "%d" % size
            at += size
        else:
            place, count = "%d.%d" % (at, bit), "%d bit%s" % (width, "s" if width > 1 else "")
            at, bit = at + (bit + width) // 8, (bit + width) % 8
        yield place, count, a
    yield "%d" % (at + (bit > 0)), "", None


def save(rom, _label, _head):
    known, member = cells(), fields("Fighter")
    entries = saveslot.entries(rom, saveslot.MEMBER_LIST, 1)
    out = ["| At | Bytes | Cell | Name |", "|---|---|---|---|"]

    def add(what, at, names_, form):
        for place, count, a in rows(what, names_, at):
            if a is None:
                return int(place)
            out.append("| %s | %s | %s | %s |" % (place, count, form % a if a else "-", called(a, names_) if a else "nothing"))
    out.append("| 0 | 5 | - | sign: the bytes at `Save_Letters` |")
    out.append("| 5 | 1 | - | number of the slot, 0 to 2 |")
    out.append("| 6 | 2 | - | place of the checksum |")
    at = add([(a, n, 0) for a, n in saveslot.BEFORE], saveslot.HEAD, known, "`7E:%04X`")
    first = at
    size = int(list(rows(entries, member, 0))[-1][0])
    out.append("| %d | 6 x %d | `7E:6A91` | `members`, the fields of the second table for each |" % (at, size))
    at = add([(a, n, 0) for a, n in saveslot.BETWEEN], first + 6 * size, known, "`7E:%04X`")
    others = saveslot.entries(rom, saveslot.OTHER_LIST, 0)
    last = next(i for i, e in enumerate(others) if e[0] == 0)
    at = add(others[:last], at, known, "`7E:%04X`")
    empty = sum(e[1] for e in others[last:])
    out.append("| %d | %d | - | nothing: %d fields without an address |" % (at, empty, len(others) - last))
    out.append("| %d | 1 | - | checksum: with it the sum of all bytes is 0 |" % (at + empty))
    out += ["", "| In a member | Bytes | Field | Name |", "|---|---|---|---|"]
    add(entries, 0, member, "`+$%02X`")
    return out


PARTS = {"buttons": buttons, "things": things, "save": save}


def page(text):
    rom = saveslot_rom()
    label, head = names()
    for name, make in PARTS.items():
        a, b = "<!-- %s: written by tools/game/menupage.py -->\n" % name, "<!-- end of %s -->" % name
        if text.count(a) != 1 or text.count(b) != 1:
            raise SystemExit("menupage: docs/menu.md has no place for %s" % name)
        i, j = text.index(a) + len(a), text.index(b)
        text = text[:i] + "\n" + "\n".join(make(rom, label, head)) + "\n\n" + text[j:]
    return text


def saveslot_rom():
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        return f.read(0x100000)


def unknown(text):
    """Names in `code` that look like ours and are in no file of the database"""
    have = set(names()[0].values()) | {c[2] for c in cells()}
    for line in lines("modules/*/ram.txt"):
        p = line.split()
        if len(p) > 2 and ":" in p[0]:
            have.add(p[2])
    for pattern in ("*/structs.txt", "modules/*/structs.txt"):
        for line in lines(pattern):
            p = line.split()
            have |= set(p[1:2]) if p[:1] == ["struct"] else {p[2]} if len(p) > 2 and p[0][:1] == "$" else set()
    for line in lines("modules/*/consts.txt"):
        have |= set(line.split()[:1])
    out = set()
    for w in re.findall(r"`([A-Za-z_]\w+)`", re.sub(r"<!-- buttons.*?<!-- end of buttons -->", "", text, flags=re.S)):
        if re.fullmatch(r"(?:Menu|Shop|Bag|Save|Title|SoundTest|AT|PAGE)_\w+|[a-z]+[A-Z]\w*", w) and w not in have:
            out.add(w)
    return sorted(out)


def main():
    if sys.argv[1:] not in (["write"], ["check"]):
        raise SystemExit(__doc__)
    with open(PAGE, encoding="utf-8") as f:
        text = f.read()
    new, strange = page(text), unknown(text)
    if sys.argv[1] == "write" and new != text:
        with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        text = new
    if strange:
        print("names that the database does not have: " + ", ".join(strange))
    print("menupage: %d tables %s, %d strange names" % (len(PARTS), "as in the ROM" if new == text else "DIFFER from the ROM: python tools/game/menupage.py write", len(strange)))
    return int(new != text or bool(strange))


if __name__ == "__main__":
    sys.exit(main())
