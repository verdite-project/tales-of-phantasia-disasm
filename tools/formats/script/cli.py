"""The event scripts as files (docs/script.md).

    python tools/formats/script/cli.py extract  [--assets assets/script]
    python tools/formats/script/cli.py build    [--assets assets/script] [--build-dir build/default]    reads all files; the codec `packed` packs them
    python tools/formats/script/cli.py verify   [--build-dir build/script]  both, in a fresh directory, and the comparison with the ROM
    python tools/formats/script/cli.py stats                                counts the scripts, commands and texts
    python tools/formats/script/cli.py room                                 the free bytes for longer scripts, in the banks and in RAM
    python tools/formats/script/cli.py flags    [NUMBER ...]                which script sets, clears and tests which flag
    python tools/formats/script/cli.py uses     [COMMAND ...]               how often each command stands in the scripts, and in which
    python tools/formats/script/cli.py handlers                             compares commands.txt with the code of the commands
    python tools/formats/script/cli.py docs     [--check]                   writes docs/formats/script-commands.md
    python tools/formats/script/cli.py fields   [--check]                   writes db/script_colours/data.txt, prints the other lines of db/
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

import scriptfiles as F         # noqa: E402
import scriptrom as R           # noqa: E402
from snesdis import profile     # noqa: E402


def verify(rom, build_dir):
    top = os.path.join(build_dir, "verify", "script")
    shutil.rmtree(top, ignore_errors=True)
    F.extract(rom, top)
    bad = [i for i, (built, original) in enumerate(zip(F.build(top), R.unpacked(rom), strict=True)) if built[:2] != original]
    size = sum(len(e) + len(t) for e, t in R.unpacked(rom))
    print("script: %d scripts, %d bytes unpacked: %s" % (R.COUNT, size, "DIFFERENT: %s" % bad if bad else "all as in the ROM"))
    return int(bool(bad))


def fields(check):
    import scriptcolours as C
    if not check:
        data, trace, modules = C.lines()
        os.makedirs(os.path.dirname(C.FIELDS), exist_ok=True)
        with open(C.FIELDS, "w", encoding="utf-8", newline="\n") as f:
            f.write(data)
        print("\n".join(["db/modules/script/trace.txt:"] + trace + ["", "db/modules.txt:"] + modules))
        return 0
    missing = C.check()
    print("\n".join(missing + ["script fields: %d scripts hold addresses of colours, %d lines missing in db/" % (len(C.scripts()), len(missing))]))
    return int(bool(missing))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "stats", "room", "flags", "uses", "handlers", "docs", "fields"))
    ap.add_argument("what", nargs="*")
    ap.add_argument("--assets", default=F.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(profile.current().root, "build", "script"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            F.extract(rom, a.assets)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                F.extract(rom, a.assets)
            F.build(a.assets)
        elif a.command == "verify":
            return verify(rom, a.build_dir)
        elif a.command == "fields":
            return fields(a.check)
        else:
            import scriptdocs
            return getattr(scriptdocs, a.command)(rom, a.what, a.check)
    except F.FileError as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
