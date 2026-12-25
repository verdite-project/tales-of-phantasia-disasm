"""The pictures that are not of the maps as PNG files, and tile maps as text (docs/formats/gfx.md).

    python tools/formats/gfx/cli.py extract  [--assets assets/gfx]
    python tools/formats/gfx/cli.py build    [--assets assets/gfx] [--build-dir build/gfx]
    python tools/formats/gfx/cli.py verify   [--build-dir build/gfx]       both, in a fresh directory, and the comparison with the ROM; and edits that must be refused
    python tools/formats/gfx/cli.py list                                   what there is, and which packed blocks no codec has as files of their own
    python tools/formats/gfx/cli.py manifest                               write db/assets/gfx.txt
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

import gfxsheets as G           # noqa: E402
import packed_list              # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import to_off     # noqa: E402
from snesdis.codec import png   # noqa: E402

ROOT = profile.current().root


def verify(build_dir, rom):
    top = os.path.join(build_dir, "verify-gfx")
    shutil.rmtree(top, ignore_errors=True)
    G.write(top, rom)
    want, got = G.from_rom(rom), {**G.read(top, rom, True), **G.read(top, rom, False)}
    bad = [n for n in want if got.get(n) != want[n]]
    lst = G.sheets()
    print("gfx: %d files; %d packed blocks, %d bytes unpacked; %d pieces of plain tiles, %d bytes: %s" % (
        len(lst), sum(s.block is not None for s in lst), sum(len(want[s.name]) for s in lst if s.block is not None),
        sum(s.block is None for s in lst), sum(s.length or 0 for s in lst), "all as in the ROM" if not bad else "DIFFERENT: " + ", ".join(bad)))
    return int(bool(bad)) or errors(top, rom)


def errors(top, rom):
    """Edits that must be refused, and one that must arrive."""
    bad, count, lst = [], 0, {s.name: s for s in G.sheets()}
    length = {n: len(d) for n, d in G.from_rom(rom).items()}

    def check(name, change, want):
        nonlocal count
        count += 1
        s = lst[name]
        path = os.path.join(top, *s.file.split("/"))
        with open(path, "rb") as f:
            before = f.read()
        if s.form == "map":
            with open(path, "wb") as f:
                f.write(change(before))
        else:
            w, h, pixels, colours, _ = png.read(path)
            w, h, pixels = change(w, h, bytearray(pixels))
            png.write(path, w, h, bytes(pixels), colours)
        try:
            G.read_one(s, top, length[name])
            if want:
                bad.append("%s: not refused (%s)" % (name, want))
        except G.GfxError as e:
            if not want or want not in str(e):
                bad.append("%s: %s" % (name, e))
        with open(path, "wb") as f:
            f.write(before)

    def put(at, value):
        def change(w, h, p):
            p[at] = value
            return w, h, p
        return change
    check("common/signs", put(0, 16), "has colour 16")
    check("common/signs", put(0, 3), None)
    check("effects/0301", put(-1, 0), "behind the last of the")
    check("fights/far_0021", lambda w, h, p: (w, h - 8, p[:w * (h - 8)]), "the picture is")
    check("maps/menu_0367", lambda b: b.replace(b"/1", b"/8", 1), "is no tile")
    check("maps/menu_0367", lambda b: b + b"1/1\n", "tiles, not")
    check("maps/menu_0367", lambda b: b"\xef\xbb\xbf" + b.replace(b"\n", b"\r\n"), None)
    check("maps/menu_0367", lambda b: b"\xff\xfe" + b, "no UTF-8 text")
    count, stray = count + 1, os.path.join(top, "fights", "far_21.png")
    with open(stray, "wb"):
        pass
    try:
        G.read(top, rom, True)
        bad.append("fights/far_21.png: not refused")
    except G.GfxError as e:
        if "no picture of this name" not in str(e):
            bad.append("fights/far_21.png: %s" % e)
    os.remove(stray)
    print("\n".join(bad))
    print("gfx: %d edits, %d not as expected" % (count, len(bad)))
    return int(bool(bad))


def show(rom):
    for s in G.sheets():
        print("%-24s %-14s %-3s %3d wide  %s" % (s.name, "block %04d" % s.block if s.block is not None else "%02X:%04X+%X" % (s.address >> 16, s.address & 0xFFFF, s.length), s.form, s.width,
                                                "grey" if s.palette is None else "colours %02X:%04X" % (s.palette[1] >> 16, s.palette[1] & 0xFFFF)))
    import plugin
    top = os.path.join(ROOT, "none", "none")
    taken = {n for codec in plugin.CODEC_NAMES if plugin.hook(codec, "packed_blocks") for n in plugin.hook(codec, "packed_blocks")(top)}
    rest = [b for b in packed_list.blocks(rom) if b.number not in taken]
    print("packed blocks without files of their own: %d: %s" % (len(rest), " ".join("%04d" % b.number for b in rest)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "list", "manifest"))
    ap.add_argument("--assets", default=G.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "gfx"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            G.write(a.assets, rom)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                G.write(a.assets, rom)
            folder = os.path.join(a.build_dir, "assets", "gfx")
            os.makedirs(folder, exist_ok=True)
            for name, data in G.read(a.assets, rom, False).items():
                with open(os.path.join(folder, name.replace("/", "_") + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "verify":
            return verify(a.build_dir, rom)
        elif a.command == "list":
            show(rom)
        else:
            parts = sorted((s for s in G.sheets() if s.block is None), key=lambda s: to_off(s.address))
            with open(os.path.join(ROOT, "db", "assets", "gfx.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("# db/assets/gfx.txt -- tiles that lie in the ROM as they are, rebuilt by tools/formats/gfx/cli.py from assets/gfx/ (docs/formats/gfx.md).\n"
                        "# Written by `python tools/formats/gfx/cli.py manifest` from tools/formats/gfx/sheets.txt. The packed pictures go through the hook packed_blocks.\n"
                        "!build {python} tools/formats/gfx/cli.py build --build-dir {build}\n\n"
                        + "".join("%02X:%04X  +$%X  {build}/assets/gfx/%s.bin  label=%s\n" % (s.address >> 16, s.address & 0xFFFF, s.length, s.name.replace("/", "_"), s.label) for s in parts))
    except G.GfxError as e:
        raise SystemExit("error: gfx: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
