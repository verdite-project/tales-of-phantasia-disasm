"""Words, windows, places and lists of the menus as text (docs/formats/menu.md).

    python tools/formats/menu/cli.py extract  [--assets assets/menu]
    python tools/formats/menu/cli.py build    [--assets assets/menu] [--build-dir build/default]
    python tools/formats/menu/cli.py verify   [--build-dir build/default]   both, in a fresh directory, and the comparison with the ROM
    python tools/formats/menu/cli.py manifest                               write db/assets/menu.txt

`build` extracts missing files first and never changes one that is there.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import menutables as T                  # noqa: E402
import menutree as M                    # noqa: E402
from snesdis import profile             # noqa: E402

HEAD = """# Words, windows, places and lists of the menus, rebuilt by tools/formats/menu/cli.py from assets/menu/: docs/formats/menu.md.
# Written by `python tools/formats/menu/cli.py manifest`.
!build {python} tools/formats/menu/cli.py build --build-dir {build}

"""


def verify(rom, build_dir):
    top = os.path.join(build_dir, "verify", "menu")
    shutil.rmtree(top, ignore_errors=True)
    M.extract(rom, top)
    bad = M.compare(rom, M.build(top))
    print("menu: %d ranges, %d bytes in %d files: %s" % (len(T.ranges()), sum(r[1] for r in T.ranges().values()), len(T.FILES), "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "manifest"))
    ap.add_argument("--assets", default=M.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(profile.current().root, "build", "default"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            M.extract(rom, a.assets)
        elif a.command == "build":
            M.extract(rom, a.assets, only_missing=True)
            out = os.path.join(a.build_dir, "assets", "menu")
            os.makedirs(out, exist_ok=True)
            for name, data in M.build(a.assets).items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "verify":
            return verify(rom, a.build_dir)
        else:
            with open(os.path.join(profile.current().root, "db", "assets", "menu.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(HEAD + "".join("%02X:%04X  +$%X  {build}/assets/menu/%s.bin  label=%s\n" % (r[0] >> 16, r[0] & 0xFFFF, r[1], n, r[2])
                                       for n, r in sorted(T.ranges().items(), key=lambda r: r[1][0])))
    except T.MenuError as e:
        print("menu: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
