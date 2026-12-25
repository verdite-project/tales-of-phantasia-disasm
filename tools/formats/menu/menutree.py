"""assets/menu/ as a whole: out of the ROM, and back into the ranges."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "text"), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import menutables as T                  # noqa: E402
import textsmall                        # noqa: E402
from snesdis import profile             # noqa: E402
from snesdis.c816 import to_off         # noqa: E402


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "menu")


def original(rom):
    return {name: bytes(rom[to_off(row[0]):to_off(row[0]) + row[1]]) for name, row in T.ranges().items()}


def extract(rom, top, only_missing=False):
    data = original(rom)
    os.makedirs(top, exist_ok=True)
    for name, (text, _back) in T.FILES.items():
        path = os.path.join(top, name)
        if only_missing and os.path.isfile(path):
            continue
        with open(path + ".new", "w", encoding="utf-8", newline="\n") as f:
            f.write(text(data))
        os.replace(path + ".new", path)


def check_texts(built, path, known):
    for name in T.TEXTS:
        data = built["texts_" + name]
        for row, at in enumerate(range(0, len(data) - 4, 5), 1):
            if data[at] == 0xFF:
                break
            if data[at + 1] | data[at + 2] << 8 not in known:
                raise T.MenuError("%s: [%s] row %d: assets/text/short.txt has no text %d" % (path, name, row, data[at + 1] | data[at + 2] << 8))


def build(top, files=T.FILES):
    out = {}
    for name in files:
        path = os.path.join(top, name)
        out.update(T.FILES[name][1](T.read(path), path))
        if name == "texts.toml":
            check_texts(out, path, textsmall.short_numbers(os.path.dirname(os.path.abspath(top)), profile.current().read_rom()))
    return out


def compare(rom, built):
    return sorted(n for n, data in original(rom).items() if built.get(n) != data)
