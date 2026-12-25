"""The packed blocks of Tales of Phantasia: unpack, pack, compare (docs/formats/packing.md).

A block has a header of nine bytes: its kind, the length of the packed bytes behind the header and the length of the
unpacked bytes, both in four bytes, the low one first. The kinds are

    $83     flag bytes, single bytes, copies from the last 4,095 bytes, runs of one byte
    $81     the same without runs
    $80     the bytes as they are

    unpack(data, offset)    -> (unpacked bytes, length of the block with its header)
    pack(data)              -> the block as the packer of the original makes it
    pack_tight(data)        -> the block as short as this format can be

    python tools/formats/packing.py verify              every block of the ROM: unpacked, packed again, compared
    python tools/formats/packing.py list                every block: address, sizes, kind, and who loads it
    python tools/formats/packing.py unpack ADDRESS FILE
    python tools/formats/packing.py tight               the bytes each bank gains when all blocks are packed as short as possible
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for _p in (ROOT, os.path.join(ROOT, "tools"), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

RAW, COPIES, RUNS = 0x80, 0x81, 0x83
HEADER = 9
WINDOW = 4096                   # a copy starts at most 4,095 bytes back
SHORTEST = 3                    # bytes of the shortest copy
LONGEST = {COPIES: 18, RUNS: 17}
SHORT_RUN = (4, 18)             # two bytes: the value, $F0 + length - 3
LONG_RUN = (19, 274)            # three bytes: length - 19, $F0, the value
LARGEST = 0xFFFF
JOBS = min(6, os.cpu_count() or 1)


class PackError(Exception):
    pass


# --- unpacking ---------------------------------------------------------------------------------

def header(data, off):
    """(kind, length of the packed bytes, length of the unpacked bytes)"""
    return data[off], int.from_bytes(data[off + 1:off + 5], "little"), int.from_bytes(data[off + 5:off + 9], "little")


def tokens(data, off):
    """The parts of a packed block in their order: ("byte", 1, value), ("copy", length, distance), ("run", length, value)."""
    kind, size, _length = header(data, off)
    at = off + HEADER
    end = at + size
    out = []
    while at < end:
        flags = data[at]
        at += 1
        for bit in range(8):
            if at >= end:
                break
            if flags >> bit & 1:
                out.append(("byte", 1, data[at]))
                at += 1
                continue
            low, high = data[at], data[at + 1]
            at += 2
            if kind == RUNS and high >= 0xF0:
                if high & 15:
                    out.append(("run", (high & 15) + 3, low))
                else:
                    out.append(("run", low + LONG_RUN[0], data[at]))
                    at += 1
            else:
                out.append(("copy", (high >> 4) + SHORTEST, low | (high & 15) << 8))
    if at != end:
        raise PackError("the last part of the block at offset $%X goes over its end" % off)
    return out


def unpack(data, off=0):
    """-> (unpacked bytes, length of the block). The game writes what the packed bytes give, which is one byte ($FF) more than the
    header says in some blocks (pack() says why); that byte is not part of the contents."""
    kind, size, length = header(data, off)
    if kind not in (RAW, COPIES, RUNS):
        raise PackError("no packed block at offset $%X: kind $%02X" % (off, kind))
    if off + HEADER + size > len(data):
        raise PackError("the block at offset $%X goes over the end" % off)
    if kind == RAW:
        if size != length:
            raise PackError("the block at offset $%X is not packed, and its two lengths differ" % off)
        return bytes(data[off + HEADER:off + HEADER + size]), HEADER + size
    out = bytearray()
    for part, n, value in tokens(data, off):
        if part == "byte":
            out.append(value)
        elif part == "run":
            out += bytes([value]) * n
        else:
            if not 0 < value <= len(out):
                raise PackError("a copy in the block at offset $%X starts in front of the first byte" % off)
            for _ in range(n):
                out.append(out[-value])
    if len(out) - length not in (0, 1):
        raise PackError("the block at offset $%X gives %d bytes, its header says %d" % (off, len(out), length))
    return bytes(out[:length]), HEADER + size


# --- packing -----------------------------------------------------------------------------------

def encode(parts, kind, length):
    """The block with these parts."""
    out = bytearray()
    for i in range(0, len(parts), 8):
        group = parts[i:i + 8]
        out.append(sum(1 << b for b, p in enumerate(group) if p[0] == "byte"))
        for part, n, value in group:
            if part == "byte":
                out.append(value)
            elif part == "copy":
                out += bytes((value & 0xFF, n - SHORTEST << 4 | value >> 8))
            elif n <= SHORT_RUN[1]:
                out += bytes((value, 0xF0 | n - 3))
            else:
                out += bytes((n - LONG_RUN[0], 0xF0, value))
    return bytes([kind]) + len(out).to_bytes(4, "little") + length.to_bytes(4, "little") + bytes(out)


class Tree:
    """The strings of the last bytes as the packer keeps them: a binary tree for each first byte, without balance. A search
    takes the longest match it meets on its way down, the first of equal ones."""

    def __init__(self, text, longest):
        self.text, self.longest = text, longest
        self.root, self.less, self.more, self.up = {}, {}, {}, {}

    def insert(self, at):
        """Put the string at `at` into its tree. -> (length, place) of the best match."""
        text, longest, less, more, up = self.text, self.longest, self.less, self.more, self.up
        key = text[at:at + longest]
        less[at] = more[at] = None
        node = self.root.get(key[0])
        if node is None:
            self.root[key[0]] = at
            up[at] = None
            return 0, 0
        best = place = 0
        while True:
            other = text[node:node + longest]
            if other == key:                    # a string that is there already gives its place to the new one
                self._replace(node, at)
                return longest, node
            n = 1
            while key[n] == other[n]:
                n += 1
            if n > best:
                best, place = n, node
            side = more if key > other else less
            if side[node] is None:
                side[node] = at
                up[at] = node
                return best, place
            node = side[node]

    def _replace(self, old, new):
        less, more, up = self.less, self.more, self.up
        less[new], more[new] = less[old], more[old]
        for child in (less[new], more[new]):
            if child is not None:
                up[child] = new
        self._hang(old, new)
        del up[old]

    def _hang(self, old, new):
        """What was above `old` gets `new` in its place."""
        above = self.up[old]
        if new is not None:
            self.up[new] = above
        if above is None:
            first = self.text[old]
            if new is None:
                del self.root[first]
            else:
                self.root[first] = new
        elif self.more[above] == old:
            self.more[above] = new
        else:
            self.less[above] = new

    def delete(self, at):
        less, more, up = self.less, self.more, self.up
        if at not in up:
            return
        if more[at] is None:
            new = less[at]
        elif less[at] is None:
            new = more[at]
        else:
            new = less[at]
            if more[new] is not None:
                while more[new] is not None:
                    new = more[new]
                more[up[new]] = less[new]
                if less[new] is not None:
                    up[less[new]] = up[new]
                less[new] = less[at]
                up[less[at]] = new
            more[new] = more[at]
            up[more[at]] = new
        self._hang(at, new)
        del up[at]


def original_parts(data, kind):
    """The parts the packer of the original makes of `data`.

    It is Haruhiko Okumura's LZSS.C of 1989 with runs added, and has a fault: it takes the end-of-file value ($FF) for one more byte.
    That byte is in the text the matches are looked for in, so a match can include it, and the block then gives one byte too
    many; alone it is not written. What the packer sees behind it is what its ring buffer held before: the text of
    4,096 bytes ago, or $FF."""
    longest, total = LONGEST[kind], len(data)
    text = data + b"\xff"
    end = len(text)
    text += bytes(text[end + i - WINDOW] if end + i >= WINDOW else 0xFF for i in range(longest))
    tree = Tree(text, longest)
    reach = WINDOW - longest
    out = []
    best, place = tree.insert(0)
    at = 0
    while at < total:
        left = end - at
        n, run = min(best, left), 0
        if kind == RUNS and at and left >= longest:
            limit = min(max(longest, total - longest - at), LONG_RUN[1], total - at)
            run = 1
            while run < limit and data[at + run] == data[at]:
                run += 1
        if run >= SHORT_RUN[0] and run >= n:
            out.append(("run", run, data[at]))
            step = run
        elif n < SHORTEST or n >= longest - 2 and left - n <= 2:
            out.append(("byte", 1, data[at]))
            step = 1
        else:
            out.append(("copy", n, at - place))
            step = n
        for _ in range(step):
            at += 1
            tree.delete(at - reach - 1)
            if at < end:
                best, place = tree.insert(at)
    return out


def raw(data):
    return bytes([RAW]) + len(data).to_bytes(4, "little") * 2 + bytes(data)


def _check(data):
    if not 0 < len(data) <= LARGEST:
        raise PackError("a block has 1 to %d bytes, not %d" % (LARGEST, len(data)))


def pack(data):
    """The block as the original has it: the shorter one of the two kinds, $83 if they are equal, and the bytes as they are when
    packing does not save more than the header."""
    data = bytes(data)
    _check(data)
    copies, runs = (encode(original_parts(data, kind), kind, len(data)) for kind in (COPIES, RUNS))
    best = copies if len(copies) < len(runs) else runs
    return raw(data) if len(best) >= len(data) else best


def pack_tight(data):
    """The shortest block of the three kinds: not greedy, but the cheapest way through all copies and runs."""
    data = bytes(data)
    _check(data)
    return min(_cheapest(data, RUNS), _cheapest(data, COPIES), raw(data), key=len)


def pack_kind(data, kind, room):
    """A block of this kind in at most `room` bytes, as the original's packer does it if that fits, or None. How long the game unpacks a block
    depends on the kind, so a block of the same kind keeps the time of the original best."""
    data = bytes(data)
    _check(data)
    if kind not in (COPIES, RUNS):
        return None
    out = encode(original_parts(data, kind), kind, len(data))
    out = out if len(out) <= room else _cheapest(data, kind)
    return out if len(out) <= room else None


def _cheapest(data, kind):
    total, longest = len(data), LONGEST[kind]
    match = _longest_matches(data, longest)
    runs = [1] * (total + 1)
    for i in range(total - 2, -1, -1):
        if data[i] == data[i + 1]:
            runs[i] = runs[i + 1] + 1
    cost, step = [0] * (total + 1), [None] * total
    for i in range(total - 1, -1, -1):          # in bits: each part has a bit in a flag byte
        best, how = cost[i + 1] + 9, ("byte", 1, data[i])
        n, place = match[i]
        for k in range(SHORTEST, n + 1):
            if cost[i + k] + 17 <= best:
                best, how = cost[i + k] + 17, ("copy", k, i - place)
        run = runs[i] if kind == RUNS else 0
        for k in range(SHORT_RUN[0], min(run, SHORT_RUN[1]) + 1):
            if cost[i + k] + 17 <= best:
                best, how = cost[i + k] + 17, ("run", k, data[i])
        for k in range(LONG_RUN[0], min(run, LONG_RUN[1]) + 1):
            if cost[i + k] + 25 <= best:
                best, how = cost[i + k] + 25, ("run", k, data[i])
        cost[i], step[i] = best, how
    out, at = [], 0
    while at < total:
        out.append(step[at])
        at += step[at][1]
    return encode(out, kind, total)


def _longest_matches(data, longest):
    """[(length, place)] of the longest earlier copy of each byte and what follows it."""
    out, seen = [], {}
    for i in range(len(data)):
        best, place = 0, 0
        chain = seen.setdefault(data[i:i + SHORTEST], [])
        limit = min(longest, len(data) - i)
        for p in reversed(chain):
            if i - p >= WINDOW:
                break
            if best and data[p + best - 1] != data[i + best - 1]:
                continue
            n = 0
            while n < limit and data[p + n] == data[i + n]:
                n += 1
            if n > best:
                best, place = n, p
                if n == limit:
                    break
        out.append((best, place))
        chain.append(i)
    return out


# --- the blocks of the ROM ---------------------------------------------------------------------

def _compare(job):
    from snesdis import profile
    rom = profile.current().read_rom()
    out = []
    for off in job:
        data, size = unpack(rom, off)
        mine = pack(data)
        out.append((off, mine == rom[off:off + size], mine[0] == rom[off]))
    return out


def deal(function, jobs):
    """function(part) for JOBS parts of the list, side by side."""
    with ProcessPoolExecutor(JOBS) as pool:
        return [x for part in pool.map(function, [jobs[k::JOBS] for k in range(JOBS)]) for x in part]


def verify():
    from snesdis.c816 import canon, fa
    import packed_list
    offs = [b.off for b in packed_list.blocks()]
    result = sorted(deal(_compare, offs))
    other = [(o, same_kind) for o, same, same_kind in result if not same]
    print("%d blocks: %d packed again to the bytes of the ROM, %d differ and keep them as long as their contents do not change" % (
        len(result), len(result) - len(other), len(other)))
    for o, same_kind in other:
        print("  %s %s" % (fa(canon(o)), "one other copy" if same_kind else "another kind"))
    return other


def _tight(job):
    from snesdis import profile
    rom = profile.current().read_rom()
    out = []
    for off in job:
        data, size = unpack(rom, off)
        short = pack_tight(data)
        if unpack(short)[0] != data:
            raise PackError("pack_tight: the block at $%06X in the file does not unpack to what it was" % off)
        out.append((off, size - len(short)))
    return out


def tight():
    from snesdis.c816 import canon, fa
    import packed_list
    gain = {}
    for off, n in deal(_tight, sorted((b.off for b in packed_list.blocks()), key=lambda o: o % 7)):
        bank = fa(canon(off))[:2]
        gain[bank] = gain.get(bank, 0) + n
    print("%d bytes: %s" % (sum(gain.values()), ", ".join("%s %d" % g for g in sorted(gain.items(), key=lambda g: -g[1]))))


def main(args):
    from snesdis import profile
    from snesdis.c816 import parse_addr, to_off
    import packed_list
    if args == ["verify"]:
        return int(len(verify()) != len(packed_list.EXCEPTIONS))
    if args == ["tight"]:
        tight()
        return 0
    if args == ["list"]:
        packed_list.show()
        return 0
    if len(args) == 3 and args[0] == "unpack":
        try:
            off = to_off(parse_addr(args[1]))
            if off is None:
                raise PackError("no address in the ROM")
            data = unpack(profile.current().read_rom(), off)[0]
        except (PackError, ValueError) as e:
            raise SystemExit("error: %s: %s" % (args[1], e)) from None
        with open(args[2], "wb") as f:
            f.write(data)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
