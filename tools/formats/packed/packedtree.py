"""The packed blocks as files, and the blocks from the files (docs/formats/packing.md).

    assets/packed/NNNN.bin          the unpacked bytes of block NNNN (packed_list.py counts them in the order of the ROM)
    assets/packed/directory.bin     the directory of the maps, which is written as source and packed by the build itself
                                    (block 0000, the groups of enemies, is written as source too)
    assets/packed/world_XXXX.bin    a world map: 256 rows of 128 words, XXXX its place in the ROM
A block or a world that another codec has among its own files has none here (hook packed_blocks).

Blocks that another codec rebuilds itself (the songs, sounds and the program of the sound CPU) have no file here.
A block that did not change keeps the bytes it has in the ROM. A changed one is packed as the packer of the original does it. When it then is
longer than before, blocks that lie in one piece with it are packed as short as possible until the piece has its old length; so
what is behind the piece stays where it is. When that is not enough, the other blocks of the bank are packed shorter as well, for the banks
have no free space: then the linker moves what lies between them.
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import battle_groups            # noqa: E402
import map_directory            # noqa: E402
import packed_list as L         # noqa: E402
import packing as P             # noqa: E402
import textfile                 # noqa: E402
import world_rows as W          # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import canon, fa, to_off      # noqa: E402

MANIFEST = os.path.join(profile.current().root, "db", "assets", "packed.txt")
# the blocks that are written as source: address -> what reads them, where they are linked (`overlay` in db/modules/packing/trace.txt), the
# name of the file for overlay.py, the folder in db/ and the kind of their pointers, what they are
SOURCES = {
    map_directory.ADDRESS: (map_directory, 0x600000, "directory", "map_directory", "ptr24", 3, "the directory of the maps"),
    battle_groups.ADDRESS: (battle_groups, 0x740000, "groups", "battle_groups", "ptr16 bank=DA", 2, "the block with the groups of enemies"),
}
FILLER = 0xFF                   # behind the last block of a piece that became shorter; nothing reads it


class TreeError(Exception):
    pass


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "packed")


def file_name(block):
    return "directory.bin" if block.address == map_directory.ADDRESS else "%04d.bin" % block.number


def world_name(address):
    return "world_%06x.bin" % address


def own_blocks(rom):
    """[Block] without those that another codec rebuilds itself: a line of its manifest in db/assets/ names their place."""
    taken = set()
    for path in glob.glob(os.path.join(os.path.dirname(MANIFEST), "*.txt")):
        if os.path.basename(path) != os.path.basename(MANIFEST):
            with open(path, encoding="utf-8") as f:
                taken.update(int(m[1] + m[2], 16) for m in re.finditer(r"^([0-9A-F]{2}):([0-9A-F]{4})\b", f.read(), re.M))
    return [b for b in L.blocks(rom) if b.address not in taken]


def given(top):
    """{number: bytes} of the blocks that other codecs have as files of their own (hook packed_blocks); of a world map {its address: bytes}."""
    import plugin               # it loads this file while it starts
    out = {}
    for codec in plugin.CODEC_NAMES:
        blocks = plugin.hook(codec, "packed_blocks")
        if blocks:
            out.update(blocks(os.path.dirname(os.path.abspath(top))))
    return out


def _write(path, data):
    with open(path, "wb") as f:
        f.write(data)


def _read(path):
    return textfile.read_bytes(path, TreeError)


def extract(top):
    rom = profile.current().read_rom()
    os.makedirs(top, exist_ok=True)
    others = given(os.path.join(top, "none", "none"))       # only the numbers: the other codecs may be writing their files just now
    for b in own_blocks(rom):
        if b.number not in others:
            _write(os.path.join(top, file_name(b)), P.unpack(rom, b.off)[0])
    for address, data, _used in W.maps(rom):
        if address not in others:
            _write(os.path.join(top, world_name(address)), data)


def _pack_some(job):
    return [(n, P.pack_tight(d) if tight else P.pack(d)) for n, d, tight in job]


def pack_all(jobs):
    """{number: block} of [(number, bytes, as short as possible)]"""
    if len(jobs) < 4:
        return dict(_pack_some(jobs))
    return dict(P.deal(_pack_some, jobs))


def in_source():
    """The blocks that another codec has as source with addresses in it (hook `source_blocks`): the build packs them itself (overlay.py)."""
    import plugin
    return {n for c in plugin.CODEC_NAMES for n in plugin.hook(c, "source_blocks", set)()}


SPARE = 8                       # bytes that a block written as source may pack longer because its addresses are other ones


def fit(blocks, packed, contents, changed, source):
    """Make these blocks as long together as they were: the changed ones shorter, then the ones behind, then those in front.
    -> (numbers of the blocks that did not change and are packed shorter, bytes that are still too many)"""
    def length(b, data):        # the build grows the place of a block written as source, and never makes it smaller
        return max(len(data) + SPARE if b.number in changed else 0, b.size) if b.number in source else len(data)
    size = sum(length(b, packed[b.number]) - b.size for b in blocks)
    first = min((i for i, b in enumerate(blocks) if b.number in changed), default=0)
    order = [b for b in blocks if b.number in changed] + [b for b in blocks[first:] + blocks[:first][::-1] if b.number not in changed]
    order = [b for b in order if b.address not in SOURCES and (b.number not in source or b.number in changed)]
    out = []
    while order and size > 0:
        some, order = order[:4 * P.JOBS], order[4 * P.JOBS:]
        shorter = pack_all([(b.number, contents(b), True) for b in some])
        for b in some:
            gain = length(b, packed[b.number]) - length(b, shorter[b.number])
            if size > 0 and gain > 0:
                packed[b.number] = shorter[b.number]
                size -= gain
                if b.number not in changed:
                    out.append(b.number)
    return out, size


def build(top, out):
    """Write a file for each range of the manifest. -> notes"""
    rom, others = profile.current().read_rom(), given(top)
    lst = own_blocks(rom)
    textfile.only(top, [file_name(b) for b in lst] + [world_name(address) for address, _data, _used in W.maps(rom)], ".bin", TreeError, "packed block with a file")
    packed, new, notes = {}, {}, []
    for b in lst:
        path = os.path.join(top, file_name(b))
        if b.number in others:
            if os.path.exists(path) and _read(path) != P.unpack(rom, b.off)[0]:
                raise TreeError("%s: this block comes from the files of another codec; remove it" % path)
            data = others[b.number]
        else:
            data = _read(path)
            if not 1 <= len(data) <= 0xFFFF:
                raise TreeError("%s: a block has 1 to 65535 bytes, not %d" % (path, len(data)))
        packed[b.number] = rom[b.off:b.end]
        if b.address in SOURCES:
            module, _place, name, *_rest, what = SOURCES[b.address]
            if len(data) != module.SIZE:
                raise TreeError("%s: %s has %d bytes, not %d" % (path, what, module.SIZE, len(data)))
            _emit(out, name, data)                  # the build puts the packed bytes into the range of the block
        elif data != P.unpack(rom, b.off)[0]:
            new[b.number] = data
    try:
        packed.update(pack_all([(n, d, False) for n, d in new.items()]))
    except P.PackError as e:
        raise TreeError(str(e))

    def contents(b):
        return new[b.number] if b.number in new else P.unpack(rom, b.off)[0]
    changed, source = set(new), in_source()
    for piece in L.runs(lst):
        mine = [b for b in piece if b.number in changed]
        if not mine:
            continue
        shorter, more = fit(piece, packed, contents, changed, source)
        if more > 0:
            for part in L.runs([b for b in lst if b.off >> 16 == piece[0].off >> 16 and b not in piece]):
                if more > 0:
                    before = sum(len(packed[b.number]) for b in part)
                    for b in part:
                        if b.number not in changed and b.number not in source and b.address not in SOURCES:
                            tight = P.pack_tight(contents(b))
                            if len(tight) < len(packed[b.number]):
                                packed[b.number] = tight
                                shorter.append(b.number)
                    more -= before - sum(len(packed[b.number]) for b in part)
        elif more < 0:
            last = [b for b in piece if b.number not in source and b.address != map_directory.ADDRESS][-1:]
            for b in last:
                packed[b.number] += bytes([FILLER]) * -more
        notes.append("%s: %s%s%s" % (fa(piece[0].address), ", ".join("block %04d now %d bytes (%+d)" % (
            b.number, len(packed[b.number]), len(packed[b.number]) - b.size) for b in mine),
            "; packed shorter to make room: %d others" % len(shorter) if shorter else "",
            "; %d bytes more than the blocks of this bank can make up for" % more if more > 0 else ""))
    for b in lst:
        _emit(out, "%04d" % b.number, rom[b.off:b.end] if b.number in source else packed[b.number])
    first = None
    for address, data, used in W.maps(rom):
        path = os.path.join(top, world_name(address))
        if address in others and os.path.exists(path) and _read(path) != data:
            raise TreeError("%s: this world map comes from the files of another codec; remove it" % path)
        mine = others[address] if address in others else _read(path)
        try:
            _emit(out, world_name(address)[:-4], W.pack(mine, first))
        except P.PackError as e:
            raise TreeError("%s: %s" % (world_name(address), e))
        first = first or mine
    return notes


def _emit(out, name, data):
    os.makedirs(out, exist_ok=True)
    _write(os.path.join(out, name + ".bin"), data)


def ranges():
    """[(address, length, name of the built file, label)]"""
    rom = profile.current().read_rom()
    out = [(b.address, b.size, "%04d" % b.number, b.name) for b in own_blocks(rom)]
    out += [(a, used, world_name(a)[:-4], "Packed_WorldRows%d" % i) for i, (a, _d, used) in enumerate(W.maps(rom))]
    out.sort(key=lambda r: to_off(r[0]))
    return out


def manifest():
    lines = ["# db/assets/packed.txt -- the packed blocks and the rows of the world maps, rebuilt by tools/formats/packed/cli.py from assets/packed/.",
             "# Written by `python tools/formats/packed/cli.py manifest`. What the blocks are and who loads them: docs/formats/packing.md.",
             "!build {python} tools/formats/packed/cli.py build --build-dir {build}", ""]
    for address, length, name, label in ranges():
        lines.append("%s  +$%X  {build}/assets/packed/%s.bin  label=%s" % (fa(address), length, name, label))
    return "\n".join(lines) + "\n"


def fields():
    """{path: text} of db/map_directory/data.txt and db/battle_groups/data.txt: the pointers of these blocks, as rows of addresses in their source."""
    out = {}
    for module, place, _name, folder, kind, width, what in SOURCES.values():
        at = sorted({a for a, _k, _t in module.load(profile.current().read_rom()).pointers()})
        lines = ["# Where %s holds addresses. Written by `python tools/formats/packed/cli.py fields`; what the parts of a record" % what,
                 "# are: tools/formats/%s.py, docs/formats/packing.md." % module.__name__]
        i = 0
        while i < len(at):
            n = 1
            while i + n < len(at) and at[i + n] == at[i] + width * n:
                n += 1
            lines.append("%s-%s %s" % (fa(place + at[i]), fa(place + at[i] + width * n), kind))
            i += n
        out[os.path.join(profile.current().root, "db", folder, "data.txt")] = "\n".join(lines) + "\n"
    return out
