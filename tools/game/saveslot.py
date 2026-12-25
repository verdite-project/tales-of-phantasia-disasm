"""Saved games in a battery file (8 KB): show them, change them, make an example, and prove their layout on the running game.

    python tools/game/saveslot.py show FILE.srm                       every slot with a right checksum
    python tools/game/saveslot.py set FILE.srm SLOT field=value ...   changes fields and the checksum; SLOT 1-3
    python tools/game/saveslot.py example FILE.srm                    the game itself saves the party of emu.py on a world map (inputs/load.inp loads it)
    python tools/game/saveslot.py prove [FILE.srm]                    the layout, on the running game

fields for set: gold, map=400, at=45,6F (square), bag=1B:1,27:5 (thing:how many), flag=12 (sets it; -12 clears it), and for the member at place P (1-6, in the
order of the menu) P.hp P.tp P.level P.exp P.skills=00,01 P.worn=39,A6 (seven at most; 0: nothing). Numbers of maps, squares, things, skills and flags are hexadecimal,
as in the actions of emu.py. What is reckoned from the level (greatest HP and the like) stays: give levels with an action of emu.py and let the game save.

**The file** (save RAM B0:6000-7FFF): slot n from B0:6100 + $A00 * n on; at B0:7F00 $94 when the settings behind it are there (C0:CFC4 makes them), at B0:7F0D the number of
the slot used last, 0-2 (C2:53E1). B0:6000-60FF and 7F10-7FFF are not used.

**A slot** (written at C0:E53B, checked at C0:E86C):

    +0       four letters from C0:E8F1, then the byte at C0:E8F5, then the number of the slot 0-2
    +6       word: how many bytes the slot has, N; not 0 and below $A00
    +8 .. N  cells of work RAM one after the other, runs() below. Lists of the game name them: C0:E8F6 for each of six members, C0:E979 for the others;
             an entry has the address, a kind (1-3: so many bytes; 0: so many of the lowest bits, the first field in the lowest bits of its byte)
    +N       one byte: with it the sum of all bytes from +0 on is 0

prove     1. The game's own file: the checksum is right by the rule above, and written anew from the cells it comes out the same, byte for byte.
          2. Each cell is changed that can be without the game choosing another path (names, values, bag, flags); the game loads the file (inputs/load.inp), and in the
             frame in which the slot has been read, every cell of work RAM has the value this program reads from the file.
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]

SIZE, FIRST, SLOT, SLOTS = 0x2000, 0x100, 0xA00, 3
HEAD = 8
LETTERS, MEMBER_LIST, OTHER_LIST = 0x00E8F1, 0x00E8F6, 0x00E979          # in the ROM: C0:0000 is its first byte
MEMBERS, RECORD, PLACES = 0x6A91, 0x100, 6
SKILLS_AT, BAG, COUNTS, BAG_PLACES = 0x7091, 0x8969, 0x8AA9, 0x140
FLAGS, GOLD, MAP, TILE_X, TILE_Y = 0x14C3, 0x14B3, 0x1380, 0x2C, 0x2E       # +$2C, $2E: the player's square, reckoned when the game saves
# what lies between the head and the lists: (address, bytes)
BEFORE = ((0xE2, 1), (0xE3, 1), (0x0200, 2), (0x143D, 2), (0x143F, 1), (0x07D1, 0x38))
BETWEEN = ((SKILLS_AT, 0xD8), (BAG, BAG_PLACES), (COUNTS, BAG_PLACES), (0x1593, 2), (0x1595, 2), (0x1503, 0x10), (0x1513, 0x80), (FLAGS, 0x40), (0x9D4B, 0x60), (0x1800, 0x300))


def rom():
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        return f.read(0x10000)


def entries(d, at, bank):
    """[(address, bytes or 0, bits)] of a list of the game"""
    out = []
    while d[at:at + 2] != b"\xff\xff":
        a = d[at] | d[at + 1] << 8
        at += 2 + bank
        kind = d[at]
        at += 1
        if kind == 0:
            out.append((a, 0, d[at]))
            at += 1
        else:
            out.append((a, kind, 0))
    return out


def runs(d):
    """[(address, bytes or 0, bits)] in the order of the slot. An address of 0 is one of the places at the end of the second list that hold nothing."""
    out = [(a, n, 0) for a, n in BEFORE]
    for p in range(PLACES):
        out += [(MEMBERS + RECORD * p + a, n, b) for a, n, b in entries(d, MEMBER_LIST, 1)]
    return out + [(a, n, 0) for a, n in BETWEEN] + entries(d, OTHER_LIST, 0)


def bits(d):
    """[(place in the slot, lowest bit, bits, address, lowest bit there)] and the size of the slot"""
    out, at, free = [], HEAD, 0
    for a, n, b in runs(d):
        for i in range(b):                  # C0:E801
            out.append((at, free, 1, a, i))
            free += 1
            if free == 8:
                at, free = at + 1, 0
        if n:
            at, free = at + (free > 0), 0
            out += [(at + i, 0, 8, a + i, 0) for i in range(n)]
            at += n
    return [o for o in out if o[3] > 1], at + (free > 0)


def cells(slot, layout):
    """({address: byte}, {address: which of its bits the slot has})"""
    out, known = {}, {}
    for at, low, width, a, to in layout:
        mask = (1 << width) - 1
        out[a] = out.get(a, 0) & ~(mask << to) | (slot[at] >> low & mask) << to
        known[a] = known.get(a, 0) | mask << to
    return out, known


def pack(slot, layout, have):
    for at, low, width, a, to in layout:
        mask = (1 << width) - 1
        slot[at] = slot[at] & ~(mask << low) | (have[a] >> to & mask) << low
    n = slot[6] | slot[7] << 8
    slot[n] = -sum(slot[:n]) & 0xFF


def valid(slot, d):
    n = slot[6] | slot[7] << 8
    return slot[:5] == d[LETTERS:LETTERS + 5] and 0 < n < SLOT and not sum(slot[:n + 1]) & 0xFF


def read(path):
    if not os.path.isfile(path):
        raise SystemExit("error: %s is missing; `saveslot.py example %s` makes one" % (path, path))
    with open(path, "rb") as f:
        data = bytearray(f.read())
    if len(data) != SIZE:
        raise SystemExit("error: %s is not a battery file of %d bytes" % (path, SIZE))
    return data


def part(n):
    return slice(FIRST + SLOT * n, FIRST + SLOT * (n + 1))


def value(have, a, n):
    return sum(have[a + i] << 8 * i for i in range(n))


def put(have, a, n, v):
    if not 0 <= v < 1 << 8 * n:
        raise SystemExit("error: %d does not fit" % v)
    for i in range(n):
        have[a + i] = v >> 8 * i & 0xFF


def skill_cells(have, r):
    """(address of the first cell, number of its first skill, how many) for the member with this record"""
    from tools.game.emu import SKILLS
    for who, first, end in SKILLS:
        if have[r + 1] & 15 == who:
            return (SKILLS_AT if who == 1 else SKILLS_AT + 5 + 0x20 * ((r - MEMBERS) // RECORD)), first, end - first
    return 0, 0, 0


FIELDS = {"hp": (0x3F, 2), "tp": (0x45, 2), "level": (0x47, 1), "exp": (0x89, 3)}


def show(path):
    data, d = read(path), rom()
    layout, size = bits(d)
    print("slot used last: %d" % (data[0x1F0D] + 1))
    for n in range(SLOTS):
        slot = data[part(n)]
        if not valid(slot, d):
            print("slot %d: %s" % (n + 1, "not valid" if slot[:4] == d[LETTERS:LETTERS + 4] else "empty"))
            continue
        have, _ = cells(slot, layout)
        print("slot %d: %d bytes; map %03X at %02X,%02X; %d gold" % (n + 1, slot[6] | slot[7] << 8, value(have, MAP, 2), have[TILE_X], have[TILE_Y], value(have, GOLD, 3)))
        things = [(have[BAG + i] | (have[COUNTS + i] & 0x80) << 1, have[COUNTS + i] & 15) for i in range(BAG_PLACES)]
        print("  bag     %s" % " ".join("%X:%d" % t for t in things if t[0]))
        print("  flags   %s" % " ".join("%02X" % f for f in range(0x200) if have[FLAGS + (f >> 3)] >> (f & 7) & 1))
        for p in range(PLACES):
            r = MEMBERS + RECORD * p
            if have[r + 1] & 15:
                a, first, count = skill_cells(have, r)
                print("  %d: member %d, %s, skills %s, worn %s" % (
                    p + 1, have[r + 1] & 15, ", ".join("%s %d" % (k, value(have, r + at, size)) for k, (at, size) in FIELDS.items()),
                    ",".join("%02X" % (first + i) for i in range(count) if have[a + i]) or "-", ",".join("%X" % value(have, r + 0x7B + 2 * i, 2) for i in range(7))))
    return 0


def number(name, text, base, *ranges):
    """One of the numbers of a field; what the game has nothing for is refused."""
    try:
        v = int(text, base)
    except ValueError:
        raise SystemExit("error: %s: %r is no %s number" % (name, text, {10: "decimal", 16: "hexadecimal"}[base])) from None
    if not any(a <= v <= b for a, b in ranges):
        form = "%X" if base == 16 else "%d"
        raise SystemExit("error: %s: %s is not from %s" % (name, text, " or ".join((form + " to " + form) % r for r in ranges)))
    return v


def change(path, n, pairs):
    if not 1 <= n <= SLOTS:
        raise SystemExit("error: there are %d slots" % SLOTS)
    data, d = read(path), rom()
    slot = data[part(n - 1)]
    if not valid(slot, d):
        raise SystemExit("error: slot %d holds no game" % n)
    layout, _ = bits(d)
    have, _ = cells(slot, layout)
    for pair in pairs:
        name, _is, text = pair.partition("=")
        who, dot, what = name.partition(".")
        if name == "gold":
            put(have, GOLD, 3, number(name, text, 10, (0, 9999999)))
        elif name == "map":
            put(have, MAP, 2, number(name, text, 16, (0, 0x223), (0x400, 0x402)))
        elif name == "at":
            if text.count(",") != 1:
                raise SystemExit("error: at: a square is written x,y")
            for a, v in zip(((TILE_X, 0x132E), (TILE_Y, 0x1330)), text.split(",")):
                put(have, a[0], 2, number(name, v, 16, (0, 0xFF)))
                put(have, a[1], 1, number(name, v, 16, (0, 0xFF)))
        elif name == "flag":
            f = number(name, text.removeprefix("-"), 16, (0, 511))
            a, bit = FLAGS + (f >> 3), 1 << (f & 7)
            have[a] = have[a] & ~bit | (0 if text.startswith("-") else bit)
        elif name == "bag":
            things = [t.partition(":")[::2] for t in text.split(",")]
            things = [(number(name, t, 16, (1, 319)), number(name, c, 10, (1, 15))) for t, c in things]
            if len({t for t, _c in things}) < len(things):
                raise SystemExit("error: bag: a thing stands there twice; each has one place")
            for i in range(BAG_PLACES):
                t, c = things[i] if i < len(things) else (0, 0)
                have[BAG + i], have[COUNTS + i] = t & 0xFF, c | (t >> 1 & 0x80)
        elif dot and who.isdigit() and 1 <= int(who) <= PLACES and have[MEMBERS + RECORD * (int(who) - 1) + 1] & 15 and what in (*FIELDS, "skills", "worn"):
            r = MEMBERS + RECORD * (int(who) - 1)
            if what == "skills":
                a, first, count = skill_cells(have, r)
                if not count:
                    raise SystemExit("error: this member has no skills")
                numbers = [number(name, v, 16, (first, first + count - 1)) - first for v in text.split(",") if v]
                for i in range(count):
                    have[a + i] = int(i in numbers)
            elif what == "worn":
                worn = text.split(",")
                if len(worn) > 7:
                    raise SystemExit("error: %s: seven things at most" % name)
                for i, v in enumerate(worn):
                    put(have, r + 0x7B + 2 * i, 2, number(name, v, 16, (0, 319)))
            else:
                put(have, r + FIELDS[what][0], FIELDS[what][1], number(name, text, 10, {"level": (1, 99), "hp": (0, 9999), "tp": (0, 999)}.get(what, (0, 256 ** FIELDS[what][1] - 1))))
        else:
            raise SystemExit("error: no field %r" % name)
    pack(slot, layout, have)
    data[part(n - 1)] = slot
    with open(path, "wb") as f:
        f.write(data)
    return 0


def play(m, script, action=None, frame=None):
    """Plays an input script; with an action it starts before that and the script waits until the game is ready again"""
    from snesdis.emu import inputs
    source = inputs.InputSource.from_file(os.path.join(ROOT, *script.split("/")))
    m.run(lambda m, f: (frame(m, f) if frame else None) or m.set_input(inputs.mask_to_names(source.next(None)[0] or 0)), source.total_frames())


def example(path):
    """The party of emu.py goes to a world map; the pad saves with the menu (inputs/save.inp)"""
    from snesdis.emu import mesen
    from snesdis.emu.game import GAME
    from tools.game.emu import PARTY
    m = mesen.Mesen(os.path.join(ROOT, "build", "saveslot", "home"))
    image = os.path.join(ROOT, "baserom.sfc")
    GAME.use_rom(image, None)
    m.load(image)
    play(m, "inputs/start.inp")
    for action in (PARTY, {"warp": "0400", "at": [0x45, 0x6F]}):
        GAME.new_run({})
        GAME.start(m, GAME.compile_action(action))
        m.run(lambda m, f: m.set_input([]) or (GAME.job_frame(m, {}, {"action": 1}, m.wram(), f) and False) or f > 30 and GAME.ready(m.wram()), 1500)
    play(m, "inputs/save.inp")
    from snesdis.emu.mesen import MEM_SRAM
    data = bytes(m.mem(MEM_SRAM))
    m.close()
    if not valid(data[part(0)], rom()):
        raise SystemExit("the game did not save")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    print("%s: slot 1 saved by the game" % path)
    return 0


def prove(path):
    from snesdis.emu import mesen
    data, d = read(path), rom()
    layout, size = bits(d)
    slot = data[part(0)]
    if not valid(slot, d):
        raise SystemExit("slot 1 of %s holds no game" % path)
    print("1. %d bytes by the lists, %d by the slot; checksum right" % (size, slot[6] | slot[7] << 8))
    have, _ = cells(slot, layout)
    again = bytearray(slot)
    for at in range(HEAD, size):
        again[at] = 0
    pack(again, layout, have)
    held = {at for at, *_ in layout} | set(range(HEAD)) | {size}
    bad = [i for i in range(size + 1) if i in held and again[i] != slot[i] and i != size]
    print("   written anew: %d of %d bytes the same; %d places hold nothing" % (len(held) - len(bad), len(held), size + 1 - len(held)))
    changed = os.path.join(ROOT, "build", "saveslot", "changed.srm")
    os.makedirs(os.path.dirname(changed), exist_ok=True)
    for a in (*range(BAG, BAG + BAG_PLACES), *range(COUNTS, COUNTS + BAG_PLACES), *range(SKILLS_AT, SKILLS_AT + 0xD8), *range(0x1503, 0x1593), *range(0x1800, 0x1B00)):
        have[a] = a * 7 & 0xFF
    for p in range(PLACES):
        for off in range(0x50, 0x89):
            a = MEMBERS + RECORD * p + off
            if a in have and off < 0x7B:
                have[a] = a * 5 & 0x7F
    put(have, GOLD, 3, 123456)
    slot = bytearray(slot)
    pack(slot, layout, have)
    data[part(0)] = slot
    with open(changed, "wb") as f:
        f.write(data)
    have, known = cells(slot, layout)
    m = mesen.Mesen(os.path.join(ROOT, "build", "saveslot", "home"))
    m.load(os.path.join(ROOT, "baserom.sfc"), sram=changed)
    best = []

    def frame(m, f):                        # the frame in which the most cells agree: when the game has read the slot and nothing has gone on yet
        w = m.wram()
        wrong = [(a, v, w[a] & known[a]) for a, v in sorted(have.items()) if w[a] & known[a] != v]
        if not best or len(wrong) < len(best[0][1]):
            best[:] = [(f, wrong)]
        return not wrong
    play(m, "inputs/load.inp", frame=frame)
    m.close()
    f, wrong = best[0]
    print("2. loaded: in frame %d %d of %d cells as read from the changed file" % (f, len(have) - len(wrong), len(have)))
    for a, v, r in wrong[:40]:
        print("   %05X: file %02X, RAM %02X" % (a, v, r))
    return 1 if bad or wrong else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("show", "set", "example", "prove"))
    ap.add_argument("file", nargs="?", default="build/example.srm")
    ap.add_argument("slot", nargs="?", type=int)
    ap.add_argument("fields", nargs="*")
    a = ap.parse_args(argv)
    if a.what == "set":
        if a.slot is None or not a.fields:
            ap.error("set needs a slot and fields")
        return change(a.file, a.slot, a.fields)
    return {"show": show, "example": example, "prove": prove}[a.what](a.file)


if __name__ == "__main__":
    sys.exit(main())
