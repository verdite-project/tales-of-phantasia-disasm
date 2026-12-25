"""Plays the menus and holds what they do against docs/menu.md.

    python tools/game/menuplay.py [play] [SCENE ...]   the scenes below in the original, four at a time; without names all of them
    python tools/game/menuplay.py mod                  a window, a word, prices and a list changed in assets/menu, built with --mod: the pages show what the files say
    more: [--rom ROM] [--build-dir build/menuplay]     pictures and logs go there

Scenes: things, food, change, spells, equip, best, buy, sell, prices, inn, settings, buttons, order, strategy, arts, save, load, faults.

**How it is held.** Before a button is pressed the rule of the page, written anew in this file, says which cells change and to what. Then the button is pressed, and *every* cell that the
game saves (tools/game/saveslot.py, without the clock and the place on the map) must be as predicted: a value that is wrong is an error, and so is a change nobody predicted.
Work RAM is written only to prepare a case (hurt members, things in the bag); the menu itself is played with the pad.
"""
import argparse
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(TOOLS)
for _p in (ROOT, TOOLS, os.path.join(TOOLS, "formats", "menu")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import snesdis                      # noqa: E402,F401
from tools.game import saveslot     # noqa: E402

WORKERS = 4
MEMBERS, RECORD, BAG, COUNTS, PLACES = 0x6A91, 0x100, 0x8969, 0x8AA9, 0x13F
MENU = 0x2000                                                       # MenuObject
STATE, PLACE, MOTION, PAGE, CHOICE, WORN_PLACE = 0x11, 0x17, 0x3E, 0x3D, 0x41, 0x1F
FADE, COPIES, CHOSEN_LINE, ITEMS_TOP = 0x1417, 0x91, 0x1433, 0x148A
GOLD, FOOD, KEY_ITEMS, PRICE_FACTOR, TOWN = 0x14B3, (0x1484, 0x1486, 0x1488), 0x1593, 0x148E, 0x148F
BATTLE_STEPS, BATTLE_RATE, RATE_STEPS = 0x143B, 0x148B, 0x148C
KNOWN_ARTS, KNOWN, ART_USES, ART_BUTTONS = 0x7091, 0x70B6, 0x7156, 0x0728
CONFIRM, CANCEL, MENU_BUTTON, TARGET = 0x93, 0x95, 0x97, 0x99
FIELDS = {"kind": (0x01, 1), "ailments": (0x1B, 1), "hpOwn": (0x3B, 2), "hpMax": (0x3D, 2), "hp": (0x3F, 2), "tpOwn": (0x41, 2), "tpMax": (0x43, 2), "tp": (0x45, 2), "level": (0x47, 1), "luck": (0x5C, 1),
          "strength": (0x50, 2), "agilityOwn": (0x5B, 1), "strategy": (0xB2, 1), "absent": (0xD1, 1), "artPlaces": (0xC9, 8),
          **{"worn%d" % i: (0x7B + 2 * i, 2) for i in range(7)}}
MAIN = ("skills", "items", "order", "settings", "equipment", "strategy", "status", "save")
THINGS, THING = 0x89BA1, 0x23                                       # C8:9BA1
WEARERS = 0x4305E                                                   # C4:305E
SHOPS, SHOP_LISTS, TOWN_PRICES = 0xB2565, 0xB25D5, 0x23625
POISON, STONE, PARALYSED, DEAD = 1, 2, 4, 8


def word(w, a):
    return w[a] | w[a + 1] << 8


def value(w, a, n):
    return int.from_bytes(w[a:a + n], "little")


def original():
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        return f.read()


class Rules:
    """What the page says, from the tables of the ROM."""

    def __init__(self, rom):
        self.rom = rom

    def thing(self, n):
        r = self.rom[THINGS + THING * (n - 1):THINGS + THING * n]
        return {"price": value(r, 0, 3), "food": word(r, 3), "attack": word(r, 7), "thrust": word(r, 9), "defence": r[0x12], "evade": r[0x13], "wearers": r[0x1D], "kind": r[0x1E], "becomes": r[0x20] | (n & 0 if n < 0x100 else 0)}

    def wears(self, kind, n):
        return bool(self.rom[WEARERS + kind - 1] & self.thing(n)["wearers"])

    def price(self, n, factor=0, town=0, selling=False):
        """Shop_GetPrice C2:3543"""
        p = self.thing(n)["price"]
        if p >> 16 == 0xFF:
            o = TOWN_PRICES + 30 * town + 3 * (n - 0x12F)
            p = value(self.rom, o, 3)
        if selling:
            return max(1, p // 2)
        return max(1, p * factor // 256) if factor else p

    def shop(self, n):
        out, a = [], SHOP_LISTS + word(self.rom, SHOPS + 2 * n)
        while word(self.rom, a) != 0xFFFF:
            out.append(word(self.rom, a))
            a += 2
        return out

    def key(self, n):
        """What decides which of two things is better: C2:86D7 and C2:6206 say the same."""
        t = self.thing(n)
        return t["attack"] + t["thrust"] if 0 < t["kind"] < 8 else t["evade"] if t["kind"] == 9 else t["defence"]


def bag_of(w):
    """{thing: how many}"""
    return {w[BAG + i] | (w[COUNTS + i] & 0x80) << 1: w[COUNTS + i] & 15 for i in range(PLACES + 1) if w[COUNTS + i] & 15}


class Play:
    """One run. `script(play)` is a generator: it yields the buttons of each frame ("" none) and looks at play.w, the work RAM at the end of the last one."""

    def __init__(self, rom, home, script, state=None, sram=None):
        self.rom, self.home, self.script, self.state, self.sram = rom, home, script, state, sram
        self.good, self.bad = 0, 0
        with open(rom, "rb") as f:
            self.rules = Rules(f.read())
        layout, _size = saveslot.bits(saveslot.rom())
        self.masks = {}
        for _at, _low, width, a, to in layout:
            self.masks[a] = self.masks.get(a, 0) | ((1 << width) - 1) << to
        for a in (0xE2, 0xE3, 0xE4, 0xE5, 0x2C, 0x2D, 0x2E, 0x2F, 0x132E, 0x1330, *range(0x135C, 0x135E)):       # clock and place
            self.masks.pop(a, None)

    def run(self, limit=60000):
        from snesdis.emu import inputs as inp
        from snesdis.emu import jobs, mesen
        from snesdis.emu.game import GAME
        shutil.rmtree(self.home, ignore_errors=True)
        os.makedirs(self.home)
        self.m = m = mesen.Mesen(self.home)
        try:
            m.load(os.path.abspath(self.rom), state=self.state, sram=self.sram)
            jobs.use_rom(os.path.abspath(self.rom))
            GAME.new_run({})
            gen, end = self.script(self), []

            def frame(m_, f):
                self.w, self.frame = m_.wram(), f
                if GAME.m is m_:
                    GAME.advance(m_, self.w)
                try:
                    keys = next(gen)
                except StopIteration:
                    end.append(1)
                    return True
                m_.set_input(inp.mask_to_names(inp.parse_buttons(keys)))
                return False
            m.run(frame, limit, timeout=900)
            if not end:
                raise RuntimeError("the script did not end in %d frames" % limit)
        finally:
            m.close()
        return self

    # ---- what a script can do

    def wait(self, n):
        for _i in range(n):
            yield ""

    def until(self, test, what, limit=1500):
        for _i in range(limit):
            if test():
                return
            yield ""
        raise RuntimeError("%s: did not come in %d frames; state %02X, page %d" % (what, limit, self.w[MENU + STATE], self.w[MENU + PAGE]))

    def settle(self, quiet=6, limit=900):
        """Until the menu takes the next button: the cursor stands, nothing fades, nothing waits for a copy (Menu_Run)."""
        still = 0
        for _i in range(limit):
            w = self.w
            still = still + 1 if not w[MENU + MOTION] & 1 and not w[FADE] and not w[COPIES] else 0
            if still >= quiet:
                return
            yield ""
        raise RuntimeError("the menu does not come to rest")

    def press(self, keys, frames=2):
        for k in keys.split():
            yield from self.wait(1)
            for _i in range(frames):
                yield k
            yield from self.wait(4)
            yield from self.settle()

    def action(self, what):
        from snesdis.emu.game import GAME
        yield from self.until(lambda: GAME.ready(self.w), "control")
        GAME.start(self.m, GAME.compile_action(what))
        yield ""
        yield from self.until(lambda: GAME.ready(self.w) and not GAME.stages, "end of the action")

    def snap(self, name):
        path = os.path.join(self.home, name + ".png").replace("\\", "/")
        sid = self.m.load_script("shot", 'local done=false\nemu.addEventCallback(function()\n if done then return end\n done=true\n local f=io.open("%s","wb")\n f:write(emu.takeScreenshot())\n f:close()\nend, emu.eventType.endFrame)\n' % path)
        yield from self.wait(3)
        self.m.remove_script(sid)

    def poke(self, a, v, n=1):
        """Takes effect at once, also in self.w."""
        w = bytearray(self.w)
        for i in range(n):
            self.m.write(0x7E0000 + a + i, v >> 8 * i & 0xFF)
            w[a + i] = v >> 8 * i & 0xFF
        self.w = bytes(w)

    def recent(self, things):
        """recentItems (7E:1474) behind C4:1298: a new thing comes to the front unless it is one of the eight; with bit 6 of scriptFlags the list begins anew."""
        have, anew = [word(self.w, 0x1474 + 2 * i) for i in range(8)], self.w[0x137D] & 0x40
        for n in things:
            if anew:
                have, anew = [n] + [0] * 7, 0
            elif n not in have:
                have = [n] + have[:7]
        return {0x1474 + 2 * i: (n, 2) for i, n in enumerate(have)}

    def member(self, place, **fields):
        for name, v in fields.items():
            o, n = FIELDS[name]
            self.poke(MEMBERS + RECORD * place + o, v, n)

    def get(self, place, name):
        o, n = FIELDS[name]
        return value(self.w, MEMBERS + RECORD * place + o, n)

    def set_bag(self, things):
        """things: [(number, how many)] from the first place on, the rest empty"""
        for i in range(PLACES + 1):
            n, c = things[i] if i < len(things) else (0, 0)
            if self.w[BAG + i] != n & 0xFF:
                self.poke(BAG + i, n & 0xFF)
            if self.w[COUNTS + i] != (c | n >> 1 & 0x80):
                self.poke(COUNTS + i, c | n >> 1 & 0x80)

    # ---- holding

    def check(self, name, right, text=""):
        self.good, self.bad = self.good + bool(right), self.bad + (not right)
        print("%s %s%s" % ("ok  " if right else "BAD ", name, ": " + str(text) if text != "" else ""))

    def expect(self, name, want, members=(), bag=None):
        """want: {cell: (value, bytes)}; members: [(place, {field: value})]; bag: {thing: how many} afterwards, wherever they stand. Call it before the button; the result is the check for behind it."""
        before, cells = self.w, {}
        for a, (v, n) in want.items():
            for i in range(n):
                cells[a + i] = v >> 8 * i & 0xFF
        for place, fields in members:
            for f, v in fields.items():
                o, n = FIELDS[f]
                for i in range(n):
                    cells[MEMBERS + RECORD * place + o + i] = v >> 8 * i & 0xFF
        text = ", ".join(["%s %s" % (f, v) for _p, fields in members for f, v in fields.items()] + ["%04X %X" % (a, v) for a, (v, _n) in want.items()] + (["bag %s" % " ".join("%X:%d" % t for t in sorted(bag.items())[:6])] if bag is not None else [])) or "nothing changes"

        def after():
            wrong = []
            for a, mask in sorted(self.masks.items()):
                if BAG <= a < COUNTS + 0x140 and bag is not None:
                    continue
                v = cells.get(a, before[a]) & mask
                if self.w[a] & mask != v:
                    wrong.append("%04X is %02X and not %02X" % (a, self.w[a] & mask, v))
            if bag is not None and bag_of(self.w) != {t: c for t, c in bag.items() if c}:
                wrong.append("bag " + " ".join("%X:%d" % t for t in sorted(bag_of(self.w).items())[:8]))
            self.check(name, not wrong, text if not wrong else "; ".join(wrong[:6]) + " (predicted: %s)" % text)
        return after

    # ---- the main page

    def open_menu(self):
        from snesdis.emu.game import GAME
        yield from self.until(lambda: GAME.ready(self.w), "control")
        for _i in range(3):
            yield "X"
        yield from self.until(lambda: self.w[MENU] == 9 and self.w[MENU + STATE] < 8 and not self.w[FADE], "menu")
        yield from self.settle()

    def line(self, name):
        """Moves the cursor of the main page to this line: right goes through all eight in a ring, down changes the row."""
        want = MAIN.index(name)
        for _i in range(9):
            here = self.w[MENU + STATE]
            if here == want:
                return
            if here > 7:
                raise RuntimeError("not on the main page: state %02X" % here)
            yield from self.press("Down" if want == (here + 4) % 8 else "Right" if (want - here) % 8 <= 4 else "Left")
        raise RuntimeError("line %s" % name)

    def page(self, name, place=None):
        """Opens a page from the main page; with a place it chooses that member."""
        yield from self.line(name)
        yield from self.press("A")
        if place is not None:
            yield from self.corner(place, 0x13)
            yield from self.press("A")
        yield from self.until(lambda: self.w[MENU + PAGE] != 0, "page " + name)
        yield from self.settle(12)

    def corner(self, place, first):
        """One of four in a square, states first to first + 3."""
        here = self.w[MENU + STATE] - first
        if (here ^ place) & 1:
            yield from self.press("Right")
        if (here ^ place) & 2:
            yield from self.press("Down")
        if self.w[MENU + STATE] != first + place:
            raise RuntimeError("member %d: state %02X" % (place, self.w[MENU + STATE]))

    def main(self):
        """Back to the main page"""
        for _i in range(6):
            if self.w[MENU + PAGE] == 0 and self.w[MENU + STATE] < 8:
                return
            yield from self.press("B")
            yield from self.settle(12)
        raise RuntimeError("no way back: state %02X" % self.w[MENU + STATE])


def share(n, d):
    return max(1, n // d)


# ---- the scenes

def use(p, n, place, before, after, text, want=None, keep=False):
    """One thing used on a member (place None: on nobody). after: fields as they must be, None: refused."""
    yield from p.main()
    p.set_bag([(n, 2)])
    if place is not None and before:
        p.member(place, **before)
    p.poke(ITEMS_TOP, 0)
    yield from p.page("items")
    refused = after is None and want is None
    held = p.expect("%X %s" % (n, text), want or {}, [(place, after)] if after else [], {n: 2 if refused or keep else 1})
    yield from p.press("A")
    if place is not None:
        yield from p.corner(place, 0x0A)
        yield from p.press("A")
        yield from p.wait(20)
        yield from p.settle()
    held()


def things(p):
    yield from p.open_menu()
    hurt = {"hp": 100, "hpMax": 987, "tp": 7, "tpMax": 95, "ailments": 0}
    both = {"hpMax": 987, "hpOwn": 900, "tpMax": 95, "tpOwn": 90, "hp": 100, "tp": 7, "ailments": 0}
    for n, place, before, after, text in (
            (0x3D, 0, hurt, {"hp": 100 + 6 * 98}, "HP 60 %"), (0x3E, 1, hurt, {"tp": 7 + 6 * 9}, "TP 60 %"), (0x3F, 2, hurt, {"hp": 688, "tp": 61}, "both 60 %"),
            (0xF2, 3, hurt, {"hp": 100 + 3 * 98}, "HP 30 %"), (0xF3, 0, hurt, {"tp": 7 + 3 * 9}, "TP 30 %"), (0xF4, 1, hurt, {"hp": 394, "tp": 34}, "both 30 %"),
            (0x3D, 2, {**hurt, "hp": 900}, {"hp": 987}, "HP 60 %, not above the most"), (0xF2, 0, {**hurt, "hp": 987}, None, "HP 30 % with all HP: refused"),
            (0x3D, 1, {**hurt, "ailments": STONE}, None, "HP 60 % for a stone: refused"),
            (0x40, 1, both, {"tpMax": 104, "tpOwn": 99, "tp": 16}, "most TP +10 %"), (0x41, 0, both, {"hpMax": 1085, "hpOwn": 998, "hp": 198}, "most HP +10 %"),
            (0xF5, 2, both, {"tpMax": 99, "tpOwn": 94, "tp": 11}, "most TP +5 %"), (0xF6, 3, both, {"hpMax": 1036, "hpOwn": 949, "hp": 149}, "most HP +5 %"),
            (0x42, 0, {"strength": 300}, {"strength": 302}, "strength +2"), (0xF7, 1, {"strength": 300}, {"strength": 301}, "strength +1"),
            (0x43, 2, {"agilityOwn": 50}, {"agilityOwn": 52}, "agility +2"), (0xF8, 3, {"agilityOwn": 254}, {"agilityOwn": 255}, "agility +1"), (0xF8, 3, {"agilityOwn": 255}, None, "agility 255: refused"),
            (0xEC, 1, {**hurt, "hp": 0, "ailments": DEAD}, {"hp": 987 // 4, "ailments": 0}, "revives, a quarter of the HP"), (0xEC, 1, hurt, None, "revives nobody who lives: refused"),
            (0xF1, 2, {**hurt, "ailments": 7}, {"ailments": 0}, "cures poison, stone, paralysis"), (0xF1, 2, {**hurt, "ailments": 0}, None, "cures nobody who is well: refused"),
            (0xFB, 0, hurt, {"hp": 987, "tp": 95}, "all HP and TP"), (0x66, 1, {**hurt, "hp": 0, "ailments": DEAD}, {"hp": 987, "ailments": 0}, "all HP, also for the dead")):
        for q in range(4):
            p.member(q, ailments=0)
        yield from use(p, n, place, before, after, text)
    for q in range(4):
        p.member(q, ailments=0, hp=500, hpMax=900, tp=50, tpMax=90)
    mean = sum(p.get(q, "luck") for q in range(4)) // 4
    for n, want, keep, text in ((0x45, {PRICE_FACTOR: (0x80, 1)}, False, "half prices"), (0xED, {PRICE_FACTOR: (0xB3, 1)}, False, "70 % of the prices"),
                                (0x110, {PRICE_FACTOR: (256 - min(mean, 0xCC), 1)}, True, "prices by the mean luck %d" % mean),
                                (0xF9, {BATTLE_RATE: (1, 1), RATE_STEPS: (500, 2)}, False, "few battles"), (0xFA, {BATTLE_RATE: (0xFF, 1), RATE_STEPS: (500, 2)}, False, "many battles")):
        yield from use(p, n, None, None, None, text, want, keep)
    # $10E: the rate is chosen, right goes FF -> 0 -> 1. The steps of an earlier thing end only where battles come
    for here, steps in ((40, 0), (0, 77)):
        yield from p.main()
        p.set_bag([(0x10E, 1)])
        p.poke(ITEMS_TOP, 0)
        p.poke(BATTLE_RATE, 0)
        p.poke(BATTLE_STEPS, here)
        p.poke(RATE_STEPS, 77, 2)
        yield from p.page("items")
        yield from p.press("A")
        p.check("10E opens state 8", p.w[MENU + STATE] == 8, "%02X" % p.w[MENU + STATE])
        held = p.expect("10E right, confirm, %s battles here" % ("with" if here else "without"), {BATTLE_RATE: (1, 1), RATE_STEPS: (steps, 2)}, bag={0x10E: 1})
        yield from p.press("Right A")
        held()


def food(p):
    yield from p.open_menu()
    dish = next(n for n in range(0x100, 0x130) if p.rules.thing(n)["food"])
    f = p.rules.thing(dish)["food"]
    for owned, have, want, text in ((0x0E, (0, 0, 0), (0, 0, f), "three bags: the largest first"), (0x0E, (0, 0, 20000 - 30), (0, f - 30, 20000), "the rest into the second"),
                                    (0x0E, (0, 2000 - 10, 20000 - 30), (f - 40, 2000, 20000), "the rest into the first"), (0x02, (150, 0, 0), (min(200, 150 + f), 0, 0), "one bag: what does not fit is lost"),
                                    (0x02, (200, 0, 0), None, "all full: refused")):
        yield from p.main()
        p.set_bag([(dish, 3)])
        p.poke(ITEMS_TOP, 0)
        p.poke(KEY_ITEMS + 1, p.w[KEY_ITEMS + 1] & ~0x0E | owned)
        for a, v in zip(FOOD, have):
            p.poke(a, v, 2)
        yield from p.page("items")
        held = p.expect("food %d: %s" % (f, text), dict(zip(FOOD, ((v, 2) for v in want))) if want else {}, bag={dish: 2 if want else 3})
        yield from p.press("A A" if want else "A")
        held()


def spells(p):
    """Spells of the member of kind 2, who stands in place 1."""
    yield from p.open_menu()
    level = p.get(1, "level")
    for number, spread, base, each, everyone in ((0, 4, 100, 2, False), (3, 16, 500, 8, False), (7, 32, 2500, 32, False), (0x0C, 64, 800, 8, True), (0x10, 128, 1600, 32, True)):
        yield from p.main()
        for q in range(4):
            p.member(q, ailments=0, hp=11, hpMax=9000, tp=90, tpMax=90)
        for i in range(5, 7):
            p.member(1, **{"worn%d" % i: 0})
        yield from p.page("skills", 1)
        yield from p.press("Down")
        for _i in range(number // 3):
            yield from p.press("Down")
        for _i in range(number % 3):
            yield from p.press("Right")
        yield from p.press("A")
        p.check("spell %X asks who" % number, p.w[MENU + STATE] in range(0x0A, 0x0E), "%02X" % p.w[MENU + STATE])
        cost = word(p.w, MENU + 0x43)
        if not everyone:
            yield from p.corner(3, 0x0A)
        yield from p.press("A")
        yield from p.wait(20)
        least = 11 + base + each * level
        got = [p.get(q, "hp") for q in range(4)]
        hit = range(4) if everyone else (3,)
        p.check("spell %X heals %d to %d" % (number, least - 11, least - 12 + spread), all(least <= got[q] < least + spread if q in hit else got[q] == 11 for q in range(4)), got)
        p.check("spell %X costs %d TP" % (number, cost), p.get(1, "tp") == 90 - cost and cost > 0, p.get(1, "tp"))


def fits(p, kind, place):
    """Three things for this place that a member of this kind can wear, the best last"""
    r = p.rules
    kinds = {0: range(1, 8), 1: (8,), 2: (9,), 3: (10,), 4: (11,), 5: (12,), 6: (12,)}[place]
    out, seen = [], set()
    for n in range(1, 0x140):
        if r.thing(n)["kind"] in kinds and r.wears(kind, n) and r.key(n) not in seen and n not in (0x10F, 0x4F):
            seen.add(r.key(n))
            out.append(n)
    out.sort(key=r.key)
    return [out[0], out[len(out) // 2], out[-1]] if len(out) > 2 else out


def equip(p):
    yield from p.open_menu()
    for place in (0, 1, 2, 3, 4):
        have = fits(p, 1, place)
        if len(have) < 3:
            p.check("place %d" % place, False, "only %d things" % len(have))
            continue
        low, middle, best = have
        yield from p.main()
        p.member(0, **{"worn%d" % i: 0 for i in range(7)})
        p.member(0, **{"worn%d" % place: middle})
        p.set_bag([(low, 1), (best, 2)])
        yield from p.page("equipment", 0)
        p.check("place %d opens state 37" % place, p.w[MENU + STATE] == 0x37, "%02X" % p.w[MENU + STATE])
        yield from p.press("A Down" + " Down" * place)
        p.check("place %d is under the cursor" % place, (p.w[MENU + STATE], p.w[MENU + WORN_PLACE]) == (0x1B, place), "%02X %d" % (p.w[MENU + STATE], p.w[MENU + WORN_PLACE]))
        held = p.expect("put on %X at place %d, the first of the list" % (best, place), {}, [(0, {"worn%d" % place: best})], {low: 1, best: 1, middle: 1})
        yield from p.press("A A")
        held()
        # take off
        yield from p.main()
        yield from p.page("equipment", 0)
        yield from p.press("Right" if p.w[MENU + STATE] == 0x37 else "")
        for _i in range(3):
            if p.w[MENU + STATE] != 0x17:
                yield from p.press("Right")
        held = p.expect("take off %X" % best, {}, [(0, {"worn%d" % place: 0})], {low: 1, best: 2, middle: 1})
        yield from p.press("A Down" + " Down" * place + " A")
        held()


def best(p):
    yield from p.open_menu()
    for member, kind in ((0, 1), (1, 2), (2, 3), (3, 6)):
        yield from p.main()
        want, bag, worn = {}, {}, {}
        for place in range(5):
            have = fits(p, kind, place)
            if not have:
                worn[place] = 0
                continue
            worn[place] = have[-1] if place == 1 else have[0] if place != 2 else 0
            for n in have:
                if n != worn[place]:
                    bag[n] = bag.get(n, 0) + 1
        for place in range(5):
            have = fits(p, kind, place)
            if have and (not worn[place] or p.rules.key(have[-1]) > p.rules.key(worn[place])):
                want["worn%d" % place] = have[-1]
        p.member(member, **{"worn%d" % i: 0 for i in range(7)}, **{})
        p.member(member, **{"worn%d" % i: n for i, n in worn.items()})
        p.set_bag(list(bag.items()))
        after = dict(bag)
        for f, n in want.items():
            after[n] = after.get(n, 0) - 1
            old = worn[int(f[4:])]
            if old:
                after[old] = after.get(old, 0) + 1
        yield from p.page("equipment", member)
        for _i in range(3):
            if p.w[MENU + STATE] != 0x18:
                yield from p.press("Right")
        held = p.expect("best for the member of kind %d" % kind, {}, [(member, want)], after)
        yield from p.press("A A")
        held()


def shop_open(p, number, **cells):
    from snesdis.emu.game import GAME
    yield from p.until(lambda: GAME.ready(p.w), "control")
    GAME.start(p.m, GAME.compile_action({"shop": [0, number]}))
    yield ""
    yield from p.until(lambda: p.w[MENU] == 9 and p.w[MENU + STATE] == 0x4B and not p.w[FADE], "shop")
    yield from p.settle(12)


def shop_leave(p):
    from snesdis.emu.game import GAME
    for _i in range(4):
        if p.w[MENU] == 9 and p.w[MENU + STATE] not in (0x4B, 0x4C, 0x4D):
            yield from p.press("B")
    for _i in range(3):
        yield "B"
    yield from p.until(lambda: GAME.ready(p.w) and not GAME.stages, "end of the shop")


def buy(p, number=0, factor=0, town=0, rows=(0, 2, 3)):
    """rows: rows of the list; the first is bought twice, the others once"""
    from snesdis.emu.game import GAME
    yield from p.until(lambda: GAME.ready(p.w), "control")
    goods = p.rules.shop(number)
    rows = [r for r in rows if r < len(goods)]
    p.set_bag([(goods[rows[0]], 3)])
    p.poke(GOLD, 100000, 3)
    p.poke(PRICE_FACTOR, factor)
    p.poke(TOWN, town)
    yield from shop_open(p, number)
    yield from p.press("A")
    total, bag, here = 0, {goods[rows[0]]: 3}, 0
    for k, r in enumerate(rows):
        yield from p.press(" ".join(["Down"] * (r - here)))
        here = r
        times = 2 if k == 0 else 1
        yield from p.press(" ".join(["Right"] * times))
        total += times * p.rules.price(goods[r], factor, town)
        bag[goods[r]] = bag.get(goods[r], 0) + times
    recent = p.recent([goods[r] for r in rows])
    held = p.expect("shop %d, %d %% of the price: %d kinds for %d" % (number, round((factor or 256) / 2.56), len(rows), total), {GOLD: (100000 - total, 3), **recent}, bag=bag)
    yield from p.press("A A")
    yield from p.wait(10)
    held()
    yield from shop_leave(p)
    p.check("the special price ends", p.w[PRICE_FACTOR] == 0, p.w[PRICE_FACTOR])


def prices(p):
    from snesdis.emu.game import GAME
    yield from buy(p, 0, 0x80)
    yield from buy(p, 3, 0xB3)
    yield from buy(p, 2, 0xD8)
    # no shop has the goods to trade with; they are sold for half of what they cost in this town
    p.check("no shop has the things 12F to 138", not any(0x12F <= t <= 0x138 for n in range(0x38) for t in p.rules.shop(n)))
    for town in (0, 5, 18):
        yield from p.until(lambda: GAME.ready(p.w), "control")
        p.set_bag([(0x12F, 1), (0x135, 2)])
        p.poke(GOLD, 1000, 3)
        p.poke(TOWN, town)
        yield from shop_open(p, 0)
        yield from p.press("Right A Right Down Right Right")
        total = p.rules.price(0x12F, 0, town, True) + 2 * p.rules.price(0x135, 0, town, True)
        held = p.expect("goods to trade with in town %d: %d" % (town, total), {GOLD: (1000 + total, 3)}, bag={})
        yield from p.press("A A")
        yield from p.wait(10)
        held()
        yield from shop_leave(p)


def sell(p):
    from snesdis.emu.game import GAME
    yield from p.until(lambda: GAME.ready(p.w), "control")
    goods = [n for n in p.rules.shop(4)][:3]
    p.set_bag([(goods[0], 4), (goods[1], 1), (goods[2], 2)])
    p.poke(GOLD, 1000, 3)
    p.poke(PRICE_FACTOR, 0x80)
    yield from shop_open(p, 0)
    yield from p.press("Right A")
    p.check("list of what can be sold", p.w[MENU + STATE] == 0x4F, "%02X" % p.w[MENU + STATE])
    order = [word(p.w, 0x944B + 2 * i) for i in range(3)]
    p.check("in the order of the bag", order == goods, " ".join("%X" % n for n in order))
    yield from p.press("Right Right Right Down Right")
    total = 3 * p.rules.price(goods[0], selling=True) + p.rules.price(goods[1], selling=True)
    held = p.expect("sold 3 and 1 for %d, half of the price without the special one" % total, {GOLD: (1000 + total, 3)}, bag={goods[0]: 1, goods[2]: 2})
    yield from p.press("A A")
    yield from p.wait(10)
    held()


def settings(p):
    yield from p.open_menu()
    for a, v, n in ((0x13C9, 3, 1), (0x03C4, 1, 1), (0x05FB, 1, 1), (0x03C6, 1, 1), (0x03C7, 1, 1), (0x0200, 0x5100, 2), (0x0202, 0x0114, 2)):
        p.poke(a, v, n)
    yield from p.page("settings")
    p.check("opens state 34", p.w[MENU + STATE] == 0x34, "%02X" % p.w[MENU + STATE])
    mode = p.m.read(0x307F0A)
    yield from p.press("Down")
    for keys, want, text in (("Right", {0x13C9: (4, 1)}, "speed of the texts 4"), ("Right Right", {0x13C9: (1, 1)}, "5, then 1 again"), ("Left", {0x13C9: (5, 1)}, "left: 5")):
        held = p.expect("speed: " + text, want)
        yield from p.press(keys)
        held()
    yield from p.press("Down Down Down Down")
    p.check("four lines of the buttons", p.w[MENU + STATE] == 0x28, "%02X" % p.w[MENU + STATE])
    yield from p.press("Down")
    held = p.expect("sound mode: no cell of the party", {})
    yield from p.press("Left")
    held()
    p.check("sound mode one higher in the ring", p.m.read(0x307F0A) == (mode + 1) % 3, "%d, was %d" % (p.m.read(0x307F0A), mode))
    yield from p.press("Right")
    p.check("sound mode back", p.m.read(0x307F0A) == mode, p.m.read(0x307F0A))
    for keys, want, text in (("Down Right", {0x03C4: (0, 1)}, "notice of battles off"), ("Down Right", {0x05FB: (0, 1)}, "target by hand"), ("Left Left", {0x05FB: (2, 1)}, "target automatic"),
                             ("Down Right", {0x03C6: (0, 1)}, "voices of the arts off"), ("Down Right", {0x03C7: (0, 1)}, "other voices off")):
        held = p.expect(text, want)
        yield from p.press(keys)
        held()
    red, blue = 0x5100 & 31, 0x5100 >> 10 & 31
    held = p.expect("upper colour: red %d, blue %d" % (red + 2, blue - 1), {0x0200: (0x5100 + 2 - 0x400, 2)})
    yield from p.press("Down Right Right Down Down Left")
    held()
    held = p.expect("lower colour: green 9", {0x0202: (0x0114 + 0x20, 2)})
    yield from p.press("Down Down Right")
    held()
    # restore: all as when the page was opened
    yield from p.press("Up Up Up Up Up")
    for _i in range(12):
        if p.w[MENU + STATE] in (0x34, 0x35):
            break
        yield from p.press("Up")
    yield from p.press("Right")
    held = p.expect("restore", {0x13C9: (3, 1), 0x03C4: (1, 1), 0x05FB: (1, 1), 0x03C6: (1, 1), 0x03C7: (1, 1), 0x0200: (0x5100, 2), 0x0202: (0x0114, 2)})
    yield from p.press("A")
    held()


def buttons(p):
    yield from p.open_menu()
    yield from p.page("settings")
    yield from p.press("Down Down")
    p.check("line of the button confirm", p.w[MENU + STATE] == 0x25, "%02X" % p.w[MENU + STATE])
    a, x = word(p.w, CONFIRM), word(p.w, MENU_BUTTON)
    held = p.expect("the button of the menu becomes confirm, and the other way round", {CONFIRM: (x, 2), MENU_BUTTON: (a, 2)})
    yield from p.press("X")
    held()
    yield from p.press("Up Up")
    held = p.expect("the new button confirms \"OK\"", {})
    yield from p.press("X")
    held()
    p.check("back on the main page", p.w[MENU + STATE] < 8, "%02X" % p.w[MENU + STATE])


def order(p):
    yield from p.open_menu()
    start = [word(p.w, 0x064F + 2 * i) for i in range(4)]
    yield from p.page("order")
    p.check("opens state 36", p.w[MENU + STATE] == 0x36, "%02X" % p.w[MENU + STATE])
    yield from p.press("Down")
    who = p.w[MENU + 0x35]
    yield from p.press("A")
    p.check("picked up", p.w[MENU + STATE] == 0x20, "%02X" % p.w[MENU + STATE])
    free = min((a, b) for a, b in ((start[who] + 2 * k, k) for k in range(1, 5)))
    way = "Right" if start[who] + 8 <= 0xE0 and all(abs(start[who] + 8 - s) > 16 for i, s in enumerate(start) if i != who) else "Left"
    del free
    held = p.expect("four steps %s: x %d" % (way.lower(), start[who] + (8 if way == "Right" else -8)), {0x064F + 2 * who: (start[who] + (8 if way == "Right" else -8), 2)})
    for _i in range(4):
        yield way
    yield from p.wait(6)
    yield from p.press("A")
    held()
    yield from p.press("Up Right")
    held = p.expect("restore: all as they stood", {0x064F + 2 * i: (v, 2) for i, v in enumerate(start)})
    yield from p.press("A")
    yield from p.wait(60)
    held()


def strategy(p):
    yield from p.open_menu()
    for q in (1, 2, 3):
        p.member(q, strategy=0)
    yield from p.page("strategy")
    p.check("opens state 2C", p.w[MENU + STATE] == 0x2C, "%02X" % p.w[MENU + STATE])
    held = p.expect("member 1: the third order, with confirm", {}, [(1, {"strategy": 2})])
    yield from p.press("A Down Down A")
    held()
    held = p.expect("member 2: the last order, up from the first, with cancel, which keeps it", {}, [(2, {"strategy": 3})])
    yield from p.press("Down A Up B")
    held()


def arts(p):
    yield from p.open_menu()
    flags = p.rules.rom[0x26AA6:0x26AA6 + 37]
    known = [i for i in range(37) if p.w[KNOWN_ARTS + i] & 1]
    near = [i for i in known if flags[i] & 1]
    yield from p.page("skills", 0)
    yield from p.press("Down A")
    p.check("list of the arts for near", p.w[MENU + STATE] == 0x44, "%02X" % p.w[MENU + STATE])
    listed = list(p.w[0x924C:0x924C + p.w[0x924B]])
    p.check("holds those with bit 0 of Menu_ArtFlags", [n & 0x3F for n in listed] in (near, [n + 1 for n in near]), "%d arts" % len(listed))
    yield from p.press("B")


def save(p):
    """Writes slot 2 and holds the file against the cells; the state of the file goes to `load`."""
    from snesdis.emu import mesen
    yield from p.action({"warp": "0400", "at": [0x45, 0x6F]})
    yield from p.open_menu()
    for a, v, n in ((GOLD, 123456, 3), (0x13C9, 5, 1), (0x05FB, 2, 1), (0x03C4, 0, 1), (0x0200, 0x1234, 2), (FOOD[0], 77, 2), (FOOD[2], 12345, 2), (BATTLE_RATE, 1, 1), (RATE_STEPS, 321, 2)):
        p.poke(a, v, n)
    p.member(2, strategy=3, hp=55)
    p.member(0, artPlaces=0x0007000600050004)
    yield from p.page("save")
    yield from p.until(lambda: p.w[MENU + STATE] == 0x30, "slots")
    while p.w[MENU + 0x35] != 1:
        yield from p.press("Right")
    held = p.expect("saving changes nothing in the game", {})
    before = p.w
    yield from p.press("A")
    yield from p.wait(30)
    held()
    data = bytes(p.m.mem(mesen.MEM_SRAM))
    slot, rom = data[saveslot.part(1)], saveslot.rom()
    p.check("slot 2 has a right checksum", saveslot.valid(slot, rom), "%d bytes" % (slot[6] | slot[7] << 8))
    p.check("slots 1 and 3 are empty", not any(saveslot.valid(data[saveslot.part(n)], rom) for n in (0, 2)))
    layout, _size = saveslot.bits(rom)
    have, known = saveslot.cells(slot, layout)
    clock = {0xE2, 0xE3, 0xE4, 0xE5}
    wrong = [a for a in have if a not in clock and have[a] != before[a] & known[a] and a not in (0x2C, 0x2D, 0x2E, 0x2F)]
    p.check("every cell of the file is the cell of the game", not wrong, "%d cells%s" % (len(have), "" if not wrong else ", wrong: " + " ".join("%04X" % a for a in wrong[:8])))
    with open(os.path.join(p.home, "saved.srm"), "wb") as f:
        f.write(data)
    yield from p.press("A")
    p.check("a slot that is taken asks first", p.w[MENU + STATE] == 0x32, "%02X" % p.w[MENU + STATE])
    yield from p.press("Down A")
    p.check("\"no\" leaves the file as it is", bytes(p.m.mem(mesen.MEM_SRAM))[saveslot.part(1)][:-1] == slot[:-1])


def load(p):
    """From power-on with the file of `save`: slot 2 is loaded."""
    from snesdis.emu.game import GAME
    with open(p.sram, "rb") as f:
        slot = f.read()[saveslot.part(1)]
    layout, _size = saveslot.bits(saveslot.rom())
    have, known = saveslot.cells(slot, layout)
    yield from p.wait(260)
    for k in ("Start", "Start"):
        for _i in range(4):
            yield k
        yield from p.wait(220 if k == "Start" else 60)
    for _i in range(10):
        if p.w[MENU] == 9 and p.w[MENU + STATE] == 0x31:
            break
        for _j in range(4):
            yield "A"
        yield from p.wait(90)
    p.check("page load: state 31", p.w[MENU + STATE] == 0x31, "%02X" % p.w[MENU + STATE])
    yield from p.settle()
    for _i in range(3):
        if p.w[MENU + 0x35] != 1:
            yield from p.press("Right")
    p.check("slot 2 is under the cursor", p.w[MENU + 0x35] == 1, p.w[MENU + 0x35])
    yield from p.press("A")
    p.check("asks: state 33", p.w[MENU + STATE] == 0x33, "%02X" % p.w[MENU + STATE])
    for _i in range(3):
        yield "A"
    best_, wrong = None, []
    for _i in range(400):
        wrong = [a for a in have if p.w[a] & known[a] != have[a]]
        best_ = wrong if best_ is None or len(wrong) < len(best_) else best_
        if not wrong or GAME.ready(p.w):
            break
        yield ""
    p.check("every cell of the slot is back", not best_, "%d cells%s" % (len(have), "" if not best_ else ", wrong: " + " ".join("%04X" % a for a in best_[:8])))
    yield from p.until(lambda: GAME.ready(p.w), "control after loading", 2500)
    p.check("money, speed, target, notice, colour, food, rate", [value(p.w, GOLD, 3), p.w[0x13C9], p.w[0x05FB], p.w[0x03C4], word(p.w, 0x0200), word(p.w, FOOD[0]), word(p.w, FOOD[2]), p.w[BATTLE_RATE], word(p.w, RATE_STEPS)] == [123456, 5, 2, 0, 0x1234, 77, 12345, 1, 321])
    p.check("strategy and HP of member 2", (p.get(2, "strategy"), p.get(2, "hp")) == (3, 55))
    places = [word(p.w, MEMBERS + 0xC9 + 2 * i) for i in range(4)]
    p.check("a fault: of the four places in the lists of the arts only the first is saved, three times over", places == [4, 0, 0, 0], places)


def change(p):
    """Thing $EF: another thing for a thing, by the byte `becomes` of the record."""
    yield from p.open_menu()
    r = p.rules.rom
    for n in (0x3D, 0xF2, 0x20):
        to = r[THINGS + THING * (n - 1) + 0x20]
        yield from p.main()
        p.set_bag([(0xEF, 2), (n, 2)])
        p.poke(ITEMS_TOP, 0)
        yield from p.page("items")
        yield from p.press("A")
        held = p.expect("EF on %X gives %X" % (n, to), p.recent([to]), bag={0xEF: 1, n: 1, to: 1})
        yield from p.press("Right A")
        yield from p.wait(30)
        held()


def faults(p):
    """Faults of the original (docs/menu.md): each shows as the page says."""
    yield from p.open_menu()
    base = {"hp": 100, "hpMax": 900, "tp": 7, "tpMax": 95}
    for q in range(4):
        p.member(q, ailments=0)
    yield from use(p, 0x66, 1, {**base, "ailments": STONE}, {"hp": 900}, "on a stone: all HP, the thing is gone, the stone stays")
    p.check("still a stone", p.get(1, "ailments") == STONE, p.get(1, "ailments"))
    p.member(1, ailments=0)
    # the strategy keeps what cancel should have thrown away
    yield from p.main()
    p.member(1, strategy=0)
    yield from p.page("strategy")
    held = p.expect("strategy: cancel keeps the changed order", {}, [(1, {"strategy": 1})])
    yield from p.press("A Down B")
    held()
    # food that does not fit in is lost without a word
    yield from p.main()
    dish = next(n for n in range(0x100, 0x130) if p.rules.thing(n)["food"])
    p.set_bag([(dish, 1)])
    p.poke(KEY_ITEMS + 1, p.w[KEY_ITEMS + 1] & ~0x0E | 2)
    p.poke(FOOD[0], 199, 2)
    p.poke(ITEMS_TOP, 0)
    yield from p.page("items")
    held = p.expect("food %d into a bag with room for 1: gone" % p.rules.thing(dish)["food"], {FOOD[0]: (200, 2)}, bag={})
    yield from p.press("A A")
    held()
    # two lamps lit: each part of a colour is made from the full colour, so only the last one shows (C6:EA92)
    yield from p.main()
    p.poke(0x139D, word(p.w, 0x139D) | 0x200, 2)
    p.poke(0x14B1, 0x2008, 2)
    p.m.write(0x7E139E, p.w[0x139E])
    for _i in range(3):
        yield "B"
    yield from p.until(lambda: p.w[0x2000] != 9, "map", 400)
    yield from p.until(lambda: not p.w[FADE], "light", 400)
    yield from p.wait(20)
    full, shown = ([word(p.w, a + 2 * i) for i in range(16, 128)] for a in (0x1CD00, 0x1CB00))
    red = [c & 0x7FE0 | min(31, (c & 31) + 8) for c in full]
    p.check("blue and red lamp: only red is lighter", shown == red, "%d of 112 colours" % sum(a == b for a, b in zip(shown, red)))


def inn(p):
    """Scene 18 of the scripts, everybody rests, and scene 17, the same with the night"""
    from snesdis.emu.game import GAME
    from tools.game.emu import raw
    for scene in (18, 17):
        yield from p.until(lambda: GAME.ready(p.w), "control")
        for q in range(4):
            p.member(q, hp=1 + q, tp=0, ailments=(POISON, STONE, PARALYSED, DEAD)[q], hpMax=500 + q, tpMax=60 + q)
        gold = value(p.w, GOLD, 3)
        p.poke(0x14C1, 0, 2)
        GAME.start(p.m, GAME.compile_action({"script": (b"\x0F" + raw(scene)).hex()}))
        yield ""
        yield from p.until(lambda: p.get(3, "hp") == 503, "the rest", 300)
        p.check("scene %d: all HP and TP, no ailments, no money" % scene, [(p.get(q, "hp"), p.get(q, "tp"), p.get(q, "ailments") & 15) for q in range(4)] == [(500 + q, 60 + q, 0) for q in range(4)] and value(p.w, GOLD, 3) == gold)
        if scene == 18:
            yield from p.wait(30)


def shown(p):
    """What the pages show, for `mod`: written to shown.json"""
    from snesdis.emu.game import GAME
    out = {}
    yield from p.open_menu()
    for name in MAIN:
        if name in ("skills", "save"):
            yield from p.line(name)
            out["cursor " + name] = [p.w[MENU + 0x39], p.w[MENU + 0x3A]]
    out["main"] = p.w[0x5180:0x6180].hex()
    yield from p.snap("main")
    # status, confirm: the name entry; "done": the question
    yield from p.page("status", 0)
    yield from p.press("A")
    yield from p.until(lambda: p.w[MENU + PAGE] == 8, "name entry")
    yield from p.settle(12)
    for _i in range(3):
        if p.w[MENU + STATE] != 0x39:
            yield from p.press("Down" if p.w[MENU + STATE] == 0x38 else "Right" if p.w[MENU + STATE] == 0x3A else "B")
    yield from p.press("A")
    yield from p.wait(10)
    tiles = [word(p.w, 0x4180 + i) for i in range(0, 0x800, 2)]
    corner = [i for i in range(0x400 - 178) if (tiles[i], tiles[i + 17], tiles[i + 160], tiles[i + 177]) == (0x25F4, 0x25F6, 0x25FA, 0x25FC)]
    out["ask"] = [tiles[c + 32 * y:c + 32 * y + 18] for c in corner[:1] for y in range(6)]
    yield from p.snap("ask")
    yield from p.main()
    for _i in range(3):
        yield "B"
    yield from p.until(lambda: p.w[MENU] != 9 and GAME.ready(p.w), "map")
    p.set_bag([(0x12F, 1)])
    p.poke(TOWN, 0)
    p.poke(GOLD, 0, 3)
    yield from shop_open(p, 0)
    yield from p.press("Right A Right A A")
    yield from p.wait(10)
    out["sold for"] = value(p.w, GOLD, 3)
    with open(os.path.join(p.home, "shown.json"), "w", encoding="utf-8") as f:
        json.dump(out, f)


SCENES = {f.__name__: f for f in (things, food, change, spells, equip, best, buy, sell, prices, inn, settings, buttons, order, strategy, arts, save, load, faults, shown)}


# ---- running them

def start_state(rom, home):
    """The party of emu.py on its map, played there by inputs/start.inp"""
    from snesdis.emu import inputs as inp
    from snesdis.emu import jobs, mesen
    from snesdis.emu.game import GAME
    from tools.game.emu import PARTY
    path = os.path.join(home, "start.mss")
    shutil.rmtree(os.path.join(home, "start"), ignore_errors=True)
    os.makedirs(os.path.join(home, "start"))
    m = mesen.Mesen(os.path.join(home, "start"))
    try:
        m.load(os.path.abspath(rom))
        jobs.use_rom(os.path.abspath(rom))
        source = inp.InputSource.from_file(os.path.join(ROOT, "inputs", "start.inp"))
        m.run(lambda m_, f: m_.set_input(inp.mask_to_names(source.next(None)[0] or 0)), source.total_frames())
        GAME.new_run({})
        GAME.start(m, GAME.compile_action(PARTY))
        m.run(lambda m_, f: m_.set_input([]) or (GAME.advance(m_, m_.wram()) and False) or f > 30 and GAME.ready(m_.wram()) and not GAME.stages, 3000)
        m.save_state(path)
    finally:
        m.close()
    return path


def one(scene, rom, home, state):
    sram = os.path.join(home, "save", "saved.srm") if scene == "load" else None
    p = Play(rom, os.path.join(home, scene), SCENES[scene], state=None if scene == "load" else state, sram=sram)
    try:
        p.run()
    except Exception as e:                      # noqa: BLE001  the other checks of the scene are still worth reading
        p.check("the scene ends", False, "%s: %s" % (type(e).__name__, e))
    print("%s: %d right, %d wrong" % (scene, p.good, p.bad))
    return int(bool(p.bad))


def play(names, rom, home):
    os.makedirs(home, exist_ok=True)
    names = names or [n for n in SCENES if n != "shown"]
    if "load" in names and "save" not in names:
        names = ["save"] + names
    me = os.path.abspath(__file__)

    def go(*args):
        r = subprocess.run([sys.executable, me, *args, "--rom", rom, "--build-dir", home], cwd=ROOT, capture_output=True, text=True)
        return r.returncode, (r.stdout + (r.stderr[-1500:] if r.returncode and not r.stdout else ""))
    code, text = go("start")
    if code:
        raise SystemExit("menuplay: no start\n" + text)
    good = bad = 0
    with cf.ThreadPoolExecutor(WORKERS) as pool:
        for part in ([n for n in names if n != "load"], [n for n in names if n == "load"]):
            for name, (code, text) in zip(part, pool.map(lambda n: go("one", n), part)):
                with open(os.path.join(home, name + ".log"), "w", encoding="utf-8") as f:
                    f.write(text)
                lines = text.splitlines()
                good, bad = good + sum(ln.startswith("ok  ") for ln in lines), bad + sum(ln.startswith("BAD ") for ln in lines) + (code != 0 and not any(ln.startswith("BAD ") for ln in lines))
                print("\n".join(ln for ln in lines if not ln.startswith("ok  ")))
    print("menuplay: %d of %d checks right, %d scenes" % (good, good + bad, len(names)))
    return int(bool(bad))


def mod(home):
    """The changes of tools/formats/menu/menutest.py in the running game"""
    import menutest
    menutest.make(os.path.join(home, "mod"))
    me, got = os.path.abspath(__file__), []
    roms = [("original", os.path.join(ROOT, "baserom.sfc")), ("changed", os.path.join(home, "mod", "phantasia.sfc"))]

    def go(which):
        name, rom = which
        for args in (("start",), ("one", "shown")):
            r = subprocess.run([sys.executable, me, *args, "--rom", rom, "--build-dir", os.path.join(home, name)], cwd=ROOT, capture_output=True, text=True)
            if r.returncode:
                raise SystemExit("menuplay mod: %s\n%s" % (name, (r.stdout + r.stderr)[-1500:]))
        with open(os.path.join(home, name, "shown", "shown.json"), encoding="utf-8") as f:
            return json.load(f)
    with cf.ThreadPoolExecutor(2) as pool:
        got = list(pool.map(go, roms))
    old, new = got
    bad = 0

    def check(name, right, text):
        nonlocal bad
        bad += not right
        print("%s %s: %s" % ("ok  " if right else "BAD ", name, text))
    check("places.toml, cursor of the first line", (old["cursor skills"], new["cursor skills"]) == ([8, 14], [9, 15]), "%s, then %s" % (old["cursor skills"], new["cursor skills"]))
    check("the line nobody changed", old["cursor save"] == new["cursor save"], new["cursor save"])
    a, b = (bytes.fromhex(g["main"]) for g in got)
    differ = [i for i in range(0, 0x1000, 2) if a[i:i + 2] != b[i:i + 2]]
    word_ = [a[64 * 2 + 2 * x:64 * 2 + 2 * x + 2] for x in range(10, 13)]
    check("texts.toml, a word from 10, 2 to 11, 3", [b[64 * 3 + 2 * x:64 * 3 + 2 * x + 2] for x in range(11, 14)] == word_ and {i // 64 for i in differ} <= {1, 2, 3}, "%d tiles differ, rows %s" % (len(differ), sorted({i // 64 for i in differ})))
    want = [row[:] for row in old["ask"]]
    want[0][1] = 0x2540
    check("windows.toml, a tile of the frame of the question behind the name", new["ask"] == want and old["ask"][0][1] == 0x25F5, "%04X, then %04X" % (old["ask"][0][1], new["ask"][0][1]))
    check("towns.toml, the first price of the first town 777", (old["sold for"], new["sold for"]) == (32500, 388), "sold for %d, then %d" % (old["sold for"], new["sold for"]))
    print("menuplay mod: %d wrong; pictures in %s" % (bad, os.path.relpath(home, ROOT).replace("\\", "/")))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="*", default=["play"])
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "menuplay"))
    a = ap.parse_args()
    what, home = a.what, os.path.abspath(a.build_dir)
    if what[0] == "start":
        start_state(a.rom, home)
        return 0
    if what[0] == "one":
        return one(what[1], a.rom, home, os.path.join(home, "start.mss"))
    if what[0] == "mod":
        return mod(home)
    names = what[1:] if what[0] == "play" else what
    if any(n not in SCENES for n in names):
        ap.error("scenes: " + ", ".join(SCENES))
    return play(names, a.rom, home)


if __name__ == "__main__":
    sys.exit(main())
