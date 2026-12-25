"""Tales of Phantasia for the emulator tools (docs/emulator-runs.md; game.toml [plugins] emulator).

**How an action is started** -- by the game's own script interpreter (C4:0000), at the first frame end where the player has control (`ready`). A short script is
written into work RAM behind the script of the map, the place where the interpreter stands ($13BE) is put on its stack ($D5, as command 05 does it) and it is sent to the new script. So
members, things, skills, flags, shops, battles and the way to another map come about as in the game. FF ends the script and the interpreter goes back.

Parts of an action; they are done in this order, each when the player has control again. All numbers in quotes are hexadecimal:

    {"poke": {"7E14C3": "01"}}       bytes in work RAM
    {"party": [1, 2, 3, 6]}          who is there: commands 46 and 47. 1 is the hero and always first, four at most (1-7; 5 and 7 are guests).
                                     Begin with `control`: who leaves is laid aside, and there are two places for that
    {"level": {"1": 40}}             a member's level: the values the game itself gives with a level (C1:6CB1), with its random numbers in the middle, and the
                                     experience of that level (table C1:7B1C). Then the member's weapon is put on again (4A): the game reckons the rest anew
    {"wear": {"1": ["68", "B4"]}}    command 4A for each thing; what was worn goes into the bag
    {"skills": ["64", "1E"]}         command 44: 00-17 member 3, 1E-2F member 2, 36-41 member 6, 64-88 member 1. "all": every one the members there can have
    {"flags": ["12", "-13"]}         commands 31, 32: a story flag set or cleared
    {"gold": 5000}                   command 01 on the cell 7E:14B3
    {"bag": {"1": 15}}               command 2C: things (15 of a kind at most; from 190 on the things of the story, one of each)
    {"script": "..."}                any commands (hexadecimal, without the end)
    {"warp": "0005", "at": [20, 13], "face": 2, "way": 0}        command 24: the map, the square, where one looks (0 up, 1 right, 2 down, 3 left), how the picture changes
    {"battle": "A", "ground": "2"}   command 15: a battle against a group of table C9:E000 in front of this background
    {"shop": [0, 1]}                 command 43: page and number of the table CB:2565
    {"then": "..."}                  any commands, behind the others
    {"event": [2, "1F"]}             the game's own script of the map that is there now: 0 of a person, 2 of a floor, and its number

**Input profiles**: `walk`, `visit`, `fight`, `cast`, `use`, `keys` (the functions profile_...). They read work RAM and press buttons, nothing else.

**Requirements** beside the generic ones:

    {"map": "0005"}                  the map is there with the picture on
    {"control": true}                the player had control after the action ("0005": on this map)
    {"moved": 3}                     the party walked that many squares, on one map
    {"group": "A"}                   the battle against this group is on, with the monsters of the table in their places
    {"fight": true}                  any battle is on (a hexadecimal number in quotes: against this monster)
    {"hurt": 1}                      the monsters lost that much life, together
    {"struck": 1}                    the monsters and the members together
    {"won": true}                    a battle was on, no monster is left, and the player has control again
    {"does": "1E"}                   the member does this skill in a battle
    {"member": 2}                    the member is there
    {"level": [2, 40]}               the member is there and has this level
    {"skill": "1E"}                  the skill is known
    {"has": "1A9"}                   the thing is in the bag
    {"used": "1"}                    there is one less of it than before
    {"flag": "12"}                   the story flag is set ("-12": it is clear)
    {"shop": [0, 1]}                 the window of command 43 is open with this page and number
    {"voice": "47"}                  this sample is being sent to the sound CPU while it plays (true: any)
    {"menu": true}                   a menu is open, or another page that takes the place of the map
    {"event": [2, "1F"]}             this script of the map was begun by the action "event"
    {"runs": true}                   the game did not come to a BRK and did not start anew
"""
import collections
import json

from snesdis.emu.game import EmuGame, Requirement

W = 0x7E0000
MAP, BRIGHT, CHANGE = 0x1380, 0x142C, 0x1417           # word: from $0400 on a world map; 0-$0F; not 0: the picture gets lighter or darker
WINDOWS, STATE = 0x13B4, 0x137D                        # bits 0-1 a window with text, 2 a script has control, 3 a menu, 7 a battle; bits 1-3: scripts stand still
SCRIPTS, PC, WAIT = 0xBFA0, 0x13BE, 0x13C0             # the scripts of the map; where the interpreter is (from there); frames it waits
STACK, STACK_EMPTY = 0xD5, 0xBF80
PLAYER, WALKS = 0x2140, (0x0C, 0x12)                   # first cell of the player's entity: its kind (on a map, on a world map)
LIST_COLUMN, LIST_ROW, LIST_TOP = 0x05BE, 0x05BF, 0x05CC            # the cursor in the list of spells of a battle (C1:21B2)
PLACE_X, PLACE_Y = 0x2142, 0x2145                     # the player in pixels
MEMBERS, RECORD, PLACES = 0x6A91, 0x100, 6
FLAGS, GOLD = 0x14C3, 0x14B3
BAG, COUNTS, BAG_PLACES, STORY_THINGS = 0x8969, 0x8AA9, 0x13F, 0x1593
GROUP = 0x03C0
FOES, FOE, FOE_PLACES = 0x8169, 0x100, 8               # +1 kind, +4 x, +7 y
LIFE = 0x3F
STREAM, STREAM_LEFT, STREAM_SAMPLE = 0x3A, 0x3E, 0x44
RESET, BREAK = 0x40F01A, 0x40F002
GROUPS, SHOPS, EXPERIENCE = 0xC9E000, 0xCB2565, 0xC17B1C
WALLS, FLOORS, WIDTH, HEIGHT = 0x9E4B, 0xAE4B, 0x133C, 0x133E       # a byte for each square: bit 5 closed, bit 7 the second table has the number of a floor (C6:DCCB)
ROOM = 0x40                                            # bytes a script of an action may take here
SCRIPT_TABLE, NOW = 0xE80000, 0x6180                    # 6 bytes a script, its pointer first; the record of the map, its script's number first
# the start states "bare", "party" and "archer": four members of level 40; the last two with all skills and things of all kinds
BARE = {"party": [1, 2, 3, 6], "level": {"1": 40, "2": 40, "3": 40, "6": 40}}
PARTY = {"party": [1, 2, 3, 6], "level": {"1": 40, "2": 40, "3": 40, "6": 40}, "skills": "all", "gold": 60000,
         "bag": {"%X" % n: 15 if n < 0x40 else 1 for n in range(1, 0x140, 5)}}
ARCHER = {"party": [1, 4, 5, 6], "level": {"1": 40, "4": 40, "5": 40, "6": 40}, "skills": "all", "gold": 60000, "bag": {"%X" % n: 5 for n in range(3, 0x140, 5)}}
PARTS = ("poke", "party", "level", "wear", "skills", "flags", "gold", "bag", "script", "warp", "at", "face", "way", "battle", "ground", "shop", "then", "event")
SKILLS = ((3, 0x00, 0x18), (2, 0x1E, 0x30), (6, 0x36, 0x42), (1, 0x64, 0x89))
# what a level gives (C1:6DB3, 6E62, 6F11, 6FC5, 7055): the random part of HP (0 .. n-1), its fixed part, HP that a level should have at least, for each level, skill points or not
GROWTH = {1: (50, 26, 80, True), 2: (30, 16, 70, True), 3: (40, 16, 75, True), 4: (50, 21, 70, False), 5: (50, 21, 70, False), 6: (40, 21, 60, True)}


def word(w, a):
    return w[a] | w[a + 1] << 8


def le(v, n=2):
    return int(v).to_bytes(n, "little")


def file_offset(a):
    return (0 if a & 0x800000 else 0x400000) | a & 0x3FFFFF


def unpack(rom, o):
    """C7:F4CF: byte 0 kind ($81 LZ with 12-bit distance, $83 the same with runs, else copied), word +1 packed size, word +5 size, data from +9 on"""
    kind, packed, size = rom[o], word(rom, o + 1), word(rom, o + 5)
    if kind not in (0x81, 0x83):
        return bytes(rom[o + 9:o + 9 + size])
    y, end, out, bits = o + 9, o + 9 + packed, bytearray(), 1
    while y < end:
        if bits == 1:
            bits = rom[y] | 0x100
            y += 1
        flag, bits = bits & 1, bits >> 1
        if flag:
            out.append(rom[y])
            y += 1
            continue
        lo, hi = rom[y], rom[y + 1]
        y += 2
        if kind == 0x83 and hi >= 0xF0:
            if hi & 0x0F:
                out += bytes((lo,)) * ((hi & 0x0F) + 3)
            else:
                out += bytes((rom[y],)) * (lo + 0x13)
                y += 1
            continue
        back = lo | (hi & 0x0F) << 8
        for _ in range((hi >> 4) + 3):
            out.append(out[-back])
    return bytes(out)


def raw(*v):
    """Operands of a command, each one byte (C4:062B)"""
    return bytes((0xEF + len(v),)) + bytes(v)


def plan(action):
    """The action as a list of stages: ("ram", [(address, bytes)]), ("script", bytes), ("party", numbers), ("level", number, level), ("skills",)"""
    if not action or set(action) - set(PARTS):
        raise ValueError("unknown action %r" % (action,))
    out, s = [], b""
    if "poke" in action:
        out.append(("ram", [(int(a, 16), bytes.fromhex(h)) for a, h in action["poke"].items()]))
    if "party" in action:
        p = [int(n) for n in action["party"]]
        if len(set(p)) != len(p) or not set(p) <= set(range(1, 8)) or 1 not in p or len(p) > 4:
            raise ValueError("no party %r" % (p,))
        out += [("party", tuple(p)), ("there", tuple(p))]
    for n, v in action.get("level", {}).items():
        if int(n) not in GROWTH or not 1 <= int(v) <= 99:
            raise ValueError("no level %r" % (v,))
        out.append(("level", int(n), int(v)))
    for n, things in action.get("wear", {}).items():
        for t in things:
            s += bytes((0x4A, 0xF0, int(n), 1)) + le(int(t, 16))
    if action.get("skills") == "all":
        out.append(("skills",))
    else:
        for n in action.get("skills", ()):
            s += b"\x44" + raw(int(n, 16))
    for f in action.get("flags", ()):
        s += bytes((0x32 if f.startswith("-") else 0x31, 1)) + le(int(f.lstrip("-"), 16))
    if "gold" in action:
        s += bytes((0x01, 0xC1, 0x00, 0x01)) + le(action["gold"]) + b"\xFF"
    for t, n in action.get("bag", {}).items():
        s += b"\x2C\x01" + le(int(t, 16)) + raw(int(n))
    s += bytes.fromhex(action.get("script", ""))
    out += pieces(s)
    s = b""
    if "warp" in action:
        x, y = action["at"]
        out.append(("script", b"\x24\x01" + le(int(action["warp"], 16)) + raw(int(action.get("way", 0)), x, y, int(action.get("face", 2)))))
    if "battle" in action:
        s += b"\x15\x01" + le(int(action["battle"], 16)) + raw(int(action.get("ground", "2"), 16))
    if "shop" in action:
        s += b"\x43" + raw(*action["shop"])
    s += bytes.fromhex(action.get("then", ""))
    if s:
        out.append(("script", s))
    if "event" in action:
        k, n = action["event"]
        out.append(("event", int(k), int(n, 16)))
    if any(len(q[1]) >= ROOM for q in out if q[0] == "script"):
        raise ValueError("a script takes more than %d bytes" % (ROOM - 1))
    return out


def pieces(s):
    """Many commands of the parts above in scripts that fit; the commands that split() cannot tell apart stay together."""
    out, one = [], b""
    while s:
        n = {0x4A: 6, 0x44: 3, 0x31: 4, 0x32: 4, 0x2C: 6, 0x01: 7}.get(s[0]) or len(s)
        if one and len(one) + n >= ROOM:
            out.append(("script", one))
            one = b""
        one, s = one + s[:n], s[n:]
    return out + ([("script", one)] if one else [])


def record(w, member):
    """Address of the record of a member, or None"""
    return next((MEMBERS + RECORD * i for i in range(PLACES) if w[MEMBERS + RECORD * i + 1] == member), None)


def skill_cell(w, n):
    """7E:7091 and a number for the hero, 7E:7096 + 32 * place of the member for the others (C4:239F)"""
    member, first, _ = next(s for s in SKILLS if s[1] <= n < s[2])
    r = record(w, member)
    if r is None:
        return None
    return 0x7091 + n - first if member == 1 else 0x7096 + 0x20 * ((r - MEMBERS) // RECORD) + n - first


def things(w):
    """{number: how many} in the bag"""
    out = {}
    for i in range(BAG_PLACES):
        n = w[BAG + i] | (w[COUNTS + i] & 0x80) << 1
        if n and w[COUNTS + i] & 15:
            out[n] = w[COUNTS + i] & 15
    return out


def foes(w):
    return [w[FOES + FOE * i + 1] for i in range(FOE_PLACES) if w[FOES + FOE * i + 1]] if w[WINDOWS] & 0x80 else []


# ---- walking, by the pad only
STEPS = {"Up": (0, -1), "Down": (0, 1), "Left": (-1, 0), "Right": (1, 0)}


def way(w, goals, shut=()):
    """The buttons for the squares from the player to the nearest of goals {(x, y)}; None when there is no way."""
    width, height = word(w, WIDTH), word(w, HEIGHT)
    start = place(w)
    before, todo = {start: None}, collections.deque([start])
    taken = {(x, y) for _, x, y in people(w)}
    while todo:
        at = todo.popleft()
        if at in goals and at != start:
            out = []
            while before[at]:
                at, b = before[at]
                out.append(b)
            return out[::-1]
        for b, (dx, dy) in STEPS.items():
            p = x, y = at[0] + dx, at[1] + dy
            if p in before or not 0 <= x < width or not 0 <= y < height or p in shut or p in taken and p not in goals or w[WALLS + y * width + x] & 0x20:
                continue
            before[p] = (at, b)
            todo.append(p)
    return None


def place(w):
    """The square the player stands on"""
    return word(w, PLACE_X) >> 4, word(w, PLACE_Y) >> 4


def people(w):
    """[(place in the list, x, y)] of all figures and things on the map but the player"""
    out = []
    for i in range(9, 48):
        a = 0x2000 + 0x50 * i
        if w[a] in (0x0D, 0x0F, 0x13):
            out.append((i, word(w, a + 2) >> 4, word(w, a + 5) >> 4))
    return out


def floors(w):
    """{(x, y): number}: the squares with a script of their own, the ways out among them"""
    width, height = word(w, WIDTH), word(w, HEIGHT)
    return {(i % width, i // width): w[FLOORS + i] for i in range(min(width * height, 0x1000)) if w[WALLS + i] & 0xA0 == 0x80} if width else {}


def walk_to(m, goals, tries=4):
    """Walks to one of the squares, with the pad; ends when it stands there, when there is no way, or when the player has no control."""
    from snesdis.emu.inputs import BIT
    shut, was = set(), word(m.wram(), MAP)
    for _ in range(200):
        for _ in range(40):
            w = m.wram()
            if GAME.ready(w):
                break
            yield 0
        else:
            return
        if word(w, MAP) != was or tries < 0 or was >= 0x400 or place(w) in goals:
            return
        path = way(w, goals, shut)
        if not path:
            return
        x, y = place(w)
        for _ in range(16):
            yield BIT[path[0]]
            w = m.wram()
            if place(w) != (x, y):
                break
        else:
            dx, dy = STEPS[path[0]]
            shut.add((x + dx, y + dy))
            tries -= 1


def talk(m, i):
    """To the side of a figure, a look at it, A."""
    from snesdis.emu.inputs import _press, parse_buttons
    for _ in range(2):
        here = [(x, y) for n, x, y in people(m.wram()) if n == i]
        if not here:
            return
        x, y = here[0]
        beside = {(x - dx, y - dy): b for b, (dx, dy) in STEPS.items()}
        w = m.wram()
        if place(w) not in beside:
            yield from walk_to(m, set(beside))
            w = m.wram()
        b = beside.get(place(w))
        if b is None:
            return
        yield from _press(parse_buttons(b), 2, 10)
        yield from _press(parse_buttons("A"), 4, 16)
        if not GAME.ready(m.wram()):
            return


def profile_walk(rng, ctx, opt):
    """opt["to"]: squares [x, y] to go to one after the other; a text on the way is gone through with A. ["press", buttons, frames]: buttons in turn, each with this
    pause behind it. ["floor", "80"]: the squares with this script, and 60 frames more. Then nothing (opt["stop"]: the profile ends)."""
    from snesdis.emu.inputs import _hold, _press, parse_buttons
    m = ctx.m
    for goal in opt["to"]:
        if goal[0] == "press":
            for b in goal[1].split():
                yield from _press(parse_buttons(b), 4, int(goal[2]))
            continue
        while not GAME.ready(m.wram()):
            yield from _press(parse_buttons("A"), 3, 9)
        if goal[0] == "floor":
            yield from walk_to(m, {p for p, n in floors(m.wram()).items() if n == int(goal[1], 16)})
            yield from _hold(0, 60)
        else:
            yield from walk_to(m, {tuple(goal)})
    while not opt.get("stop"):
        yield from _hold(0, 60)


def fight(rng, opt):
    """One choice in a battle: a blow, a skill of the buttons, a step, a jump, the menu."""
    from snesdis.emu.inputs import _hold, _press, parse_buttons
    k = rng.random()
    if k < 0.6 or opt.get("attack"):
        yield from _press(parse_buttons("A"), 3, 9)
    elif k < 0.75:
        yield from _press(parse_buttons("B") | parse_buttons(rng.choice(("Up", "Down", "Left", "Right"))), 4, 12)
    elif k < 0.9:
        yield from _hold(parse_buttons(rng.choice(("Left", "Right", "Up", "Down"))), rng.randrange(6, 30))
    elif k < 0.95:
        yield from _press(parse_buttons(rng.choice(("Y", "L", "R", "Select"))), 4, 12)
    else:
        yield from _press(parse_buttons("X"), 4, 24)
        for _ in range(rng.randrange(2, 7)):
            yield from _press(parse_buttons(rng.choice(("Down", "Right", "A", "A", "Left", "Up"))), 3, 12)
        for _ in range(3):
            yield from _press(parse_buttons("B"), 3, 12)


def profile_fight(rng, ctx, opt):
    """Fights with A only until somebody has lost life, then with all commands by turns; opt["attack"]: with A only to the end. Behind the battle A."""
    from snesdis.emu.inputs import _press, parse_buttons
    struck, it = Struck(), {"by": 1, "were": {}, "lost": 0}
    while True:
        w = ctx.m.wram()
        if w[WINDOWS] & 0x80:
            if struck.frame(it, w):
                yield from fight(rng, opt)
            else:
                yield from _press(parse_buttons("A"), 3, 9)
        else:
            yield from _press(parse_buttons("A"), 3, 9)


def profile_keys(rng, ctx, opt):
    """opt["keys"]: buttons in turn, each when the picture is lit; opt["gap"]: frames behind each (12); then A, B and the cross by turns, or with opt["stop"] nothing."""
    from snesdis.emu.inputs import _press, parse_buttons
    keys = opt.get("keys", "").split()
    while True:
        if not keys and opt.get("stop"):
            yield 0
            continue
        b = keys.pop(0) if keys else rng.choice(("A", "A", "B", "Down", "Up", "Right", "Left"))
        while not GAME.lit(ctx.m.wram()):
            yield 0
        yield from _press(parse_buttons(b), 4, int(opt.get("gap", 12)))


def profile_cast(rng, ctx, opt):
    """opt["skill"]: this skill in a battle: for members 2, 3 and 6 by the menu of the battle (X, spells, the member, the place in the list of three columns (C1:21E1), the target),
    for the hero with B, the button of the skills. opt["times"] (1): so often. Then nothing."""
    from snesdis.emu.inputs import _hold, _press, parse_buttons
    m, n = ctx.m, int(opt["skill"], 16)
    who, first, _ = next(s for s in SKILLS if s[1] <= n < s[2])
    while not foes(m.wram()) or not GAME.lit(m.wram()):
        yield 0
    yield from _hold(0, 200 if who == 1 else 90)             # skills 67 and 75 stop the game (BRK in bank C7) when the hero begins one up to 160 frames after the first picture; not later
    if who == 1:
        while True:
            yield from _press(parse_buttons("B"), 6, 60)
            yield from _press(parse_buttons("B") | parse_buttons("Up"), 6, 60)
    for _ in range(int(opt.get("times", 1))):
        w = m.wram()
        r = record(w, who)
        at = n - first
        yield from _press(parse_buttons("X"), 4, 26)
        yield from _press(parse_buttons("A"), 4, 26)
        for _ in range((r - MEMBERS) // RECORD):
            yield from _press(parse_buttons("Down"), 4, 16)
        yield from _press(parse_buttons("A"), 4, 36)
        for _ in range(60):
            w = m.wram()
            row = w[LIST_ROW] + w[LIST_TOP]
            if (row, w[LIST_COLUMN]) == divmod(at, 3):
                break
            yield from _press(parse_buttons("Down" if row < at // 3 else "Up" if row > at // 3 else "Right" if w[LIST_COLUMN] < at % 3 else "Left"), 4, 14)
        yield from _press(parse_buttons("A"), 4, 40)
        for _ in range(3):
            if record(m.wram(), who) is not None and m.wram()[record(m.wram(), who) + 0x26]:
                break
            yield from _press(parse_buttons("A"), 4, 40)
        yield from _hold(0, 240)
    while True:
        yield from _hold(0, 60)


def profile_use(rng, ctx, opt):
    """opt["thing"]: this thing from the bag, in the menu of a map: X, things, its place in the list of two columns, A for it and for one member after the other until there is one less. Then B."""
    from snesdis.emu.inputs import _hold, _press, parse_buttons
    m, n = ctx.m, int(opt["thing"], 16)
    while not GAME.ready(m.wram()) or n not in things(m.wram()):
        yield 0
    w = m.wram()
    at = next(i for i in range(BAG_PLACES) if w[BAG + i] | (w[COUNTS + i] & 0x80) << 1 == n and w[COUNTS + i] & 15)
    had = things(w)[n]
    for b, gap in [("X", 60), ("Right", 12), ("A", 50)] + [("Down", 10)] * (at // 2) + [("Right", 10)] * (at & 1) + [("A", 40)]:
        yield from _press(parse_buttons(b), 4, gap)
    for b in ("", "Right", "Right", "Right", "Down", "Left"):           # members side by side or two and two
        if things(m.wram()).get(n, 0) < had:
            break
        yield from _press(parse_buttons(b) if b else 0, 4, 12)
        yield from _press(parse_buttons("A"), 4, 30)
    for b, gap in [("B", 40)] * 4:
        yield from _press(parse_buttons(b), 4, gap)
    while True:
        yield from _hold(0, 60)


def profile_visit(rng, ctx, opt):
    """Looks round on a map: goes to people, things, doors and any square by turns; in a text, a menu or a battle it presses buttons, A most of all."""
    from snesdis.emu.inputs import _hold, _press, parse_buttons
    m = ctx.m
    while True:
        w = m.wram()
        if not GAME.ready(w):
            if not GAME.lit(w):
                yield from _hold(0, 4)
            elif w[WINDOWS] & 0x80:
                yield from fight(rng, opt)
            else:
                b = "A" if w[WINDOWS] & 7 and rng.random() < 0.8 else rng.choice(("Up", "Down", "A", "A", "B", "B", "B"))
                yield from _press(parse_buttons(b), 3, rng.randrange(5, 12))
            continue
        k = rng.random()
        if word(w, MAP) >= 0x400:
            if k < 0.05:
                yield from _press(parse_buttons(rng.choice(("X", "Start", "Select", "Y"))), 4, 30)
            else:
                yield from _hold(parse_buttons(rng.choice(("Up", "Down", "Left", "Right"))), rng.randrange(8, 90))
        elif k < 0.45:
            n = [p[0] for p in people(w)]
            if n:
                yield from talk(m, rng.choice(n))
            else:
                yield from _hold(parse_buttons(rng.choice(tuple(STEPS))), 16)
        elif k < 0.5:
            yield from _press(parse_buttons(rng.choice(("X", "Start", "Select", "Y"))), 4, 30)
        elif k < 0.75 and floors(w):
            yield from walk_to(m, {rng.choice(sorted(floors(w)))})
            yield from _press(parse_buttons("A"), 3, 5)
        else:
            x, y = place(w)
            x, y = x + rng.randrange(-9, 10), y + rng.randrange(-9, 10)
            yield from walk_to(m, {(x + a, y + b) for a in range(2) for b in range(2)})
        yield 0


class InMap(Requirement):
    def prepare(self, v, rom, image):
        return {"map": int(v, 16)}

    def frame(self, it, w):
        return word(w, MAP) == it["map"] and GAME.lit(w) and not w[WINDOWS] & 0x88


class Control(Requirement):
    def prepare(self, v, rom, image):
        return {"map": None if v is True else int(v, 16)}

    def frame(self, it, w):
        return GAME.ready(w) and it["map"] in (None, word(w, MAP))


class Moved(Requirement):
    def prepare(self, v, rom, image):
        return {"by": int(v), "at": None}

    def frame(self, it, w):
        if not GAME.ready(w):
            return False
        now = (word(w, MAP), *place(w))
        if it["at"] is None or it["at"][0] != now[0]:
            it["at"] = now
        return abs(now[1] - it["at"][1]) + abs(now[2] - it["at"][2]) >= it["by"]


class Group(Requirement):
    """$03C0 has the number, and the monsters' records have the kinds of the table in their order (C8:0020)."""

    def prepare(self, v, rom, image):
        d = unpack(rom, image(GROUPS))
        n = int(v, 16)
        if not 0 <= n < word(d, 0) // 2:
            raise ValueError("no group %s" % v)
        p, kinds = word(d, 2 * n), []
        while d[p]:
            kinds.append(d[p])
            p += 7
        return {"group": n, "foes": kinds}

    def frame(self, it, w):
        return bool(w[WINDOWS] & 0x80) and GAME.lit(w) and word(w, GROUP) == it["group"] and foes(w) == it["foes"]


class Fight(Requirement):
    def prepare(self, v, rom, image):
        return {"foe": None if v is True else int(v, 16)}

    def frame(self, it, w):
        f = foes(w)
        return bool(f) and GAME.lit(w) and it["foe"] in (None, *f)


class Hurt(Requirement):
    def prepare(self, v, rom, image):
        return {"by": int(v), "were": {}, "lost": 0}

    def frame(self, it, w):
        if not foes(w) or not GAME.lit(w):
            return False
        for i in range(FOE_PLACES):
            a = FOES + FOE * i
            if w[a + 1]:
                now, was = word(w, a + LIFE), it["were"].get(i)
                if was is not None and now < was:
                    it["lost"] += was - now
                it["were"][i] = now
        return it["lost"] >= it["by"]


class Struck(Hurt):
    """The same for both sides: the life of the members counts too"""

    def frame(self, it, w):
        done = Hurt.frame(self, it, w)
        if foes(w) and GAME.lit(w):
            for i in range(4):
                now, was = word(w, MEMBERS + RECORD * i + 0x3F), it["were"].get(-1 - i)
                if was is not None and now < was:
                    it["lost"] += was - now
                it["were"][-1 - i] = now
        return done or it["lost"] >= it["by"]


class Does(Requirement):
    """The number of a spell and 1 stands in the member's record (+$26) while it is said. The hero's skills are counted from 1 in $0728-$072B; C1:2ED9 takes their
    points when one begins."""

    def prepare(self, v, rom, image):
        n = int(v, 16)
        return {"skill": n, "who": next(s for s in SKILLS if s[1] <= n < s[2])[0], "points": None}

    def frame(self, it, w):
        r = record(w, it["who"])
        if not w[WINDOWS] & 0x80 or r is None:
            it["points"] = None
            return False
        if it["who"] != 1:
            return w[r + 0x26] == it["skill"] + 1
        was, it["points"] = it["points"], word(w, r + 0x45)
        return was is not None and it["points"] < was and it["skill"] - 0x63 in w[0x0728:0x072C]


class Won(Requirement):
    def prepare(self, v, rom, image):
        return {"on": False, "left": 0}

    def frame(self, it, w):
        if foes(w) and GAME.lit(w):
            it["on"], it["left"] = True, w[0x0664]
        return it["on"] and not it["left"] and GAME.ready(w)


class Member(Requirement):
    def prepare(self, v, rom, image):
        return {"who": int(v)}

    def frame(self, it, w):
        return record(w, it["who"]) is not None


class Level(Requirement):
    def prepare(self, v, rom, image):
        return {"who": int(v[0]), "level": int(v[1])}

    def frame(self, it, w):
        r = record(w, it["who"])
        return r is not None and w[r + 0x47] == it["level"]


class Skill(Requirement):
    def prepare(self, v, rom, image):
        return {"skill": int(v, 16)}

    def frame(self, it, w):
        a = skill_cell(w, it["skill"])
        return a is not None and bool(w[a])


class Has(Requirement):
    def prepare(self, v, rom, image):
        return {"thing": int(v, 16)}

    def frame(self, it, w):
        n = it["thing"] - 0x190
        return bool(w[STORY_THINGS + (n >> 3)] >> (n & 7) & 1) if n >= 0 else it["thing"] in things(w)


class Used(Requirement):
    def prepare(self, v, rom, image):
        return {"thing": int(v, 16), "had": 0}

    def frame(self, it, w):
        was, it["had"] = it["had"], things(w).get(it["thing"], 0)
        return it["had"] < was


class FlagSet(Requirement):
    def prepare(self, v, rom, image):
        return {"flag": int(v.lstrip("-"), 16), "want": not v.startswith("-")}

    def frame(self, it, w):
        return bool(w[FLAGS + (it["flag"] >> 3)] >> (it["flag"] & 7) & 1) == it["want"]


class Shop(Requirement):
    """C2:B1E0 keeps the page at $202D and the place of the list at $201D."""

    def prepare(self, v, rom, image):
        at = image(SHOPS) + 2 * int(v[1])
        return {"page": int(v[0]), "list": rom[at] | rom[at + 1] << 8}

    def frame(self, it, w):
        return bool(w[WINDOWS] & 8) and GAME.lit(w) and w[0x202D] == it["page"] and word(w, 0x201D) == it["list"]


class Menu(Requirement):
    def frame(self, it, w):
        return bool(w[WINDOWS] & 8) and GAME.lit(w)


def writer(m):
    def put(a, b):
        for i, v in enumerate(b):
            m.write(a + i, v)
    return put


class Voice(Requirement):
    """The main CPU sends the bytes of a sample while it is played (docs/formats/sound.md): in two frames one after the other $003E, the groups left, gets less."""

    def prepare(self, v, rom, image):
        return {"sample": None if v is True else int(v, 16), "left": None}

    def frame(self, it, w):
        was, it["left"] = it["left"], (word(w, STREAM_SAMPLE), word(w, STREAM_LEFT)) if w[STREAM] == 1 else None
        return bool(was and it["left"]) and was[0] == it["left"][0] and it["left"][1] < was[1] and it["sample"] in (None, was[0])


class Event(Requirement):
    """The interpreter is at a command of the script of the map, or is through with it, after the action has sent it there."""

    def prepare(self, v, rom, image):
        return {"which": (int(v[0]), int(v[1], 16))}

    def frame(self, it, w):
        return GAME.event == it["which"] and GAME.since > 0 and (word(w, STACK) != STACK_EMPTY or GAME.ready(w))


class Runs(Requirement):
    """The first instruction of Reset did not run (a BRK comes there too)."""

    def prepare(self, v, rom, image):
        return {"at": (image(RESET), image(BREAK))}

    def finish(self, it, cdl):
        return not any(cdl[a] & 1 for a in it["at"])


class Phantasia(EmuGame):
    profiles = {"walk": profile_walk, "visit": profile_visit, "fight": profile_fight, "keys": profile_keys, "cast": profile_cast, "use": profile_use}
    reactive = ("walk", "visit", "fight", "keys", "cast", "use")
    boot = (("inputs/start.inp", ("control",)),)
    confirm = ("",)
    recipes = (("world", "control", ("inputs:inputs/walk.inp",)),
               ("bare", "control", ("do:" + json.dumps(BARE, sort_keys=True), "frames:30")),
               ("party", "control", ("do:" + json.dumps(PARTY, sort_keys=True), "frames:30")),
               ("archer", "control", ("do:" + json.dumps(ARCHER, sort_keys=True), "frames:30")))
    requirements = {"map": InMap(), "control": Control(), "moved": Moved(), "group": Group(), "fight": Fight(), "hurt": Hurt(), "struck": Struck(), "won": Won(), "does": Does(), "member": Member(),
                    "level": Level(), "skill": Skill(), "has": Has(), "used": Used(), "flag": FlagSet(), "shop": Shop(), "menu": Menu(), "voice": Voice(), "event": Event(), "runs": Runs()}
    experience = b""

    def use_rom(self, rom_path, shift_map):
        with open(rom_path, "rb") as f:
            self.rom = f.read()
        self.image = shift_map.image if shift_map else file_offset
        self.sizes = {}
        o = self.image(EXPERIENCE)
        self.experience = self.rom[o:o + 3 * 99]

    def lit(self, w):
        return w[BRIGHT] == 0x0F and not w[CHANGE]

    def room(self, w):
        return word(w, MAP)

    def ready(self, w):
        """The player's entity is of the kind that follows the pad, the scripts of the map have ended, no window, menu, battle or change of the picture is on."""
        return (w[PLAYER] in WALKS and word(w, STACK) == STACK_EMPTY and self.lit(w) and not w[STATE] & 0x0E and not w[WINDOWS] & 0x8C
                and (not w[WINDOWS] & 3 or bool(w[STATE] & 1)))

    def compile_action(self, action):
        return plan(action)

    def start(self, m, stages):
        self.m, self.stages, self.since = m, list(stages), 0
        self.next_stage(m)

    def next_stage(self, m):
        put = writer(m)
        self.since = 0
        while self.stages:
            s = self.stages.pop(0)
            w = m.wram()
            if s[0] == "ram":
                for a, b in s[1]:
                    put(a, b)
                continue
            if s[0] == "script":
                script = s[1]
            elif s[0] == "event":
                a = SCRIPTS + 4
                while w[a] != 0xFF and (w[a], w[a + 1]) != s[1:]:
                    a += 4
                if w[a] == 0xFF:
                    raise RuntimeError("map %04X has no script %r" % (word(w, MAP), s[1:]))
                self.event = s[1:]
                self.call(w, put, word(w, a + 2) + word(w, SCRIPTS))
                return
            elif s[0] == "party":
                there = [w[MEMBERS + RECORD * i + 1] for i in range(PLACES)]
                script = b"".join(b"\x47" + raw(n) for n in there if n and n not in s[1]) + b"".join(b"\x46" + raw(n) for n in s[1] if n not in there)
            elif s[0] == "there":
                now = [w[MEMBERS + RECORD * i + 1] for i in range(4)]
                if sorted(now) != sorted(s[1] + (0,) * (4 - len(s[1]))):
                    raise RuntimeError("the party is %r, not %r: from `control` any can be made" % (now, s[1]))
                continue
            elif s[0] == "level":
                script = self.grow(w, put, s[1], s[2])
            else:
                known = [n for _, first, end in SKILLS for n in range(first, end) if skill_cell(w, n) is not None and not w[skill_cell(w, n)]]
                if not known:
                    continue
                n = (ROOM - 1) // 3
                script = b"".join(b"\x44" + raw(n) for n in known[:n])
                if len(known) > n:
                    self.stages.insert(0, s)
            if script:
                self.run_script(w, put, script)
                return

    def grow(self, w, put, member, level):
        """The numbers a level gives, one level after the other"""
        r = record(w, member)
        if r is None:
            raise RuntimeError("member %d is not there" % member)
        chance, fixed, least, points = GROWTH[member]
        hp = word(w, r + 0x3D)
        tp, now = word(w, r + 0x43), w[r + 0x47]
        for n in range(now, level):
            hp = min(9999, hp + chance // 2 + fixed + max(0, (n - 1) * least - hp) + n + (n >> 1))
            tp = min(999, tp + 10) if points else tp
        up = max(0, level - now)
        put(W + r + 0x3B, le(hp) * 3)
        put(W + r + 0x41, le(tp) * 3)
        put(W + r + 0x47, bytes((level,)))
        put(W + r + 0x50, le(word(w, r + 0x50) + up))
        for a in (0x56, 0x5B, 0x62, 0x67):
            put(W + r + a, bytes((min(255, w[r + a] + up),)))
        put(W + r + 0x89, self.experience[3 * level - 6:3 * level - 3] if level > 1 else bytes(3))
        weapon = word(w, r + 0x7B)
        put(W + r + 0x7B, le(0))
        return bytes((0x4A, 0xF0, member, 1)) + le(weapon)

    def behind(self, number):
        """The place in work RAM behind the script with this number, where longer ones have their end (the longest goes to 7E:ECD5); 64 bytes more were never seen in use."""
        if number not in self.sizes:
            o = self.image(SCRIPT_TABLE) + 6 * number
            self.sizes[number] = unpack(self.rom, file_offset(int.from_bytes(self.rom[o:o + 3], "little")))
        return SCRIPTS + len(self.sizes[number])

    def run_script(self, w, put, script):
        room = self.behind(word(w, NOW))
        self.program = room, word(w, NOW), script + b"\xFF" + bytes(ROOM - 1 - len(script))
        put(W + room, self.program[2])
        self.call(w, put, room - SCRIPTS)

    def keep(self, w, put):
        """Menus and shops use the place of the scripts for themselves; behind them the game unpacks the script of the map again, but not what was written behind it.
        So the program is written anew as soon as the whole script is there and the interpreter stands in the program."""
        room, number, script = self.program
        if bytes(w[room:room + ROOM]) != script and word(w, NOW) == number and room <= SCRIPTS + word(w, PC) < room + ROOM and word(w, STACK) != STACK_EMPTY \
                and bytes(w[SCRIPTS:room]) == self.sizes[number]:
            put(W + room, script)

    def call(self, w, put, place):
        """The interpreter goes on at this place of 7E:BFA0; the command FF there leads back to where it is now."""
        put(W + STACK, le(STACK_EMPTY - 2))
        put(W + STACK_EMPTY - 2, w[PC:PC + 2])
        put(W + PC, le(place))
        put(W + WAIT, le(0))

    def advance(self, m, w):
        """Every frame after start(): the next part of the action when the player has control again."""
        self.since += 1
        if self.program:
            self.keep(w, writer(m))
        if self.stages and self.since > 2 and self.ready(w):
            self.next_stage(m)

    def job_frame(self, m, st, job, w, rel):
        if job.get("action") and self.m is m:
            self.advance(m, w)

    def step_action(self, kind, arg):
        """mkstate.py steps: do:ACTION, an action as in a job (JSON)."""
        return json.loads(arg) if kind == "do" else None

    def settled(self, w):
        self.advance(self.m, w)
        return not self.stages and self.ready(w)

    def new_run(self, job):
        self.stages, self.m, self.event, self.since, self.program = [], None, None, 0, None
        return {"maps": [], "last": None, "ready": 0, "foes": [], "voices": []}

    def watch(self, st, w, f):
        if word(w, MAP) != st["last"]:
            st["last"] = word(w, MAP)
            st["maps"].append("%d:%04X" % (f, st["last"]))
        st["ready"] += self.ready(w)
        x = foes(w)
        if x and self.lit(w) and x not in st["foes"]:
            st["foes"].append(x)

        if w[STREAM] == 1 and word(w, STREAM_SAMPLE) not in st["voices"]:
            st["voices"].append(word(w, STREAM_SAMPLE))

    def result(self, st, w):
        return {"maps": st["maps"][:64], "end_map": "%04X" % word(w, MAP), "ready_frames": st["ready"], "ready_end": self.ready(w), "foes": st["foes"][:16], "voices": ["%X" % v for v in st["voices"]]}


GAME = Phantasia()
