"""How the directory of the maps is packed (toolkit/snesdis/build/overlays.py). It is written as source, so its pointers move, and the build
packs what the linker made of it into its block.

A changed game (`build.py --mod`) may have another directory in its assets. Its pointers are addresses of the original ROM. Each becomes the
address the linker gave to the same place, which the linked directory tells: it has a pointer to every block and all colours of the maps."""
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import map_directory            # noqa: E402
import packing                  # noqa: E402
import plugin                   # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import to_off     # noqa: E402


def _option(name):
    """The value of an option of the build that runs, or None."""
    for i, arg in enumerate(sys.argv):
        if arg == name or arg.startswith(name + "="):
            return arg.partition("=")[2] or "".join(sys.argv[i + 1:i + 2])
    return None


def edited(linked):
    """The directory of the asset tree with the addresses of this link, or the linked one if the tree did not change it."""
    if "--mod" not in sys.argv:
        return linked
    path = os.path.join(_option("--build-dir") or os.path.join(profile.current().root, "build", "default"), "assets", "packed", "directory.bin")
    original = map_directory.load(profile.current().read_rom())
    with open(path, "rb") as f:
        wanted = f.read()
    if wanted == original.data:
        return linked
    places = {target: linked[at:at + 3] for at, _kind, target in original.pointers()}
    out = bytearray(wanted)
    for at, kind, target in map_directory.Directory(wanted).pointers():
        if target not in places:
            raise SystemExit("error: %s: the pointer at $%X (%s) is $%06X, which no record of the original directory names" % (path, at, kind, target))
        out[at:at + 3] = places[target]
    return bytes(out)


class Block:
    fill = 0xFF
    unpack = staticmethod(packing.unpack)

    @staticmethod
    def pack(linked):
        """As the original's packer does it; other addresses pack to another length, and what then is too long for the place is packed
        as short as possible."""
        data = edited(linked)
        out = packing.pack(data)
        rom = profile.current().read_rom()
        return out if len(out) <= packing.unpack(rom, to_off(map_directory.ADDRESS))[1] else min(out, packing.pack_tight(data), key=len)


PACKINGS = {"block": Block}
for _codec in plugin.CODEC_NAMES:           # blocks of other codecs that hold addresses
    PACKINGS.update(plugin.hook(_codec, "packings", dict)())
