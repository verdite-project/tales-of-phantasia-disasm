"""The texts of the menus, battles and credits as files (docs/formats/text.md). The texts of the maps stand in assets/script/.

    python tools/formats/text/cli.py extract  [--assets assets/text]
    python tools/formats/text/cli.py build    [--assets assets/text] [--build-dir build/default]
    python tools/formats/text/cli.py verify   [--build-dir build/text]      both, in a fresh directory, and the comparison with the ROM
    python tools/formats/text/cli.py stats                                  counts what the ROM holds
    python tools/formats/text/cli.py uses                                   the numbers that the code holds, by section
    python tools/formats/text/cli.py errors                                 wrong files must be refused with their line
    python tools/formats/text/cli.py manifest                               write db/assets/text.txt
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (_ROOT, os.path.join(_ROOT, "tools"), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import textfiles as F           # noqa: E402
import textsmall as S           # noqa: E402
from snesdis import profile     # noqa: E402


def verify(rom, build_dir):
    top = os.path.join(build_dir, "verify", "text")
    shutil.rmtree(top, ignore_errors=True)
    F.extract(rom, top)
    bad = F.compare(rom, F.build(rom, top))
    print("text: %d ranges, %d bytes: %s" % (len(F.ranges()), sum(b - a for a, b, _n, _l in F.ranges()), "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad))


def stats(rom):
    for which in S.SETS:
        entries = S.decode(which, rom)
        own = [lines for _n, lines in entries if not isinstance(lines, int)]
        print("%s: %d numbers, %d texts, %d bytes; the longest line has %d letters" % (
            which.name, len(entries), len(own), which.ids - which.texts, max(len(S.SPECIAL.sub("", line)) for lines in own for line in lines)))
        for _w, first, last, what, _p in [s for s in F.sections() if s[0] == which.name]:
            print("  %5d-%-5d %4d  %s" % (first, last, sum(first <= n <= last for n, _l in entries), what))


def uses(rom):
    """The numbers that instructions hold (`lda #n`, `adc #n` with 16 bits) in front of a call of one of the readers, and in the lists of the menus."""
    import textuses
    textuses.show(rom)


WRONG = [("short.txt", '3000 "x', "line is like"), ("short.txt", '3000 "漢"', "no letter"), ("short.txt", '5 = 6', "no text of its own"), ("short.txt", '5 "A"\n5 "B"', "as well"),
         ("long.txt", '70000 "A"', "65535"), ("long.txt", '7 "{text 9}"', "no long text"), ("long.txt", '7 "{word 9}"', "knows"), ("opening.txt", '1 "A" "1"', "only A-Z"),
         ("opening.txt", '2 "A" "B"', "1, 2, 3"),
         ("opening.txt", "\n".join('%d "%s" "%s"' % (n, "A" * 30, "B" * 30) for n in range(1, 13)), "too long"), ("end.txt", 'pages:\n"A"', "WHO"), ("end.txt", 'roll:\n"{"', "has no"), ("end.txt", 'roll:\ngap 0', "gap 1")]


def errors(rom, build_dir):
    top, bad = os.path.join(build_dir, "errors", "text"), 0
    for name, text, why in WRONG:
        shutil.rmtree(top, ignore_errors=True)
        F.extract(rom, top)
        with open(os.path.join(top, name), "w", encoding="utf-8") as f:
            f.write(text + "\n")
        try:
            F.build(rom, top)
            said = "nothing"
        except F.FileError as e:
            said = str(e)
        if why not in said or name not in said:
            print("%s with %r: %s" % (name, text, said))
            bad += 1
    print("text errors: %d wrong files, %d not refused as they should be" % (len(WRONG), bad))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "stats", "uses", "errors", "manifest"))
    ap.add_argument("--assets", default=F.assets_dir())
    ap.add_argument("--build-dir")
    a = ap.parse_args()
    rom, root = profile.current().read_rom(), profile.current().root
    try:
        if a.command == "extract":
            F.extract(rom, a.assets)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                F.extract(rom, a.assets)
            out = os.path.join(a.build_dir or os.path.join(root, "build", "default"), "assets", "text")
            os.makedirs(out, exist_ok=True)
            for name, data in F.build(rom, a.assets).items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command in ("verify", "errors"):
            return globals()[a.command](rom, a.build_dir or os.path.join(root, "build", "text"))
        elif a.command == "stats":
            stats(rom)
        elif a.command == "uses":
            uses(rom)
        else:
            with open(os.path.join(root, "db", "assets", "text.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(F.manifest())
    except F.FileError as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
