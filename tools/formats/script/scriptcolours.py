"""The scripts that name colours in the ROM (docs/script.md, "Colours").

Such a script holds addresses, so its block is written as source (`image=` in db/modules.txt, one image for each script), where they are labels; the
build packs what the linker made of it into the block. A changed game may have another script in its files: its addresses are those of the original
ROM, and each becomes the address that the linker gave to the same place. Where that is, the pointers of the linked images say: those of all these
scripts and of the directory of the maps, which knows most colours of the maps.
"""
import bisect
import functools
import os
import sys

import map_directory
import packing
import scriptfiles as F
import scriptlang as S
import scriptrom as R
from snesdis import profile
from snesdis.c816 import fa, to_off

FIRST_BANK = 0x61               # the images are linked at 61:0000, 62:0000 ...: nothing on the cartridge has these addresses
FIELDS = os.path.join(profile.current().root, "db", "script_colours", "data.txt")
TRACE = os.path.join(profile.current().root, "db", "modules", "script", "trace.txt")
MODULES = os.path.join(profile.current().root, "db", "modules.txt")


def places(events, texts):
    """[(place in the block, address of the ROM there)]"""
    out = []
    S.decode(events, texts, out)
    return out


@functools.lru_cache(1)
def scripts():
    """{script: (address where its image is linked, address of its block)} of the scripts that name colours in the original"""
    rom = profile.current().read_rom()
    with_colours = [i for i, pair in enumerate(R.unpacked(rom)) if places(*pair)]
    return {n: ((FIRST_BANK + i) << 16, R.blocks(rom)[n][1]) for i, n in enumerate(with_colours)}


def blocks():
    """The numbers of their blocks"""
    numbers = R.blocks(profile.current().read_rom())
    return {numbers[n][0] for n in scripts()}


def image(script):
    return "script%02d" % script


def lines():
    """-> (db/script_colours/data.txt, the lines for trace.txt of the module, the lines for db/modules.txt)"""
    data = ["# Where the scripts hold addresses of colours. Written by `python tools/formats/script/cli.py fields`."]
    trace, modules = [], []
    pairs = R.unpacked(profile.current().read_rom())
    for n, (at, block) in scripts().items():
        data += ["%s-%s ptr24" % (fa(at + p), fa(at + p + 3)) for p, _a in places(*pairs[n])]
        trace.append("overlay %s %s %s" % (fa(at), image(n), fa(block)))
        modules.append("%s-%s  script  script/colours_%02d.s  image=%s" % (fa(at), fa(at + len(pairs[n][0])), n, image(n)))
    return "\n".join(data) + "\n", trace, modules + ["extra script script_colours/data.txt"]


def check():
    """What is missing in db/, as text"""
    data, trace, modules = lines()
    out = []
    for path, wanted in ((FIELDS, data.splitlines()), (TRACE, trace), (MODULES, modules)):
        with open(path, encoding="utf-8") as f:
            have = f.read().splitlines()
        out += ["%s lacks %s" % (os.path.basename(path), line) for line in wanted if line not in have]
    return out


# ---------------------------------------------------------------------------------------------- the block out of the linked image

def _option(name):
    for i, arg in enumerate(sys.argv):
        if arg == name or arg.startswith(name + "="):
            return arg.partition("=")[2] or "".join(sys.argv[i + 1:i + 2])
    return None


def _linked_places(folder):
    """{address in the original: address in the link of that build directory}"""
    out, rom = {}, profile.current().read_rom()

    def add(name, pointers):
        path = os.path.join(folder, name + ".bin")
        if os.path.exists(path):
            with open(path, "rb") as f:
                linked = f.read()
            out.update({target: int.from_bytes(linked[at:at + 3], "little") for at, target in pointers})
    add("mapdirectory", [(at, target) for at, _kind, target in map_directory.load(rom).pointers()])
    for n in scripts():
        add(image(n), places(*R.unpacked(rom)[n]))
    return out


def moved(address, known):
    """The address of this link of a place in the original ROM. One that no pointer names lies between two that do: both must have moved as far."""
    if address in known:
        return known[address]
    order = sorted(k for k in known if k >> 16 == address >> 16)
    i = bisect.bisect(order, address)
    near = {known[k] - k for k in order[max(i - 1, 0):i + 1]}
    return address + near.pop() if len(near) == 1 else None


def edited(script, tree, folder):
    """The block of the script as the files of the tree have it, with the addresses of the link in the build directory `folder`; None: not edited"""
    path = os.path.join(tree, F.file_name(script))
    events, texts = F.build(tree)[script][:2]
    if events == R.unpacked(profile.current().read_rom())[script][0]:
        return None
    known, out = _linked_places(folder), bytearray(events)
    for at, address in places(events, texts):
        new = moved(address, known)
        if new is None:
            raise SystemExit("error: %s: colours at $%06X: this build moves what is there, and no script and no map of the original names a "
                             "place near it" % (path, address))
        out[at:at + 3] = new.to_bytes(3, "little")
    return bytes(out)


class Block:
    fill = 0xFF
    unpack = staticmethod(packing.unpack)

    def __init__(self, script):
        self.script = script

    def contents(self, linked):
        """What is packed: the script of the asset tree with the addresses of this link, or the linked one if the tree did not change it."""
        if "--mod" not in sys.argv:
            return linked
        tree = os.path.join(_option("--assets") or os.path.dirname(F.assets_dir()), "script")
        return edited(self.script, tree, _option("--build-dir") or os.path.join(profile.current().root, "build", "default")) or linked

    def pack(self, linked):
        """As the original's packer does it; other addresses pack to another length, and what is then too long for the place is packed as short as
        possible."""
        data = self.contents(linked)
        out, rom = packing.pack(data), profile.current().read_rom()
        return out if len(out) <= packing.unpack(rom, to_off(R.blocks(rom)[self.script][1]))[1] else min(out, packing.pack_tight(data), key=len)


def packings():
    return {image(n): Block(n) for n in range(R.COUNT)}
