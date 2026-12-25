"""The table of docs/scene.md: the 142 scenes in code, with their headers and the scripts that start them.

    python tools/game/scenepage.py write      puts it between the marks in docs/scene.md
    python tools/game/scenepage.py check      the page has it as it is, and every name the page gives in `code` exists
    python tools/game/scenepage.py uses       how often each script starts each scene
"""
import collections
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [p for p in (ROOT, os.path.join(ROOT, "tools", "formats", "script"), os.path.join(ROOT, "toolkit"), os.path.join(ROOT, "tools")) if p not in sys.path]

PAGE = os.path.join(ROOT, "docs", "scene.md")
TABLE, COUNT = 0x49A4D, 142
MARKS = "<!-- scenes: written by tools/game/scenepage.py -->\n", "<!-- end of scenes -->"
START = 0x0F                        # the script command start_scene


def lines(pattern):
    for path in sorted(glob.glob(os.path.join(ROOT, "db", *pattern.split("/")))):
        with open(path, encoding="utf-8") as f:
            for line in f:
                yield line.rstrip("\n")


def names():
    """{address: label}, {address: header}"""
    label, head = {}, collections.defaultdict(list)
    for line in lines("modules/*/labels.txt"):
        p = line.split("#")[0].split()
        if len(p) == 3 and p[1] != "local":
            label[int(p[0].replace(":", ""), 16)] = p[2]
    for line in lines("modules/*/comments.txt"):
        m = re.match(r"(\w\w):(\w{4}) head (.*)", line)
        if m:
            head[int(m[1] + m[2], 16)].append(m[3])
    return label, {a: " ".join(t) for a, t in head.items()}


def starts(rom):
    """{scene: {script: how often}}; a scene out of a variable stands under None"""
    import scriptdocs as D
    out = collections.defaultdict(collections.Counter)
    for i, script in enumerate(D.decoded(rom)):
        for op in D.ops(script):
            if op.code == START:
                n = op.args[0]
                out[n if isinstance(n, int) else None][i] += 1
    return out


def table(rom):
    label, head = names()
    use = starts(rom)
    out = ["| | Routine | What it shows, what it changes, how it ends | Scripts |", "|---|---|---|---|"]
    for n in range(COUNT):
        a = 0xC40000 | rom[TABLE + 2 * n] | rom[TABLE + 2 * n + 1] << 8
        text = re.split(r" (?:Called with|In:|Needs|Any widths|Clobbers)\b", head[a])[0]
        text = re.sub(r"^Scenes? %d(?: of the scripts)?[.,;:] ?" % n, "", text)
        where = ", ".join("%d%s" % (s, " (%d)" % c if c > 1 else "") for s, c in sorted(use[n].items()))
        out.append("| %d | `%s` `%04X` | %s | %s |" % (n, label[a], a & 0xFFFF, text[:1].upper() + text[1:], where or "none"))
    return out


def unknown(text):
    """Names in `code` that look like ours and are in no file of the database"""
    have = set(names()[0].values())
    for pattern in ("modules/*/ram.txt", "modules/*/structs.txt", "modules/*/consts.txt", "*/structs.txt"):
        for line in lines(pattern):
            have |= set(line.split("note=")[0].split()[:4])
    with open(os.path.join(ROOT, "tools", "formats", "script", "scriptlang.py"), encoding="utf-8") as f:
        have |= set(re.findall(r'\("(\w+)", \d\)', f.read()))         # cells of the game, as the scripts call them
    words = re.findall(r"`([A-Za-z_]\w+)`", text)
    return sorted({w for w in words if re.fullmatch(r"[A-Z]\w*[a-z]\w*_\w+|[a-z]+[A-Z]\w*|KIND_\w+", w) and w not in have})


def main():
    if sys.argv[1:] not in (["write"], ["check"], ["uses"]):
        raise SystemExit(__doc__)
    from snesdis import profile
    rom = profile.current().read_rom()
    if sys.argv[1] == "uses":
        use = starts(rom)
        for n in list(range(COUNT)) + [None]:
            print("%-8s %3d  %s" % ("variable" if n is None else n, sum(use[n].values()), " ".join("%d:%d" % x for x in sorted(use[n].items()))))
        print("%d starts" % sum(sum(c.values()) for c in use.values()))
        return 0
    with open(PAGE, encoding="utf-8") as f:
        text = f.read()
    i, j = text.index(MARKS[0]) + len(MARKS[0]), text.index(MARKS[1])
    new = text[:i] + "\n" + "\n".join(table(rom)) + "\n\n" + text[j:]
    if sys.argv[1] == "write" and new != text:
        with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        text = new
    strange = unknown(text)
    for page in ("engine.md",):
        with open(os.path.join(ROOT, "docs", page), encoding="utf-8") as f:
            strange += unknown(f.read())
    if strange:
        print("names that the database does not have: " + ", ".join(strange))
    print("scenepage: the table %s, %d strange names" % ("is as in the ROM and the database" if new == text else "DIFFERS: python tools/game/scenepage.py write", len(strange)))
    return int(new != text or bool(strange))


if __name__ == "__main__":
    sys.exit(main())
