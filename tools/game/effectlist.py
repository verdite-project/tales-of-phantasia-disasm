"""The pictures of the spells: which spell begins which, and what each uses of the hardware (docs/effect.md).

    python tools/game/effectlist.py [--src build/default/src]       a table in Markdown

Read from the ROM: Battle_BeginSpell's table at C1:EA71 (spell 1 to 86; its routines call the picture's Start), Effect_Routines at C5:0026, and the packed block of
the spell at C1:EB3E. Read from the source tree of a build: which registers a picture gives to the HDMA channels 1 to 7, with what it calls in bank C5, whether it
switches to mode 7."""
import argparse
import collections
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPELLS, PICTURES = 86, 58
REGISTERS = {0x05: "BGMODE", 0x0D: "BG1HOFS", 0x0E: "BG1VOFS", 0x0F: "BG2HOFS", 0x10: "BG2VOFS", 0x11: "BG3HOFS", 0x12: "BG3VOFS", 0x1B: "M7A, M7B", 0x1C: "M7B", 0x1D: "M7C", 0x1E: "M7D",
             0x26: "WH0, WH1", 0x28: "WH2, WH3", 0x2C: "TM", 0x2D: "TS", 0x32: "COLDATA", 0x22: "CGDATA", 0x30: "CGWSEL", 0x31: "CGADSUB"}


def word(b, at):
    return b[at] | b[at + 1] << 8


def begun(rom, starts):
    """{spell: the routine it calls}, [spells that begin something else]"""
    out, other = {}, []
    for n in range(1, SPELLS + 1):
        a = 0x10000 + word(rom, 0x1EA71 + 2 * n - 2)
        name = starts.get(rom[a + 4] | word(rom, a + 5) << 8) if rom[a] == 0x8C and rom[a + 3] == 0x22 else None
        if name:
            out[n] = name
        else:
            other.append(n)
    return out, other


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", default=os.path.join(ROOT, "build", "default", "src"))
    o = ap.parse_args()
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        rom = f.read()
    with open(os.path.join(ROOT, "db", "modules", "effect", "labels.txt"), encoding="utf-8") as f:
        labels = {int(m[1], 16): m[2] for m in re.finditer(r"^C5:(\w{4}) routine (\w+)", f.read(), re.M)}
        f.seek(0)
        starts = {int(m[1] + m[2], 16): m[3] for m in re.finditer(r"^(C[56]):(\w{4}) routine (\w+)_Start\b", f.read(), re.M)}
    if not os.path.isdir(os.path.join(o.src, "effect")):
        raise SystemExit("effectlist: %s has no source of the module effect; `python tools/build.py` makes it, or name the tree with --src" % o.src)
    bodies, now = collections.defaultdict(list), None
    for name in sorted(os.listdir(os.path.join(o.src, "effect"))):
        with open(os.path.join(o.src, "effect", name), encoding="utf-8") as f:
            for line in f:
                m = re.match(r"([A-Za-z]\w*):", line)
                now = m[1] if m else now
                bodies[now].append(line.split(";")[0].strip())
    spells, other = begun(rom, starts)
    print("| | Picture | Spells | HDMA to | |\n|---|---|---|---|---|")
    for n in range(1, PICTURES + 1):
        run = labels.get(word(rom, 0x50026 + 2 * n - 2))
        name = run[:-4]
        mine, todo, hdma = set(), [r for r in bodies if r and r.startswith(name + "_")], {}
        table = "\n".join(bodies.get(name + "_Steps", []))
        todo += re.findall(r"loword\((\w+)\)", table)
        while todo:
            r = todo.pop()
            if r in mine or r not in bodies or r.startswith("Missile_"):
                continue
            mine.add(r)
            text = "\n".join(bodies[r])
            todo += [c for c in re.findall(r"(?:jsr|jsl|jmp|bra|jml) (?:f:|a:)?(\w+)", text) if c.startswith("Effect_") or c.startswith(name)]
            for m in re.finditer(r"lda #\$(\w\w)\nsta [az]:<?BBAD([1-7])", text):
                hdma[int(m[1], 16)] = 1
        text = "\n".join(line for r in mine for line in bodies[r])
        more = ["mode 7"] if re.search(r"M7|Mode7", " ".join(mine) + text) else []
        print("| %d | `%s` | %s | %s | %s |" % (n, name, ", ".join("$%02X" % s for s, p in spells.items() if p == name) or "-", ", ".join(REGISTERS.get(v, "$21%02X" % v) for v in sorted(hdma)) or "-", ", ".join(more)))
    print("\nspells with a picture %d, without %d: %s" % (len(spells), len(other), " ".join("$%02X" % s for s in other)))


if __name__ == "__main__":
    sys.exit(main())
