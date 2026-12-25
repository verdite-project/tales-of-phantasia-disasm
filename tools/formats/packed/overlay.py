"""How the blocks that are written as source are packed (toolkit/snesdis/build/overlays.py): the directory of the maps and the groups of enemies hold
addresses, so the linker fills them in, and the build packs what it made into their blocks.

A changed game (`build.py --mod`) may have another such block in its assets. Its pointers are addresses of the original ROM. Each becomes the
address the linker gave to the same place, which the linked block tells: the directory has a pointer to every block and all colours of the
maps, the groups have one to every set of colours of the enemies."""
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import battle_groups            # noqa: E402
import map_directory            # noqa: E402
import packing                  # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import to_off     # noqa: E402


def _option(name):
    """The value of an option of the build that runs, or None."""
    for i, arg in enumerate(sys.argv):
        if arg == name or arg.startswith(name + "="):
            return arg.partition("=")[2] or "".join(sys.argv[i + 1:i + 2])
    return None


class Source:
    fill = 0xFF
    unpack = staticmethod(packing.unpack)

    def __init__(self, module, parts, name, width):
        self.module, self.parts = module, parts     # parts: the class that reads the block
        self.name, self.width = name, width         # the file with the block of the asset tree, bytes of a pointer

    def edited(self, linked):
        """The block of the asset tree with the addresses of this link, or the linked one if the tree did not change it."""
        if "--mod" not in sys.argv:
            return linked
        path = os.path.join(_option("--build-dir") or os.path.join(profile.current().root, "build", "default"), "assets", "packed", self.name + ".bin")
        original = self.module.load(profile.current().read_rom())
        with open(path, "rb") as f:
            wanted = f.read()
        if wanted == original.data:
            return linked
        places = {target: linked[at:at + self.width] for at, _kind, target in original.pointers()}
        out = bytearray(wanted)
        for at, kind, target in self.parts(wanted).pointers():
            if target not in places:
                raise SystemExit("error: %s: the pointer at $%X (%s) is $%06X, which no record of the original names" % (path, at, kind, target))
            out[at:at + self.width] = places[target]
        return bytes(out)

    def pack(self, linked):
        """As the original's packer does it; other addresses pack to another length, and what then is too long for the place is packed
        shorter: in the kind of the original if that is enough, for the time the game takes to unpack it, and else as short as possible."""
        data = self.edited(linked)
        rom, start = profile.current().read_rom(), to_off(self.module.ADDRESS)
        return packing.pack_kind(data, rom[start], packing.unpack(rom, start)[1]) or packing.pack_tight(data)


PACKINGS = {
    "block": Source(map_directory, map_directory.Directory, "directory", 3),
    "groups": Source(battle_groups, battle_groups.Groups, "groups", 2),
}
