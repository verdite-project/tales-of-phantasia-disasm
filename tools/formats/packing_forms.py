"""The four other forms of packed data in Tales of Phantasia (docs/formats/packing.md). Three of them lie inside packed blocks.

    tile words      groups of four 16-bit words, the metatiles of the maps      Packing_UnpackTileWords
    difference      a picture as its difference from another one                Packing_UnpackDifference
    layout          the layers of a map, cut into squares                       Map_LoadLayout
    rows            the rows of a world map in runs of one word                 World_UnpackRow

    python tools/formats/packing_forms.py verify        every piece of each form in the ROM: unpacked, packed again, compared
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

from packing import PackError   # noqa: E402

ROW_WORDS = 128
WORLD_ROWS = 256
SAME_ROW = 0xFFFF               # in the table of a world map: this row is that of the first one


# --- tile words --------------------------------------------------------------------------------

def unpack_tile_words(data):
    """The length of the words in bytes; two bits for each group of four words, which say how its low bytes are given (11: four
    bytes; 10: v, w for v, v+1, w, w+1; 01: v for all four; 00: v for v, v+1, v+16, v+17); the low bytes; the high bytes as pairs of
    value and number. -> (bytes of the words, bytes used)"""
    length = int.from_bytes(data[:2], "little")
    words, groups = length // 2, length // 8
    if length % 8 or not length:
        raise PackError("tile words: %d bytes are no groups of four words" % length)
    at = 2 + length // 32 + (1 if words % 16 else 0)
    low = bytearray()
    for g in range(groups):
        how = data[2 + g // 4] >> 6 - 2 * (g % 4) & 3
        n = (1, 1, 2, 4)[how]
        v = data[at:at + n]
        at += n
        low += v if how == 3 else bytes((v[0], v[0] + 1 & 255, v[1], v[1] + 1 & 255)) if how == 2 else \
            v * 4 if how == 1 else bytes(v[0] + k & 255 for k in (0, 1, 16, 17))
    high = bytearray()
    while len(high) < words:
        if not data[at + 1]:
            raise PackError("tile words: a run of no bytes")
        high += data[at:at + 1] * data[at + 1]
        at += 2
    if len(high) != words:
        raise PackError("tile words: the high bytes are %d, not %d" % (len(high), words))
    out = bytearray(length)
    out[0::2], out[1::2] = low, high
    return bytes(out), at


def pack_tile_words(words):
    if len(words) % 8 or not words:
        raise PackError("tile words: %d bytes are no groups of four words" % len(words))
    low, high = words[0::2], words[1::2]
    how, values = [], bytearray()
    for i in range(0, len(low), 4):
        a, b, c, d = low[i:i + 4]
        # the packer of the original compares bytes with a sign: $80 is not the one behind $7F, but 0 is the one behind $FF
        def after(x, y, n):
            return (y ^ 0x80) - (x ^ 0x80) == n
        if after(a, b, 1) and after(a, c, 16) and after(a, d, 17):
            how.append(0)
            values.append(a)
        elif a == b == c == d:
            how.append(1)
            values.append(a)
        elif after(a, b, 1) and after(c, d, 1):
            how.append(2)
            values += bytes((a, c))
        else:
            how.append(3)
            values += bytes((a, b, c, d))
    bits = bytearray((len(how) + 3) // 4)
    for g, k in enumerate(how):
        bits[g // 4] |= k << 6 - 2 * (g % 4)
    out = bytearray(len(words).to_bytes(2, "little")) + bits + values
    i = 0
    while i < len(high):
        n = 1
        while n < 255 and i + n < len(high) and high[i + n] == high[i]:
            n += 1
        out += bytes((high[i], n))
        i += n
    return bytes(out)


# --- the difference from another picture -------------------------------------------------------

def unpack_difference(data, base):
    """0: the end; 1-127: so many bytes follow; 128-255: the byte minus 126 bytes from the same place in `base`."""
    out, at = bytearray(), 0
    while data[at]:
        n = data[at]
        at += 1
        if n < 0x80:
            out += data[at:at + n]
            at += n
        else:
            out += base[len(out):len(out) + n - 0x7E]
    return bytes(out), at + 1


def pack_difference(picture, base):
    out, at, new = bytearray(), 0, bytearray()

    def flush():
        for i in range(0, len(new), 127):
            part = new[i:i + 127]
            out.extend(bytes([len(part)]) + part)
        new.clear()
    while at < len(picture):
        n = 0
        while n < 129 and at + n < len(picture) and picture[at + n] == base[at + n]:
            n += 1
        if n >= 2:
            flush()
            out.append(n + 0x7E)
            at += n
        else:
            new.append(picture[at])
            at += 1
    flush()
    return bytes(out) + b"\0"


# --- the layers of a map -----------------------------------------------------------------------

def read_layers(data):
    """-> (side of the squares or 0, [(width, height, metatiles row by row)], bytes used). Without squares each layer has the eight
    bytes in front that the game wants: 0, width, 0, height, 0, 0, 0, 0."""
    layers, at = [], 0
    if data[0] == 0:
        while at < len(data):
            w, h = data[at + 1], data[at + 3]
            if data[at:at + 8] != bytes((0, w, 0, h, 0, 0, 0, 0)) or not w or not h:
                break
            layers.append((w, h, bytes(data[at + 8:at + 8 + w * h])))
            at += 8 + w * h
        return 0, layers, at
    side = data[0] & 15
    while data[at] != 0xFF:
        if data[at] != side * 17:
            raise PackError("layout: two kinds of squares in one map")
        w, h = data[at + 1], data[at + 2]
        at += 3
        tiles = bytearray(w * h)
        for y in range(0, h, side):
            for x in range(0, w, side):
                for k in range(side):
                    tiles[(y + k) * w + x:(y + k) * w + x + side] = data[at:at + side]
                    at += side
        layers.append((w, h, bytes(tiles)))
    return side, layers, at + 1


def write_layers(side, layers):
    out = bytearray()
    for w, h, tiles in layers:
        if not side:
            out += bytes((0, w, 0, h, 0, 0, 0, 0)) + tiles
            continue
        if w % side or h % side:
            raise PackError("layout: %d x %d metatiles are no squares of %d" % (w, h, side))
        out += bytes((side * 17, w, h))
        for y in range(0, h, side):
            for x in range(0, w, side):
                for k in range(side):
                    out += tiles[(y + k) * w + x:(y + k) * w + x + side]
    return bytes(out) + (b"\xff" if side else b"")


# --- the rows of a world map -------------------------------------------------------------------

def unpack_row(data, at):
    """Bit 7 clear: the word behind it n + 1 times; set: n + 1 words follow. -> ([128 words], place behind the row)"""
    out = []
    while len(out) < ROW_WORDS:
        n = (data[at] & 0x7F) + 1
        if data[at] & 0x80:
            out += [int.from_bytes(data[at + 1 + 2 * k:at + 3 + 2 * k], "little") for k in range(n)]
            at += 1 + 2 * n
        else:
            out += [int.from_bytes(data[at + 1:at + 3], "little")] * n
            at += 3
    if len(out) != ROW_WORDS:
        raise PackError("a row of a world map has %d words" % len(out))
    return out, at


def pack_row(words):
    out, i, single = bytearray(), 0, []

    def flush():
        if single:
            out.append(0x7F + len(single))
            for w in single:
                out.extend(w.to_bytes(2, "little"))
            single.clear()
    while i < len(words):
        n = 1
        while i + n < len(words) and words[i + n] == words[i]:
            n += 1
        if n >= 2:
            flush()
            out += bytes([n - 1]) + words[i].to_bytes(2, "little")
        else:
            single.append(words[i])
        i += n
    flush()
    return bytes(out)


# --- all of them -------------------------------------------------------------------------------

PICTURE, DIFFERENCE = 0xDEC23C, 0xE08062        # the second one is the difference from the first; both are packed blocks


def verify():
    import packed_list
    import packing as P
    import world_rows
    from snesdis import profile
    from snesdis.c816 import to_off
    rom, bad = profile.current().read_rom(), 0

    def say(name, good, count, what):
        nonlocal bad
        bad += count - good
        print("%-12s %4d of %4d %s give the bytes of the ROM again" % (name, good, count, what))
    blocks = {role: [P.unpack(rom, b.off)[0] for b in packed_list.blocks(rom) if role in b.roles]
              for role in ("MapMetatiles", "MapMetatilesUpper", "MapThirdMetatiles", "MapLayout")}
    lst = [d for role, part in blocks.items() if role != "MapLayout" for d in part]
    say("tile words", sum(unpack_tile_words(d)[1] == len(d) and pack_tile_words(unpack_tile_words(d)[0]) == d for d in lst), len(lst), "blocks")
    data, base = (P.unpack(rom, to_off(a))[0] for a in (DIFFERENCE, PICTURE))
    picture, used = unpack_difference(data, base)
    say("difference", int(used == len(data) and pack_difference(picture, base) == data), 1, "block")
    good, sides = 0, {}
    for d in blocks["MapLayout"]:
        side, layers, used = read_layers(d)
        sides[side] = sides.get(side, 0) + 1
        good += used == len(d) and write_layers(side, layers) == d
    say("layout", good, len(blocks["MapLayout"]), "blocks (%s)" % ", ".join("%d %s" % (n, "with squares of %d" % s if s else "row by row") for s, n in sorted(sides.items())))
    worlds = world_rows.maps(rom)
    good = [world_rows.pack(d, None if a == world_rows.FIRST else worlds[0][1]) == rom[to_off(a):to_off(a) + n] for a, d, n in worlds]
    say("rows", sum(good), len(worlds), "world maps")
    return bad


if __name__ == "__main__":
    for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.join(os.path.dirname(os.path.dirname(HERE)), "toolkit")):
        if _p not in sys.path:
            sys.path.append(_p)
    if sys.argv[1:] != ["verify"]:
        sys.exit(__doc__)
    sys.exit(int(bool(verify())))
