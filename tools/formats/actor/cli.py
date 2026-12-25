"""Pictures, animations, lists of sprites and numbers of the persons and things on the maps as text (docs/formats/actor.md).

    python tools/formats/actor/cli.py extract  [--assets assets/actor]
    python tools/formats/actor/cli.py build    [--assets assets/actor] [--build-dir build/default]
    python tools/formats/actor/cli.py verify   [--build-dir build/default]   both, in a fresh directory, and the comparison with the ROM
    python tools/formats/actor/cli.py manifest                               write db/assets/actor.txt

`build` extracts missing files first and never changes one that is there. The tiles are in the PNGs of the codec gfx.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import actortree as A                   # noqa: E402
from actorfile import ActorError        # noqa: E402
from snesdis import profile             # noqa: E402

HEAD = """# Pictures, animations, sprites and numbers of the persons and things, rebuilt by tools/formats/actor/cli.py from assets/actor/:
# docs/formats/actor.md. Written by `python tools/formats/actor/cli.py manifest`.
!build {python} tools/formats/actor/cli.py build --build-dir {build}

"""


def verify(rom, build_dir):
    top = os.path.join(build_dir, "verify", "actor")
    shutil.rmtree(top, ignore_errors=True)
    A.extract(rom, top)
    built = A.build(top)
    bad = A.compare(rom, built)
    shapes = A.tables(rom)
    print("actor: %d ranges, %d bytes, %d pictures with %d poses, %d animations: %s" % (
        len(A.RANGES), sum(r[1] for r in A.RANGES.values()), len(shapes), sum(len(p) for _h, p in shapes.values()), A.RANGES["animations"][1] // 2,
        "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "manifest"))
    ap.add_argument("--assets", default=A.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(profile.current().root, "build", "default"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            A.extract(rom, a.assets)
        elif a.command == "build":
            A.extract(rom, a.assets, only_missing=True)
            out = os.path.join(a.build_dir, "assets", "actor")
            os.makedirs(out, exist_ok=True)
            for name, data in A.build(a.assets).items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "verify":
            return verify(rom, a.build_dir)
        else:
            with open(os.path.join(profile.current().root, "db", "assets", "actor.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(HEAD + "".join("%02X:%04X  +$%X  {build}/assets/actor/%s.bin  label=%s\n" % (at >> 16, at & 0xFFFF, size, name, label)
                                       for name, (at, size, label) in sorted(A.RANGES.items(), key=lambda r: r[1])))
    except ActorError as e:
        print("actor: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
