"""Figures of the battles as text: poses, pictures, sprites and boxes (docs/formats/figure.md).

    python tools/formats/figure/cli.py extract  [--assets assets/figure]
    python tools/formats/figure/cli.py build    [--assets assets/figure] [--build-dir build/default]
    python tools/formats/figure/cli.py verify   [--build-dir build/default]   both, in a fresh directory, the comparison with the ROM, and edits that must be refused
    python tools/formats/figure/cli.py count                                  what is in the files
    python tools/formats/figure/cli.py manifest                               write db/assets/figure.txt

`build` extracts missing files first and never changes one that is there."""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import figbase as B                 # noqa: E402
import figbuild                     # noqa: E402
import figrom                       # noqa: E402
from snesdis import profile         # noqa: E402
from snesdis.c816 import to_off     # noqa: E402

HEAD = """# Figures of the battles, rebuilt by tools/formats/figure/cli.py from assets/figure/: docs/formats/figure.md.
# Written by `python tools/formats/figure/cli.py manifest`.
!build {python} tools/formats/figure/cli.py build --build-dir {build}

"""


def verify(rom, build_dir):
    import figwrong
    top = os.path.join(build_dir, "verify", "figure")
    shutil.rmtree(top, ignore_errors=True)
    figbuild.extract(rom, top)
    data = figbuild.Tree(top).data
    bad = [p.key for p in B.parts() if data[p.address] != rom[to_off(p.address):to_off(p.address) + p.length]]
    print("figure: %d ranges in %d files, %d bytes: %s" % (len(B.parts()), len(figbuild.by_file()), sum(p.length for p in B.parts()), "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad)) | figwrong.run(top)


def count(rom):
    r = figrom.Reader(rom)
    names = {}
    for parts in r.files().values():
        for _part, items in parts:
            for i in items:
                k = "unused " + i.kind if i.name.startswith("unused") else i.kind
                n, size = names.get(k, (0, 0))
                names[k] = n + 1, size + B.size_of(i)
    for k, (n, size) in sorted(names.items()):
        print("%-16s %5d  %7d bytes" % (k, n, size))
    print("%-16s %5d  %7d bytes" % ("boxes", len(r.box_list()), r.boxes.length))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "count", "manifest"))
    ap.add_argument("--assets", default=B.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(profile.current().root, "build", "default"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            figbuild.extract(rom, a.assets)
        elif a.command == "build":
            figbuild.extract(rom, a.assets, only_missing=True)
            data = figbuild.Tree(a.assets).data
            out = os.path.join(a.build_dir, "assets", "figure")
            os.makedirs(out, exist_ok=True)
            for p in B.parts():
                with open(os.path.join(out, p.key + ".bin"), "wb") as f:
                    f.write(data[p.address])
        elif a.command == "verify":
            return verify(rom, a.build_dir)
        elif a.command == "count":
            return count(rom)
        else:
            with open(os.path.join(profile.current().root, "db", "assets", "figure.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(HEAD + "".join("%02X:%04X  +$%X  {build}/assets/figure/%s.bin  label=%s\n" % (p.address >> 16, p.address & 0xFFFF, p.length, p.key, p.label)
                                       for p in sorted(B.parts(), key=lambda p: p.address)))
    except B.FigureError as e:
        print("figure: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
