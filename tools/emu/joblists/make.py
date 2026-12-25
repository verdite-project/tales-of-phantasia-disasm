"""make.py -- writes the job lists of this directory from the tables of the ROM and from the rules below.

    python tools/emu/joblists/make.py

story            the input scripts, from power-on, from `control` and from `world`
saved            inputs/load.inp with the example save (tools/game/saveslot.py example build/example.srm)
maps_a, _b, _c   each map, entered at a square where a script of the game puts the party, then the input profile `visit`; the world maps at every third such square
events_a, _b     the scripts of persons and floors, as many of each file as it takes to have all its kinds of commands
groups_a to _c   each group of monsters
skills           each skill in a battle
things_a, _b     each thing used or put on in the menu
shops            each window that a script opens: bought, sold
menu             each entry of the menu, three ways
scenes           each scene written in code (scenes.py)
flight           inputs/flight.inp on the first world map
"""
import json
import os

import gamedata
import scenes
from tools.game import emu

HERE = os.path.dirname(os.path.abspath(__file__))
STATES = "build/cmp/states/base/"
RUNS = {"runs": True}
NO_BREAK = {"not_exec": "40:F002"}      # from power-on Reset runs, so only the other end of a run that went wild is asked
GROUNDS = 0x2C                       # backgrounds of battles
# battles where nobody loses life in the first 1000 frames
SLOW = {0x77, 0xA7, 0xB7, 0xE2, 0xE4, 0xEC, 0xF0, 0xF1, 0xF8, 0x107, 0x10F, 0x110, 0x117, 0x119, 0x127, 0x128, 0x133, 0x134, 0x13A, 0x13F, 0x141, 0x156,
        0x158, 0x159, 0x15A, 0x15D}
THINGS = 0x140                       # numbers of things
# things the menu does not take away: not identified, for a battle, to trade, used again and again, or worn by the member already who can wear them
IDLE = {*range(0xE, 0x24), *range(0x25, 0x2E), 0x2F, 0x30, *range(0x32, 0x3D), 0x44, 0x4E, 0x5E, 0x62, 0x67, 0x8F, 0xA3, 0xAD, 0xC6, 0xD9, *range(0xEA, 0xED),
        *range(0xEE, 0xF2), 0x10E, *range(0x110, 0x113), *range(0x12B, 0x139), 0x13D, 0x13E}
BOWS = range(0x90, 0x9B)             # for member 4
CURES = {0x22: 1, 0x27: 1, 0x2F: 2}  # state of a member (+$1B, 5 bits) these skills are for


def job(i, action, frames, require, state="party", **more):
    d = {"id": i, "state": STATES + state + ".mss"}
    if action:
        d["action"] = action
    d.update({"frames": frames, "set": "forced"}, **more)
    d["require"] = require + [RUNS]
    return d


def entries(maps):
    """{map: [(x, y, face)]}: where commands 24 and 26 of the scripts put the party"""
    out = {}
    for m in range(maps.count):
        maps.script(m)
    for s in maps.scripts.values():
        for c, o in s.at.values():
            if c == 0x24 and all(isinstance(v, int) for v in o):
                out.setdefault(o[0], []).append((o[2], o[3], o[4]))
            elif c == 0x26 and all(isinstance(v, int) for v in o):
                out.setdefault(o[0], []).append((o[2], o[3], o[1]))
    return {m: sorted(set(v)) for m, v in out.items()}


# maps where a scene of the story begins at once: no control in the time of the job (looked at: 5B, 74, B9)
SCENE = {0xD, 0x16, 0x18, 0x1A, 0x1D, 0x26, 0x2D, 0x36, 0x48, 0x49, 0x4D, 0x5A, 0x5B, 0x6A, 0x6B, 0x6C, 0x74, 0x80, 0x83, 0x85, 0x87, 0x88, 0xA6, 0xA7, 0xAD, 0xAE, 0xB9,
         0xBA, 0xEA, 0xEB, 0x155, 0x164, 0x1F2, 0x1F4, 0x1F5, 0x1F6}
# squares of the world maps where the party cannot walk: the sea, mountains, or at once into a village
SEA = {(0x400, 0x2E, 0x96), (0x400, 0x38, 0xA1), (0x401, 0xC, 0x4A), (0x401, 0x2E, 0x96), (0x401, 0x91, 0xB2), (0x401, 0xB4, 0xF0), (0x402, 0x51, 0xF8)}
# In 010F the hero sits, his direction (+$14) is $12, and A stops the game: C6:DC16 takes a jump from a table of four. The profile must walk first there; from 0114 no button is pressed.
SEEDS = {0x110: 1, 0x119: 1}


def story_jobs():
    """The input scripts: from power-on, from the first moment of control, and from the first world map on"""
    for name, state, frames, require in (
            ("start", None, 9090, [{"control": "0004"}]), ("menu", "control", 2660, [{"menu": True}, {"control": "0004"}]), ("walk", "control", 1560, [{"control": "0400"}, {"moved": 4}]),
            ("battle", "world", 3020, [{"group": "4"}, {"struck": 1}, {"won": True}]), ("save", "world", 730, [{"exec": "C0:E53B"}, {"menu": True}])):
        d = {"id": "input_" + name, "inputs": "inputs/%s.inp" % name}
        if state:
            d["state"] = STATES + state + ".mss"
        yield {**d, "frames": frames, "set": "legit", "require": require + [RUNS if state else NO_BREAK]}


def saved_jobs():
    yield {"id": "input_load", "inputs": "inputs/load.inp", "sram": "build/example.srm", "frames": 1060, "set": "legit", "require": [{"control": "0400"}, {"level": [2, 40]}, NO_BREAK]}


def flight_jobs():
    """The world map in mode 7 as seen from the air: World_RunTakeOff, World_Fly, World_BuildFlightTables, World_RunLanding"""
    yield {"id": "flight", "state": STATES + "world.mss", "inputs": "inputs/flight.inp", "action": {"poke": {"7E1595": "04"}}, "frames": 2000, "set": "forced",
           "require": [{"exec": ["CA:88DE", "CA:8C3C", "CA:9265", "CA:8A1C"]}, RUNS]}


def map_jobs(maps):
    e = entries(maps)
    for m in range(maps.count):
        x, y, face = e.get(m, [(12, 12, 2)])[0]
        if m == 0x114:
            yield job("map_%04X" % m, {"warp": "%04X" % m, "at": [x, y], "face": face & 3}, 300, [{"map": "%04X" % m}, {"control": "%04X" % m}])
            continue
        yield job("map_%04X" % m, {"warp": "%04X" % m, "at": [x, y], "face": face & 3}, 700, [{"map": "%04X" % m}] + [{"control": "%04X" % m}] * (m not in SCENE),
                  profile="visit", seed=SEEDS.get(m, m), input_after=60)
    for m in (0x400, 0x401, 0x402):
        there = sorted({p[:2] for p in e[m]} - {(0, 0)})
        for x, y in there[::3]:
            yield job("map_%04X_%02X%02X" % (m, x, y), {"warp": "%04X" % m, "at": [x, y]}, 700, [{"map": "%04X" % m}] + [{"moved": 3}] * ((m, x, y) not in SEA),
                      profile="visit", seed=x, input_after=60)


def group_jobs(rom, maps):
    """The background: where a script of the game has this group, its own, else one after the other"""
    d = rom.unpack(emu.GROUPS)
    own = {o[0]: o[1] for s in maps.scripts.values() for c, o in s.at.values() if c == 0x15 and all(isinstance(v, int) for v in o)}
    for g in range((d[0] | d[1] << 8) // 2):
        yield job("group_%03X" % g, {"battle": "%X" % g, "ground": "%X" % own.get(g, g % GROUNDS)}, 2400 if g in SLOW else 1000, [{"group": "%X" % g}, {"struck": 1}],
                  profile="fight", seed=g, input_after=30)


# skill: the sample that is sent to the sound CPU with it and with no other skill (docs/formats/sound.md, streams)
VOICES = {0x00: 0xA1, 0x0E: 0xA7, 0x69: 0x64, 0x6F: 0x72, 0x7C: 0x7D, 0x80: 0x82, 0x83: 0x84, 0x84: 0x83, 0x86: 0x85, 0x87: 0x88}


def skill_jobs():
    for who, first, end in emu.SKILLS:
        for n in range(first, end):
            a = {"skills": ["%X" % n], "battle": "42"}
            if who == 1:
                a["poke"] = {"7E0728": ("%02X" % (n - 0x63)) * 4}
            if n in CURES:                                          # C1:55C6: only for a member with one of these bits
                a["poke"] = {"%X" % (0x7E0000 + emu.MEMBERS + 0x1B): "%02X" % CURES[n]}
            yield job("skill_%02X" % n, a, 900, [{"does": "%X" % n}] + [{"voice": "%X" % v} for k, v in VOICES.items() if k == n], state="bare", profile="cast", profile_opt={"skill": "%X" % n})


def event_jobs(maps):
    """The scripts of persons and floors: of each file of scripts as many as it takes to have all its kinds of commands, and the numbers of texts, pictures and sounds
    do not count. The map is one that has this file."""
    e = entries(maps)
    where = {}
    for m in sorted(range(maps.count), key=lambda m: (m in SCENE, m not in e, m)):
        where.setdefault(maps.script_of[m], m)
    for number, m in sorted(where.items()):
        if m in SCENE:                  # file 03: its scene never gives control
            continue
        s = maps.script(m)
        kinds = {}
        for k, n, p in s.entries:
            kinds[k, n] = s.kinds(p)
        left = set().union(*kinds.values()) if kinds else set()
        while left:
            k = max(sorted(kinds), key=lambda k: len(kinds[k] & left))
            if not kinds[k] & left:
                break
            left -= kinds[k]
            x, y, face = e.get(m, [(12, 12, 2)])[0]
            yield job("event_%02X_%d_%02X" % (number, *k), {"warp": "%04X" % m, "at": [x, y], "face": face & 3, "event": [k[0], "%02X" % k[1]]}, 1000,
                      [{"map": "%04X" % m}, {"event": [k[0], "%02X" % k[1]]}], profile="visit", seed=k[1], input_after=60)


def shop_jobs(maps):
    """Each window of command 43 as a script opens it; a thing is bought and one is sold"""
    for page, n in sorted({tuple(o) for s in maps.scripts.values() for c, o in s.at.values() if c == 0x43}, key=lambda o: o[1]):
        yield job("shop_%02X" % n, {"shop": [page, n]}, 760, [{"shop": [page, n]}, {"control": True}], profile="keys", input_after=60,
                  profile_opt={"keys": "A Right Right Down Right Y A A B Right A Down Right A A B B B B", "gap": 26, "stop": True})


def thing_jobs():
    """Each thing is used or put on in the menu, by members with 1 of life and of skill points"""
    def low(members):
        return {"%X" % (0x7E0000 + emu.MEMBERS + 0x100 * i + a): "0100" for i in range(members) for a in (0x3F, 0x45)}
    for n in range(1, THINGS):
        a = {"poke": low(1), "party": [1, 4]} if n in BOWS else {"poke": low(4)}
        yield job("thing_%03X" % n, {**a, "bag": {"%X" % n: 5}}, 640, [{"has": "%X" % n}] if n in IDLE else [{"used": "%X" % n}], state="control" if n in BOWS else "bare",
                  profile="use", profile_opt={"thing": "%X" % n})


MENU = (("skills", ""), ("things", "Right"), ("order", "Right Right"), ("config", "Right Right Right"), ("wear", "Down"), ("tactics", "Down Right"), ("status", "Down Right Right"),
        ("save", "Down Right Right Right"))


def menu_jobs():
    for name, keys in MENU:
        for k, rest in enumerate(("A A Down A Down A B B B B", "A Right A Right A A Y L R B B B B", "A Down Down A X Up A Select A Left A B B B B")):
            yield job("menu_%s_%d" % (name, k), {"warp": "0401", "at": [0x43, 0xB4]} if name == "save" else None, 900, [{"menu": True}], profile="keys", input_after=200 if name == "save" else 0,
                      profile_opt={"keys": "X %s %s" % (keys, rest), "gap": 34})


def write(name, jobs):
    with open(os.path.join(HERE, name + ".jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for j in jobs:
            f.write(json.dumps(j) + "\n")


def parts(name, jobs, n):
    jobs = list(jobs)
    k = -(-len(jobs) // n)
    for i in range(n):
        write(name + "_" + "abcdefgh"[i], jobs[i * k:(i + 1) * k])


def main():
    rom = gamedata.Rom()
    maps = gamedata.Maps(rom)
    write("story", story_jobs())
    write("saved", saved_jobs())
    parts("maps", map_jobs(maps), 3)
    parts("groups", group_jobs(rom, maps), 3)
    write("skills", skill_jobs())
    write("shops", shop_jobs(maps))
    parts("events", event_jobs(maps), 2)
    parts("things", thing_jobs(), 2)
    write("menu", menu_jobs())
    write("flight", flight_jobs())
    write("scenes", scenes.jobs(job, rom.d, entries(maps)))


if __name__ == "__main__":
    main()
