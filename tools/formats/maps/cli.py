"""The maps, their metatiles, tiles and colours, their changes, and the worlds as files (docs/formats/maps.md).

    python tools/formats/maps/cli.py extract  [--assets assets/maps]
    python tools/formats/maps/cli.py build    [--assets assets/maps] [--build-dir build/maps]
    python tools/formats/maps/cli.py verify   [--build-dir build/maps]      both, in a fresh directory, and the comparison with the ROM
    python tools/formats/maps/cli.py errors                                 edits that must be refused, and some that must build
    python tools/formats/maps/cli.py render   [--assets ...] [--out build/maps/pictures] [MAP ...]      a picture of each map, to look at
    python tools/formats/maps/cli.py sheets   [--assets ...]                the pictures for Tiled in look/ anew, after a change of tiles, metatiles or colours
    python tools/formats/maps/cli.py stats                                  counts
    python tools/formats/maps/cli.py manifest                               write db/assets/maps.txt
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (_ROOT, os.path.join(_ROOT, "toolkit"), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import mapbase as B             # noqa: E402
import maptree as T             # noqa: E402
import mapworld                 # noqa: E402
from snesdis import profile     # noqa: E402

ROOT = profile.current().root


def verify(build_dir, rom):
    top = os.path.join(build_dir, "verify-maps")
    shutil.rmtree(top, ignore_errors=True)
    T.write(T.from_rom(rom), top, look=False)
    t = T.read(top, rom)
    blocks, want, files = T.blocks(t, rom), T.rom_blocks(rom), T.built(t)
    bad = ["block %04d" % i for i in sorted(set(want) | set(blocks)) if blocks.get(i) != want.get(i)]
    bad += [name for _a, name, data, _label in T.ranges(rom) if files[name] != data]
    bad += ["world %06X" % a for a, d in mapworld.rows(mapworld.from_rom(rom), rom).items() if mapworld.rows(t.world, rom)[a] != d]
    print("maps: %d packed blocks, %d bytes unpacked; %d other parts, %d bytes; 4 worlds: %s"
          % (len(want), sum(map(len, want.values())), len(files), sum(map(len, files.values())), "all as in the ROM" if not bad else "DIFFERENT: " + ", ".join(bad)))
    return int(bool(bad))


def load(a, rom):
    if not os.path.isdir(a.assets) or not os.listdir(a.assets):
        T.write(T.from_rom(rom), a.assets)
    return T.read(a.assets, rom)


def _render(job):
    import maprender
    assets, out, numbers = job
    t = T.read(assets, profile.current().read_rom())
    for m in numbers:
        maprender.write_rgb(os.path.join(out, "%03d.png" % m), *maprender.picture(t, m))
    return len(numbers)


def render(a):
    from concurrent.futures import ProcessPoolExecutor
    numbers = [B.number(m.lstrip("0") or "0", B.MAPS - 1, "map") for m in a.maps] or list(range(B.MAPS))
    jobs = min(4, len(numbers))
    with ProcessPoolExecutor(jobs) as pool:
        n = sum(pool.map(_render, [(a.assets, a.out, numbers[i::jobs]) for i in range(jobs)]))
    print("%d pictures in %s" % (n, a.out))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors", "render", "sheets", "stats", "manifest"))
    ap.add_argument("maps", nargs="*")
    ap.add_argument("--assets", default=T.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "maps"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "maps", "pictures"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            T.write(T.from_rom(rom), a.assets)
        elif a.command == "build":
            folder = os.path.join(a.build_dir, "assets", "maps")
            os.makedirs(folder, exist_ok=True)
            for name, data in T.built(load(a, rom)).items():
                with open(os.path.join(folder, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "verify":
            return verify(a.build_dir, rom)
        elif a.command == "errors":
            import mapstest
            return mapstest.errors(rom)
        elif a.command == "render":
            load(a, rom)
            render(a)
        elif a.command == "sheets":
            import maprender
            t = load(a, rom)
            maprender.sheets(t, os.path.join(a.assets, "look"))
            T.pictures(t, os.path.join(a.assets, "look"))
        elif a.command == "stats":
            import mapstest
            mapstest.stats(T.from_rom(rom))
        else:
            with open(os.path.join(ROOT, "db", "assets", "maps.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("# db/assets/maps.txt -- colours of the maps, their changes, and the metatiles and battles of the worlds, rebuilt by tools/formats/maps/cli.py from assets/maps/\n"
                        "# (docs/formats/maps.md). Written by `python tools/formats/maps/cli.py manifest`. The packed blocks of the maps go through the hook packed_blocks.\n"
                        "!build {python} tools/formats/maps/cli.py build --build-dir {build}\n\n"
                        + "".join("%02X:%04X  +$%X  {build}/assets/maps/%s.bin  label=%s\n" % (at >> 16, at & 0xFFFF, len(data), name, label) for at, name, data, label in T.ranges(rom)))
    except B.MapError as e:
        raise SystemExit("error: maps: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
