"""Which packed blocks the ROM has, and who loads each: found from the tables and the code, not from a list.

    tables      TABLES: pointers of three bytes at a fixed distance
    maps        the directory of the maps (map_directory.py), itself a packed block
    code        constants in front of a call of Packing_Unpack, Packing_LoadBlock or Packing_LoadTileWords

`python tools/formats/packing.py list` prints them, `python tools/formats/packed/cli.py manifest` writes db/assets/packed.txt.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import map_directory            # noqa: E402
import packing as P             # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import canon, fa, to_off      # noqa: E402

# address of the first pointer, distance, number, what the blocks are
TABLES = (
    (0xC02ABE, 5, 80, "Sound"),
    (0xC1EB3E, 3, 86, "Block"),
    (0xC28D57, 3, 8, "Block"),
    (0xC66BEF, 3, 12, "Block"),
    (0xCB0002, 24, 4, "WorldTiles"),
    (0xCB000E, 24, 4, "WorldBlock"),
    (0xCB0011, 24, 4, "WorldAttributes"),
    (0xE80000, 6, 50, "MapEvents"),
    (0xE80003, 6, 50, "MapText"),
)
UNREFERENCED = (0x56FEEA, 0x5BE027)     # maps of 295 and 699 bytes between the others: no table, record or constant names them
UNPACK, LOAD = 0xC7F4CF, (0xC66E32, 0xC67ADC)
CODE = ((0, 0xB0000), (0x40F000, 0x410000))
# blocks that pack() makes other than the original's packer: 5BF342 has kind $81 though $83 is shorter, the others have one copy from another place
EXCEPTIONS = (0xEC8F88, 0x56E87F, 0x5A57DE, 0x5BA8B1, 0x5BF342)


class Block:
    __slots__ = ("off", "number", "kind", "size", "length", "roles", "users")

    @property
    def address(self):
        return canon(self.off)

    @property
    def end(self):
        return self.off + self.size

    @property
    def role(self):
        return self.roles[0] if self.roles else "Unused"

    @property
    def name(self):
        return "Packed_%s%04d" % (self.role, self.number)


def _long(rom, off):
    return int.from_bytes(rom[off:off + 3], "little")


def _calls(rom, target):
    pattern = b"\x22" + target.to_bytes(3, "little")
    for a, b in CODE:
        at = rom.find(pattern, a, b)
        while at >= 0:
            yield at
            at = rom.find(pattern, at + 1, b)


def code_constants(rom):
    """[(place of the call, block)] of the calls that have the address of the block as constants in front of them."""
    out = []
    for at in _calls(rom, UNPACK):          # ldy #address : lda #bank : jsl
        if rom[at - 2] == 0xA9 and rom[at - 5] == 0xA0:
            out.append((at, rom[at - 1] << 16 | rom[at - 4] | rom[at - 3] << 8))
    for target in LOAD:                     # lda #address : sta $F1 ... lda #bank : sta $F3 ... jsl
        for at in _calls(rom, target):
            before = rom[at - 70:at]
            low = list(re.finditer(rb"[\xa9\xa0\xa2](..)[\x85\x84\x86]\xf1", before, re.S))
            bank = list(re.finditer(rb"\xa9(.)\x85\xf3", before, re.S))
            if low and bank:
                out.append((at, bank[-1][1][0] << 16 | int.from_bytes(low[-1][1], "little")))
    at = to_off(0xCA79C7)                   # the call at CA:79DB has two pairs of constants in front of it; this is the first
    return out + [(at, rom[at + 6] << 16 | rom[at + 1] | rom[at + 2] << 8)]


def references(rom):
    """{offset of a block: [(role, who)]}"""
    out = {}

    def add(address, role, who):
        out.setdefault(to_off(address), []).append((role, who))
    for start, step, count, role in TABLES:
        for i in range(count):
            address = _long(rom, to_off(start) + step * i)
            if address and address & 0xFFFF != 0xFFFF:
                add(address, role, "%s+%d*%d" % (fa(start), step, i))
    maps = map_directory.load(rom)
    for at, kind, address in maps.pointers():
        if kind not in map_directory.RAW:
            add(address, kind, "directory+$%X" % at)
    for at, address in code_constants(rom):
        add(address, "MapDirectory" if address == map_directory.ADDRESS else "Block", "code " + fa(canon(at)))
    return out


_BLOCKS = {}


def blocks(rom=None):
    """[Block] in the order of the ROM."""
    if not _BLOCKS:
        rom = rom or profile.current().read_rom()
        refs = references(rom)
        for a in UNREFERENCED:
            refs.setdefault(to_off(a), [])
        out = []
        for number, off in enumerate(sorted(refs)):
            b = Block()
            b.off, b.number = off, number
            b.kind, size, b.length = P.header(rom, off)
            if b.kind not in (P.RAW, P.COPIES, P.RUNS):
                raise P.PackError("%s is named as a packed block and is none" % fa(canon(off)))
            b.size = size + P.HEADER
            b.roles = list(dict.fromkeys(sorted((r for r, _w in refs[off]), key=lambda r: r == "Block")))
            b.users = [w for _r, w in refs[off]]
            if out and out[-1].end > off:
                raise P.PackError("the block at %s begins inside the one in front of it" % fa(canon(off)))
            out.append(b)
        _BLOCKS["rom"] = out
    return _BLOCKS["rom"]


def runs(lst=None):
    """[[Block]]: blocks that follow one another without a byte between them, in one bank."""
    out = []
    for b in lst or blocks():
        if out and out[-1][-1].end == b.off and b.off & 0xFFFF:
            out[-1].append(b)
        else:
            out.append([b])
    return out


def show():
    from collections import Counter
    lst = blocks()
    for b in lst:
        print("%s %6d -> %6d  $%02X  %-28s %s" % (fa(b.address), b.size, b.length, b.kind, b.name,
                                                  "  ".join(b.users[:3]) + ("  and %d more" % (len(b.users) - 3) if len(b.users) > 3 else "")))
    print("%d blocks, %d bytes, unpacked %d; kinds %s" % (len(lst), sum(b.size for b in lst), sum(b.length for b in lst),
                                                          ", ".join("$%02X: %d" % n for n in sorted(Counter(b.kind for b in lst).items()))))
    print("%d runs of blocks without gaps; longest %d blocks" % (len(runs(lst)), max(len(r) for r in runs(lst))))
    print("roles: " + ", ".join("%s %d" % n for n in Counter(b.role for b in lst).most_common()))


# Pieces of older versions of blocks, which nothing names: (start, end, where the longest piece stands again)
LEFTOVERS = ((0x4BC000, 0x4C0000, 0x4C4000), (0x56F676, 0x56FEEA, 0x598125), (0x5ED5C0, 0x5F0000, 0x5FEFF7))


def banks():
    """What the packed blocks and the rows of the world maps leave of each bank."""
    import world_rows
    rom, lst = profile.current().read_rom(), blocks()
    taken = sorted([(b.off, b.end, b.role) for b in lst] + [(to_off(a), to_off(a) + n, "WorldRows") for a, _d, n in world_rows.maps(rom)])
    for start in range(0, len(rom), 0x10000):
        mine = [t for t in taken if t[0] >> 16 == start >> 16]
        roles, rest, at = {}, [], start
        for a, b, role in mine + [(start + 0x10000, 0, "")]:
            if a > at:
                rest.append("%s-%s" % (fa(canon(at))[3:], fa(canon(a - 1))[3:]) if a - at > 1 else fa(canon(at))[3:])
            at = b
            if role:
                roles[role] = roles.get(role, 0) + 1
        print("%s  %5d packed: %-60s other: %s" % (fa(canon(start))[:2], sum(b - a for a, b, _r in mine),
                                                 ", ".join("%s %d" % r for r in roles.items()) or "-", " ".join(rest) or "-"))


def search():
    """Every place of the ROM whose bytes could be a block: a kind, two lengths, and pairs that end where the lengths say. Then the leftovers."""
    import packing
    rom, lst = profile.current().read_rom(), blocks()
    inside = bytearray(len(rom))
    for b in lst:
        inside[b.off:b.end] = bytes([1]) * b.size
    found, stored = [], []
    for o in range(len(rom) - 9):
        if inside[o] or rom[o] not in (0x80, 0x81, 0x83) or rom[o + 3] or rom[o + 4] or rom[o + 7] or rom[o + 8]:
            continue
        size, length = (int.from_bytes(rom[o + k:o + k + 2], "little") for k in (1, 5))
        if rom[o] == 0x80:
            if size == length and length >= 8:
                stored.append(o)
            continue
        try:
            if size > 3 and len(packing.unpack(rom, o)[0]) == length:
                found.append(o)
        except packing.PackError:
            pass
    print("%d blocks of kind $81 or $83 outside the list%s" % (len(found), "".join(" " + fa(canon(o)) for o in found)))
    print("%d places with $80 and two equal lengths: %s" % (len(stored), " ".join(fa(canon(o)) for o in stored)))
    for a, b, other in LEFTOVERS:
        a, b, other = to_off(a), to_off(b - 1) + 1, to_off(other)
        at = rom.find(rom[other:other + 200], a, b)
        n = 0
        while at >= 0 and at + n < b and rom[at + n] == rom[other + n]:
            n += 1
        print("leftover %s-%s: %d bytes from %s on are those at %s" % (fa(canon(a)), fa(canon(b - 1)), n, fa(canon(at)), fa(canon(other))))


if __name__ == "__main__":
    {"banks": banks, "search": search}.get(sys.argv[1] if len(sys.argv) > 1 else "", show)()
