"""Plays battles and holds the numbers the game reckons against the formulas of docs/battle.md.

    python tools/game/fightlog.py check [--rom ROM] [--only NAME]         the runs of CHECKS: every number, and how many of each kind
    python tools/game/fightlog.py mod [--build-dir build/fightmod]        a game with other numbers in its tables, built with --mod: what they must
                                                                          lead to is reckoned first, then both ROMs play the same battle
    python tools/game/fightlog.py spells                                  what each spell of the members does at two levels (ten minutes)
    python tools/game/fightlog.py show '{"battle": "A"}' [--frames N] [--state STATE]       one battle, a line for each thing reckoned

The plug-in for the emulator (tools/game/emu.py, game.toml) starts the battles and plays them; without it this script does nothing. A
script in the emulator writes down what the rules have in their hands at their beginning, each random number they draw, and what they
leave. The same numbers are then reckoned here from the formulas alone.
"""
import argparse
import collections
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

LUA = r"""
local out = assert(io.open(OUT_PATH, "w"))
local mem = emu.memType.snesMemory
local function b(a) return emu.read(a, mem) end
local function w(a) return b(a) + 256 * b(a + 1) end
local frame, open = 0, {}
local function on(pc, fn)
  emu.addMemoryCallback(function() fn(emu.getState()) end, emu.callbackType.exec, pc, pc, emu.cpuType.snes, mem)
end
local function text(t)
  local v = {}
  for k, x in pairs(t) do v[#v + 1] = k .. "=" .. x end
  table.sort(v)
  return table.concat(v, " ")
end
-- the bytes of a record as one hexadecimal number
local function record(a)
  local v = {}
  for i = 0, 255 do v[#v + 1] = string.format("%02X", b(0x7E0000 + a + i)) end
  return table.concat(v)
end
local function enter(pc, name, get) on(pc, function(s) open[#open + 1] = {name = name, get = get(s), draws = {}, frame = frame} end) end
local function leave(pc, name, get)
  on(pc, function(s)
    local o = open[#open]
    if not o or o.name ~= name then return end
    open[#open] = nil
    out:write(string.format("%s frame=%d draws=%s %s | %s\n", name, o.frame, table.concat(o.draws, ","), text(o.get), text(get(s))))
  end)
end
on(0xC3E7B6, function(s) for _, o in ipairs(open) do o.draws[#o.draws + 1] = s["cpu.a"] end end)
local function rule(name, first, get, ends)
  enter(first, name, get)
  for pc, fn in pairs(ends) do leave(pc, name, fn) end
end
local function says(v) return function() return {result = v} end end
local function cell(a) return function() return {result = w(a)} end end
local X = function(s) return s["cpu.x"] end
-- with FORCE each blow gets elements by chance, and its target something against them, before the rule begins
if FORCE then
  math.randomseed(1)
  for _, pc in ipairs({0xC1C160, 0xC1C248, 0xC1C329, 0xC1C3FE}) do
    on(pc, function(s)
      emu.write(2, math.random(1, 255), mem)
      emu.write(3, math.random(0, 1), mem)
      for n = 0, 8 do emu.write(0x7E0032 + s["cpu.x"] + n, math.random(0, 5), mem) end
    end)
  end
end
local function blow(s) return {value = w(0), elements = w(2), factor = w(4), who = X(s), target = record(X(s))} end
rule("damage", 0xC1C160, blow, {[0xC1C247] = cell(0)})
rule("damage_member", 0xC1C248, blow, {[0xC1C328] = cell(0)})
rule("spell", 0xC1C329, blow, {[0xC1C3FD] = cell(0)})
rule("spell_member", 0xC1C3FE, blow, {[0xC1C4D7] = cell(0)})
rule("hit", 0xC1DA5A, function(s) return {place = w(2), by = record(s["cpu.y"]), target = record(X(s))} end, {[0xC1DAAD] = says(1), [0xC1DAB0] = says(0)})
rule("guard", 0xC1DAB1, function(s) return {place = w(2), by = record(s["cpu.y"]), target = record(X(s))} end, {[0xC1DB36] = says(1), [0xC1DB39] = says(0)})
rule("critical", 0xC13C36, function(s) return {luck = b(0x7E0031 + s["cpu.y"]), factor = b(0x22)} end, {[0xC13C5E] = function() return {result = b(0x22)} end})
rule("death", 0xCA737D, function(s) return {chance = b(0), who = X(s), target = record(X(s))} end, {[0xCA73A8] = says(1), [0xCA73AB] = says(0)})
rule("state", 0xCA73AC, function(s) return {chance = b(0), who = X(s), target = record(X(s))} end, {[0xCA73CC] = says(1), [0xCA73CF] = says(0)})
local function cost(kind) return function(s) return {kind = kind, number = s["cpu.a"] % 256, by = record(s["cpu.y"])} end end
rule("tp", 0xC1E06E, cost(0), {[0xC1E093] = cell(0)})
rule("tp", 0xC1E0A2, function(s) return {kind = 1, number = s["cpu.a"] % 256, by = record(0x6A91)} end, {})
local function life(s) return {result = w(0x7E003F + X(s))} end
rule("life", 0xC13D7B, function(s) return {loss = w(2), who = X(s), target = record(X(s))} end, {[0xC13D95] = life, [0xC13DAB] = life, [0xC13DB7] = life})
on(0xC1A853, function() if w(2) >= 0x8000 then out:write("healed | result=" .. (65536 - w(2)) .. "\n") end end)
-- a thing is used, and the TP that come back; how long an escape takes; who comes back to life; states that are kept away
on(0xC1A9F0, function() if w(2) >= 0x8000 then out:write("got_tp | result=" .. (65536 - w(2)) .. "\n") end end)
on(0xC1E221, function(s) out:write("use | use=" .. s["cpu.a"] % 256 .. " target=" .. record(w(0x7E08CF)) .. "\n") end)
rule("flee_needed", 0xC8019B, function()
  local l, m = {}, {}
  for n = 0, 7 do if b(0x7E816A + 256 * n) ~= 0 then l[#l + 1] = b(0x7E81B0 + 256 * n) end end
  for n = 0, 3 do if b(0x7E6A92 + 256 * n) ~= 0 then m[#m + 1] = b(0x7E6AD8 + 256 * n) end end
  return {levels = "L" .. table.concat(l, ","), party = "L" .. table.concat(m, ","), powers = b(0x7E08C2)}
end, {[0xC80216] = function() return {result = b(0x7E068E)} end})
on(0xC167F8, function() out:write("fled | frames=" .. frame - (first_mark or frame) .. " needed=" .. b(0x7E068E) .. "\n") end)
on(0xC16777, function() first_mark = first_mark or frame end)
local function back(s) return {result = w(0x7E003F + s["cpu.y"]), dead = b(0x7E001B + s["cpu.y"]) & 8} end
rule("revive", 0xC0558E, function(s) return {by = record(s["cpu.y"])} end, {[0xC0560E] = back})
rule("revive_hero", 0xC144D1, function() return {by = record(0x6A91)} end, {[0xC1455A] = function() return {result = w(0x7E6AD0)} end})
rule("protect", 0xC1E0DE, function(s) return {states = w(0), spell = w(2), target = record(X(s))} end, {[0xC1E139] = says(0), [0xC1E13C] = says(1), [0xC1E1FB] = says(1)})
-- what the computer decides: the values of a spell (members 3 and 6), who is healed (member 2), the spell of an enemy
local function hex(a, n)
  local v = {}
  for i = 0, n - 1 do v[#v + 1] = string.format("%02X", b(a + i)) end
  return "x" .. table.concat(v)
end
local function choice(s)
  local y = s["cpu.y"]
  local place, target = (y - 0x6A91) // 256, w(0x7E0016 + y)
  local foes = {}
  for n = 0, 7 do foes[#foes + 1] = "x" .. record(0x8169 + 256 * n):sub(1, 130) end
  local all = {}
  for n = 0, 3 do all[#all + 1] = "x" .. record(0x6A91 + 256 * n):sub(1, 144) end
  return {by = record(y), place = place, skills = hex(0x7E7096 + 32 * place, 24), known = hex(0x7E1800, 4 * 256), cells = hex(0x7E0000, 0x180), old = target,
    foes = table.concat(foes, ","), all = table.concat(all, ",")}
end
local function chosen(s) return {result = s["cpu.ps"] % 2 == 1 and s["cpu.a"] % 256 .. ":" .. w(0x7E0016 + s["cpu.y"]) or "-"} end
rule("choose_spell", 0xC05AF8, choice, {[0xC05BC2] = chosen})
rule("choose_picture", 0xC05BC3, choice, {[0xC05C9B] = chosen})
rule("choose_heal", 0xC0495C, choice, {[0xC049DB] = chosen, [0xC049F9] = chosen, [0xC04A3A] = chosen, [0xC04A43] = chosen})
on(0xC7F307, function(s) open[#open + 1] = {name = "enemy_spell", get = {who = s["cpu.y"], by = record(s["cpu.y"])}, draws = {}, frame = frame} end)
leave(0xC7F33A, "enemy_spell", function(s) return {result = b(0x7E0026 + s["cpu.y"])} end)
-- the sums behind a battle
local function foes(at)
  local v = {}
  for n = 0, 7 do if b(0x7E816A + 256 * n) ~= 0 then v[#v + 1] = w(0x7E8169 + at + 256 * n) else v[#v + 1] = "-" end end
  return table.concat(v, ",")
end
local function members(at, size)
  local v = {}
  for n = 0, 3 do
    local r = 0x7E6A91 + 256 * n
    v[#v + 1] = b(r + 1) == 0 and "-" or w(r + at) + (size == 3 and 65536 * b(r + at + 2) or 0)
  end
  return table.concat(v, ",")
end
local function party() return {powers = b(0x7E08C2), states = members(0x1B, 2), double = b(0x7E6B44), half = b(0x7E6B49)} end
local function gold() return w(0x7E14B3) + 65536 * b(0x7E14B5) end
rule("experience", 0xC17950, function() local p = party(); p.gives = foes(0x6B); p.before = members(0x89, 3); return p end,
  {[0xC17AE4] = function() return {result = members(0x89, 3)} end})
rule("money", 0xC17830, function() local p = party(); p.gives = foes(0x69); p.before = gold(); return p end, {[0xC1794F] = function() return {result = gold()} end})
rule("rest", 0xC1733D, function() local p = party(); p.before = members(0x45, 2); p.most = members(0x43, 2); return p end, {[0xC173B8] = function() return {result = members(0x45, 2)} end})
local function lucks()
  local v = {}
  for n = 0, 3 do if b(0x7E6A92 + 256 * n) ~= 0 then v[#v + 1] = b(0x7E6AED + 256 * n) end end
  return table.concat(v, ",")
end
rule("loot", 0xC1741E, function() return {lucks = lucks(), foe = record(w(0x7E08CB))} end,
  {[0xC17494] = says(0), [0xC17495] = function() return {result = w(4)} end})
-- a level: the numbers of the member before and after
local function level(pc, ...)
  local Y = function(s) return {who = record(s["cpu.y"])} end
  rule("level", pc, Y, {})
  for _, e in ipairs({...}) do leave(e, "level", function(s) return {after = record(s["cpu.y"])} end) end
end
level(0xC16DAD, 0xC16E61); level(0xC16E62, 0xC16F10); level(0xC16F11, 0xC16FC4); level(0xC16FC5, 0xC17054); level(0xC17055, 0xC17108)
-- outside of battles
local function bags() return w(0x7E1484) .. "," .. w(0x7E1486) .. "," .. w(0x7E1488) end
local function walkers() return {life = members(0x3F, 2), most = members(0x3D, 2), states = members(0x1B, 2), wounds = members(0xD1, 2), bags = bags()} end
rule("food", 0xC698DD, function() local p = walkers(); p.picture = b(0x7E13B0); return p end, {[0xC69A01] = function() return {result = members(0x3F, 2) .. ";" .. bags()} end})
rule("set", 0xC694A6, function(s) return {set = s["cpu.a"] % 256} end, {[0xC694E7] = cell(0x7E03C0)})
rule("steps", 0xC6ACAD, function() return {least = b(0x7E143B), charm = b(0x7E148B), lucks = lucks(), wounds = members(0xD1, 2)} end, {[0xC6AD14] = function() return {result = b(0x7E143C)} end})
-- what one side has when the picture of the battle is there
on(0xC10E47, function() if #open == 0 and not START then START = true; for n = 0, 7 do if b(0x7E816A + 256 * n) ~= 0 then out:write("foe | record=" .. record(0x8169 + 256 * n) .. "\n") end end
  for n = 0, 3 do if b(0x7E6A92 + 256 * n) ~= 0 then out:write("member | record=" .. record(0x6A91 + 256 * n) .. "\n") end end end end)
emu.addEventCallback(function() frame = frame + 1; out:flush() end, emu.eventType.endFrame)
"""

ELEMENTS = 9


def word(r, at, size=2):
    return int.from_bytes(r[at:at + size], "little")


def signed(v):
    return v - 0x10000 if v & 0x8000 else v


def clip(v):
    return max(-9999, min(9999, v))


def against(value, target, elements, last):
    """The value after what the target has against the elements of the blow: the first one that says anything counts, for `last` the last."""
    now = value
    for n in range(ELEMENTS):
        kind = target[0x32 + n] if elements >> n & 1 else 0
        if kind:
            now = clip(signed({1: value * 2, 2: value >> 1, 3: 0}.get(kind, -value) & 0xFFFF))
            if not last:
                break
    return now


def damage(o, defence, last, draws):
    """C1:C160 and its three sisters; `defence`: the field of the defence, or None for spells."""
    value = o["value"]
    if defence is not None:
        value = value - 4 * word(o["target"], defence) & 0xFFFF
        value = 0 if value & 0x8000 else min(value, 9999)
    value = signed(value)
    value = against(value, o["target"], o["elements"], last)
    more = abs(value) >> 3
    if draws.pop(0) < 0xD6D8:
        more >>= 1
        if draws.pop(0) < 0xAFC8:
            more >>= 1
    size = abs(value) + more
    down = value < 0
    if o["factor"] == 2:
        size *= 2
    elif o["factor"]:
        size += (size + 1 >> 1) if down else size >> 1
    if last and down:
        return -9999                  # the member version turns the sign once too often (C1:C2F3): always the most it can give back
    return clip(-size if down else size)


def chance(first, second, minus):
    v = first + second - minus & 0xFFFF
    return 0 if v & 0x8000 else min(v, 0xFF)


def meets(o, value, draws):
    """1 when the blow hits: C1:DA7B, C1:DB04. A target that shows its back, hangs in the air, is dazed or cannot move does not evade."""
    t = o["target"]
    if o["place"] & 0xFF == t[0x12] or not t[0x30] and word(t, 0x0F) != word(t, 7) or t[0x18] & 0x80 or t[0x1B] & 0x0E:
        return 1
    return int(draws.pop(0) & 0xFF >= value)


def percent(v, n):
    return v * n // 100


def reward(o, limit):
    """What the enemies give together, with the powers of the party that raise it (C1:787F, C1:79C2)."""
    total = 0
    for v in o["gives"].split(","):
        total = min(limit, total + (0 if v == "-" else int(v)))
    return total


def raised(v, powers):
    return min(0xFFFF, v + percent(v, 20 if powers & 1 else 10 if powers & 0x10 else 0))


# what a level gives (C1:6DAD-C1:7108): the random part of HP, the fixed part, HP a level should have at least, TP or not, then for five values
# (field, "0-1", "1-2" or a fixed number, a number drawn or not)
LEVELS = {1: (50, 26, 80, True, ((0x50, 1, 1), (0x56, 0, 1), (0x5B, 1, 1), (0x67, 1, 1), (0x62, 0, 1))),
          2: (30, 16, 70, True, ((0x50, 0, 1), (0x56, 0, 1), (0x5B, 1, 1), (0x67, 1, 0), (0x62, 0, 1))),
          3: (40, 16, 50, True, ((0x50, 0, 1), (0x56, 0, 1), (0x5B, 1, 1), (0x67, 1, 1), (0x62, 0, 1))),
          4: (50, 21, 70, False, ((0x50, 1, 1), (0x56, 0, 1), (0x5B, 1, 1), (0x67, 1, 1), (0x62, 0, 1))),
          6: (40, 21, 60, True, ((0x50, 1, None), (0x56, 0, 1), (0x5B, 1, 1), (0x67, 1, 1), (0x62, 0, 1)))}
LEVELS[5] = LEVELS[4]


def grown(r, draws):
    r, lv = bytearray(r), r[0x47]
    chance_, fixed, least, points, values = LEVELS[r[1]]
    should = ((lv >> 1) + lv - 1 if r[1] == 3 else lv - 1) * least
    more = draws.pop(0) % chance_ + fixed + max(0, should - word(r, 0x3B)) + lv + (0 if r[1] == 3 else lv >> 1)
    for at in (0x3B, 0x3D, 0x3F):
        r[at:at + 2] = min(9999, word(r, at) + more).to_bytes(2, "little")
    if points:
        more = draws.pop(0) % 5 + 8
        for at in (0x41, 0x43, 0x45):
            r[at:at + 2] = min(999, word(r, at) + more).to_bytes(2, "little")
    for at, fixed, drawn in values:
        more = fixed + (draws.pop(0) & 1 if drawn or drawn is None else 0)
        more = fixed if drawn is None else more
        if at == 0x50:
            r[at:at + 2] = (word(r, at) + more).to_bytes(2, "little")
        else:
            r[at] = min(255, r[at] + more)
    return bytes(r)


def cost_of(spell, by):
    v = ROM.byte(0xCA73D0, spell - 1)
    return max(1, v >> 1 if by[0xB3] & 1 else v * 2 // 3 if by[0xB6] & 4 else v)


def choose(o, draws, elements, powers, count, first):
    """The spell that member 3 or 6 takes: the values of C0:5AF8 and C0:5BC3, and the choice of C0:5AB2. None: no spell."""
    by, foes = o["by"], o["foes"]
    strategy, x = by[0xB2], word(by, 4)
    ahead = [(word(f, 4), 0x8169 + 256 * n, f) for n, f in enumerate(foes) if f[1] and not f[0x1B] & 0x1E and (x >= word(f, 4) if by[0x12] & 0x80 else x < word(f, 4))]
    if not ahead:
        target = o["old"]
    else:
        near, far = min(ahead, key=lambda e: e[0]), max(ahead, key=lambda e: e[0])
        near, far = (far, near) if by[0x12] & 0x80 else (near, far)
        target = (far if strategy == 2 else near)[1]
    if not 0x8169 <= target < 0x8169 + 256 * len(foes):
        return None                                         # no enemy yet: not reckoned, and so counted as a fault
    foe = foes[(target - 0x8169) // 256]
    # with nobody in front the search leaves 0 in A, and the kind is read from 7E:0001 (C0:5A67, C0:5A82): what is known of some other kind
    kind = foe[1] if ahead else o["cells"][1]
    known = int.from_bytes(o["known"][4 * kind:4 * kind + 4], "little")
    values = []
    for n in range(count):
        mark = o["skills"][n]
        value = 0
        # the powers that make spells cheaper are looked for at the row of knownSkills, not at the member (C0:5B11: Y is the row)
        if mark and not mark & 0x80 and cost_of(first + n, o["cells"][32 * o["place"] + n:]) < word(by, 0x45):
            size, base = ROM.byte(powers, 3 * n), ROM.byte(powers, 3 * n + 1) | ROM.byte(powers, 3 * n + 2) << 8
            value = size * 2 ** size + base & 0xFFFF
            if base == 0xFFFF:
                value = 3000 if draws.pop(0) < 0x4000 else 0
            what = known >> ROM.byte(elements, n) & 3
            value = value >> 1 if what == 1 else 0 if what == 2 else value * 2 & 0xFFFF if what == 3 else value
        values.append(value)
    want = word(foe, 0x3F) >> (1 if strategy else 0)
    best, number = 0, 0
    for n, v in enumerate(values):
        if v == 0:
            continue
        if v >= want:                                       # enough: the smallest of these, the later one of equals
            if best < want or best >= v:
                best, number = v, n + 1
        elif v >= best:
            best, number = v, n + 1
    return "%d:%d" % (first + number - 1, target) if number else "-"


def choose_heal(o):
    """C0:495C: the member with the fewest HP of those below the limit, and the spell by how much HP it has at most."""
    by, few, weak = o["by"], [], 0
    for n, m in enumerate(o["all"]):
        if not m[1] or m[0x1B] & 0x0A or not word(m, 0x3F):
            continue
        limit = 2 * word(m, 0x3D) // 3 >> (0 if by[0xB2] == 2 else 1)
        if limit >= word(m, 0x3F):
            few.append((word(m, 0x3F), n))
            weak += limit >> 1 >= word(m, 0x3F)
    if not few:
        return "-"
    n = min(few)[1]
    most = word(o["all"][n], 0x3D)

    def can(spell):
        mark = o["skills"][spell - 0x1F]
        return mark and not mark & 0x80 and cost_of(spell, by) < word(by, 0x45)
    order = []
    if len(few) >= 2:
        order = [(0x2F, 2000), (0x2B, 0)]
    elif by[0xB2] != 2 and can(0x2B) and not weak:
        return "-"                                          # one alone and not weak: wait for a second one
    for spell, least in order + [(0x26, 3200), (0x22, 800), (0x1F, 0)]:
        if most >= least and can(spell):
            return "%d:%d" % (spell, 0x6A91 + 256 * n)
    return "-"


def protected(o, draws):
    """C1:E0DE: 1 when what the member wears keeps the state away."""
    t, states = o["target"], int(o["states"])
    if t[0xB3] & 4 or t[0xB6] & 0x10:
        draws.clear()
        return 1
    for bit, which, limit in ((8, 5, 0x4CCC), (0x10, 0x12, 0x4CCC), (0x40, 4, 0x7FFF)):
        if t[0xB3] & bit and states & which and draws.pop(0) < limit:
            return 1
    for bit, spells in ((1, (0x42,)), (2, (0x15,)), (4, (9,)), (8, (8, 10, 12))):
        if t[0xB7] & bit and o["spell"] in spells:
            return 1
    return int(bool(t[0xB9] & 1 and states & 4) and draws.pop(0) < 0x4CCB)


# a thing that is used in a battle: per cent of the greatest HP and TP that come back
USES = {1: (60, 0), 2: (0, 60), 3: (60, 60), 12: (30, 0), 13: (0, 30), 14: (30, 30)}


def uses(lines):
    """[(name, inputs, left, reckoned, good)] for the things that were used and for an escape"""
    found, heads = [], [parse(line) for line in lines if " | " in line]
    for n, (name, _o, new) in enumerate(heads):
        if name == "use" and new["use"] in USES | {15: 0}:
            t = new["target"]
            hp, tp = (percent(word(t, a), p) for a, p in zip((0x3D, 0x43), USES[new["use"]])) if new["use"] != 15 else (word(t, 0x3D) - word(t, 0x3F), word(t, 0x43) - word(t, 0x45))
            for kind, want in (("healed", hp), ("got_tp", tp)):
                if want:
                    got = next((h[2]["result"] for h in heads[n:] if h[0] == kind), None)
                    found.append(("thing", {"use": new["use"], "kind": kind}, got, want, got == want))
        if name == "fled":                              # seven marks of `needed` counts, one count each second frame
            want = 28 * new["needed"]                   # and one of the battle is two of the screen (C1:04BB)
            found.append(("escape", {"needed": new["needed"]}, new["frames"], want, abs(new["frames"] - want) <= 4))
    return found


def reckon(name, o, draws):
    """What the rule must leave; None where the inputs do not decide it here."""
    t = o.get("target")
    if name in ("damage", "damage_member", "spell", "spell_member"):
        member = name.endswith("member")
        return damage(o, None if name.startswith("spell") else 0x52 if member else 0x4C, member and name.startswith("damage"), draws) & 0xFFFF
    if name == "critical":
        if draws.pop(0) & 0xFF >= o["luck"]:
            return o["factor"]
        draws.pop(0)
        return o["factor"] + 1
    if name == "death":
        if o["who"] >= 0x8169 and t[0x9E] or t[0x37] == 0xFF or o["chance"] < t[0x37]:
            return 0
        return int(draws.pop(0) & 0xFF < o["chance"] - t[0x37])
    if name == "state":
        if t[0x38] == 0xFF or o["chance"] < t[0x38]:
            return 0
        return int(draws.pop(0) & 0xFF < o["chance"] - t[0x38])
    if name == "life":
        now, loss = word(t, 0x3F), signed(o["loss"])
        return 0 if now == 0 or loss >= now else now - loss if loss >= 0 else min(now - loss, word(t, 0x3D))
    if name == "choose_spell":
        return choose(o, draws, 0xC07885, 0xC078A9, 24, 1)
    if name == "choose_picture":
        return choose(o, draws, 0xC0789D, 0xC078F1, 12, 0x37)
    if name == "choose_heal":
        return choose_heal(o)
    if name == "enemy_spell":
        spells, n = o["by"][0x6D:0x71], 0
        while n < 3 and draws.pop(0) & 0xFF >= 100 and spells[n + 1]:
            n += 1
        return spells[n]
    if name == "flee_needed":
        foes, party = (sum(map(int, o[k][1:].split(","))) for k in ("levels", "party"))
        v = (max(0, min(0xF4, foes // 2 - party // 4)) >> 1) + 4
        return v >> 1 if o["powers"] & 2 else percent(v, 70) if o["powers"] & 0x20 else v
    if name == "revive":
        return word(o["by"], 0x3D) >> 2 if draws.pop(0) < 0xFD6F else word(o["by"], 0x3F)
    if name == "revive_hero":                           # the chance is only whether the thing is lost (C1:44D5)
        return word(o["by"], 0x3D) >> 2
    if name == "protect":
        return protected(o, draws)
    if name == "hit":
        return meets(o, chance(word(t, 0x55), word(t, 0x50) >> 2, word(o["by"], 0x63)), draws)
    if name == "guard":
        if t[0xB3] & 2 or t[0xB6] & 8:                    # a thing that guards always (C1:DB3A); it can break
            draws.clear()
            return 0
        v = (word(t, 0x57) >> 2) + word(t, 0x5E)
        return meets(o, chance(v + (v >> 1) if t[2] == 7 or not t[2] and not t[0x79] else v, 0, word(o["by"], 0x59)), draws)
    if name == "tp":
        by = o["by"]
        v = ROM.byte(0xC1A7CD if o["kind"] else 0xCA73D0, o["number"] - 1) + (4 if o["kind"] and by[0xB8] & 0x40 else 0)
        v = v >> 1 if by[0xB3] & 1 else v * 2 // 3 if by[0xB6] & 4 else v
        return max(1, v)
    if name == "level":
        return grown(o["who"], draws)
    if name == "money":
        v = raised(reward(o, 0x7FFF), o["powers"])
        return min(9999999, o["before"] + v)
    if name == "experience":
        states = [None if v == "-" else int(v) for v in o["states"].split(",")]
        able = sum(v is not None and not v & 0x0A for v in states)
        v = raised(-(-reward(o, 0xFFFF) // able), o["powers"])
        hero = v * 2 if o["double"] & 0x80 else v
        if o["half"] & 4 and hero <= 0xFFFF:                # with both powers one and a half times is what counts (C1:7A2B)
            hero = v + (v >> 1)
        new = []
        for n, (state, old) in enumerate(zip(states, o["before"].split(","))):
            part = min(0xFFFF, hero) if n == 0 else v
            new.append("-" if state is None else old if state & 0x0E else str(min(9999999, int(old) + part)))
        return ",".join(new)
    if name == "rest":
        new = []
        for state, old, most in zip(*(o[k].split(",") for k in ("states", "before", "most"))):
            new.append(old if state == "-" or int(state) & 0x0A else str(min(int(most), int(old) + percent(int(most), 5))))
        return ",".join(new)
    if name == "loot":
        lucks = [int(v) for v in o["lucks"].split(",")]
        luck = (sum(lucks) // len(lucks) >> 4) - 7
        for thing, rate in ((0x63, 0x67), (0x65, 0x68)):
            if word(o["foe"], thing) and draws.pop(0) & 0xFF < max(0, min(0xFF, o["foe"][rate] + luck)):
                return word(o["foe"], thing)
        return 0
    if name == "set":
        at, r = 32 * o["set"], draws.pop(0) & 0xFF
        n = 0
        while n < 7 and ROM.word(0xCB16B5, at + 2 * n + 2) != 0xFFFF and ROM.word(0xCB16C5, at + 2 * n) < r:
            n += 1
        return ROM.word(0xCB16B5, at + 2 * n)
    if name == "steps":
        if o["charm"]:
            return (draws.pop(0) & 0x0F) + 10 if o["charm"] & 0x80 else 0xFF
        there = [int(v) for v in o["wounds"].split(",") if v != "-"]
        lucks = [int(v) for v, wound in zip(o["lucks"].split(","), there) if not wound & 0xFF]
        v = (draws.pop(0) & (0x1F if o["least"] < 0x2C else 0x3F)) + o["least"] + (sum(lucks) // len(lucks) >> 3) - 16
        return max(1, v) if v < 0 else v
    if name == "food":
        life, most, states, wounds = ([None if v == "-" else int(v) for v in o[k].split(",")] for k in ("life", "most", "states", "wounds"))
        bags = [int(v) for v in o["bags"].split(",")]
        if o["picture"] & 0x1F == 0:
            life = [v - 1 if v is not None and states[n] & 1 and v >= 2 else v for n, v in enumerate(life)]
            hungry = [n for n, v in enumerate(life) if v is not None and not wounds[n] & 0xFF and not states[n] & 0x0A and v < most[n]]
            best = next((n for n in (2, 1, 0) if bags[n]), None)
            if hungry and best is not None:
                more = (10, 15, 25)[best]
                bags[best] = max(0, bags[best] - more)
                for n in hungry:
                    life[n] = min(most[n], life[n] + more)
        return ",".join("-" if v is None else str(v) for v in life) + ";" + ",".join(map(str, bags))
    return None


class Rom:
    """The tables of the ROM that is played, at the places a build gave them."""

    def __init__(self, path):
        from snesdis.c816 import to_off
        self.off, self.moved = to_off, {}
        with open(path, "rb") as f:
            self.data = f.read()
        labels = os.path.splitext(path)[0] + ".labels"
        if os.path.exists(labels):
            with open(labels, encoding="utf-8") as f:
                self.moved = {int(m[2], 16): int(m[1], 16) for m in re.finditer(r"^al ([0-9A-Fa-f]+) \.__mod_(\w{6})$", f.read(), re.M)}

    def byte(self, table, at):
        return self.data[self.off(self.moved.get(table, table)) + at]

    def word(self, table, at):
        return self.byte(table, at) | self.byte(table, at + 1) << 8


ROM = None


def parse(line):
    head, _, tail = line.partition(" | ")
    name, *pairs = head.split()
    o, new = {}, {}
    for d, items in ((o, pairs), (new, tail.split())):
        for item in items:
            k, _, v = item.partition("=")
            d[k] = ([bytes.fromhex(x[1:]) for x in v.split(",")] if "," in v else bytes.fromhex(v[1:])) if v[:1] == "x" else bytes.fromhex(v) if len(v) == 512 else int(v) if re.fullmatch(r"\d+", v) and k not in ("gives", "before", "lucks", "states", "wounds", "result") else v
    if name in ("money",):
        o["before"] = int(o["before"])
    if re.fullmatch(r"\d+", str(new.get("result", ""))) and name not in ("experience", "rest", "food"):
        new["result"] = int(new["result"])
    o["draws"] = [int(v) for v in o["draws"].split(",") if v] if "draws" in o and isinstance(o["draws"], str) else [o["draws"]] if "draws" in o else []
    return name, o, new


def play(job, rom, out, force=False):
    """Runs a job; the lines of the script. The emulator needs the plug-in of the game."""
    from snesdis.emu import explore, jobs, mesen
    from snesdis.emu.game import GAME
    try:
        GAME.compile_action({"battle": "0"})
    except ValueError:
        raise SystemExit("fightlog: the plug-in for the emulator (tools/game/emu.py) cannot start a battle") from None
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    log = os.path.join(out, "fight.log")
    m = mesen.Mesen(os.path.join(out, "home"))
    try:
        jobs.use_rom(os.path.abspath(rom))
        m.load(os.path.abspath(rom))
        explore.PROFILES.update(PROFILES)
        source = "local OUT_PATH = %s\nlocal FORCE = %s\n%s" % (json.dumps(log.replace("\\", "/")), "true" if force else "false", LUA)
        sid = []

        def begin(m_, _f, _w):
            if not sid:                                   # the job loads the ROM anew, and with it the scripts are gone
                sid.append(m_.load_script("fightlog", source))
        res = jobs.run_job(m, job, timeout=900, on_frame_extra=begin)
        text = m.script_log(sid[0])
        if "rror" in text:
            raise RuntimeError(text)
        ram = bytes(m.wram())
    finally:
        m.close()
    with open(log) as f:
        return f.read().splitlines(), res, ram


def judge(lines):
    """[(name, inputs, left, reckoned, good)] for each line"""
    found = []
    for line in lines:
        name, o, new = parse(line)
        if name in ("foe", "member", "healed", "got_tp", "use", "fled") or not new:
            continue
        got = new.get("result")
        want = reckon(name, dict(o, draws=None), list(o["draws"]))
        if name == "level":
            got = new["after"]
            want = bytearray(want)
            good = all(want[a:a + n] == got[a:a + n] for a, n in ((0x3B, 6), (0x41, 6), (0x50, 2), (0x56, 1), (0x5B, 1), (0x62, 1), (0x67, 1)))
        else:
            good = want == got if want is not None else None
        found.append((name, o, got, want, good))
    return found + uses(lines)


def flee(_rng, _ctx, _opt):
    from snesdis.emu.inputs import _hold, parse_buttons
    while True:
        yield from _hold(parse_buttons("L"), 60)


def thing(_rng, ctx, opt):
    """The thing opt["thing"] by the menu of a battle: X, the fourth entry, its place in the list of two columns, the first member."""
    from snesdis.emu.inputs import _hold, _press, parse_buttons
    yield from _hold(0, 200)
    w = ctx.m.wram()
    n = int(opt["thing"], 16)
    at = next(i for i in range(0x13F) if w[0x8969 + i] | (w[0x8AA9 + i] & 0x80) << 1 == n and w[0x8AA9 + i] & 15)
    for b, gap in [("X", 40), ("Right", 20), ("Right", 20), ("Right", 20), ("A", 50)] + [("Down", 14)] * (at // 2) + [("Right", 14)] * (at & 1) + [("A", 50), ("A", 50)]:
        yield from _press(parse_buttons(b), 4, gap)
    while True:
        yield 0


PROFILES = {"flee": flee, "thing": thing}
STATES = "build/cmp/states/base/"
HURT = {"7E%04X" % (a + 256 * n): "0100" for a in (0x6AD0, 0x6AD6) for n in range(4)}
CHECKS = [
    ("weak", {"state": "party", "action": {"battle": "5"}, "seed": 1, "frames": 4000}),
    ("middle", {"state": "party", "action": {"battle": "40"}, "seed": 2, "frames": 5000}),
    ("strong", {"state": "party", "action": {"battle": "A0"}, "seed": 3, "frames": 5000}),
    ("late", {"state": "party", "action": {"battle": "110"}, "seed": 4, "frames": 5000}),
    ("archer", {"state": "archer", "action": {"battle": "60"}, "seed": 5, "frames": 5000}),
    ("spells", {"state": "party", "action": {"battle": "42"}, "seed": 6, "frames": 3500, "profile": "cast", "profile_opt": {"skill": "4", "times": 5}}),
    ("forced", {"state": "party", "action": {"battle": "40"}, "seed": 9, "frames": 5000, "force": True}),
    # the members have against every element: 1 twice, 2 half, 3 nothing, 4 turned round; experience for many levels each
    ("elements", {"state": "party", "action": {"battle": "A0"}, "seed": 9, "frames": 5000,
                  "repoke": [["7E%04X" % (0x6AC3 + 256 * n), "%02X" % (n + 1) * 9] for n in range(4)]}),
    ("levels", {"state": "party", "action": {"poke": {"7E%04X" % (0x6B1A + 256 * n): "40420F" for n in range(4)}, "battle": "3"}, "seed": 10, "frames": 6000}),
    ("levels4", {"state": "archer", "action": {"poke": {"7E%04X" % (0x6B1A + 256 * n): "40420F" for n in range(4)}, "battle": "3"}, "seed": 11, "frames": 6000}),
    ("death", {"state": "party", "action": {"battle": "42"}, "seed": 12, "frames": 3000, "profile": "cast", "profile_opt": {"skill": "10", "times": 3}}),
    # food and poison, the steps until a battle: the hero wounded and poisoned on the world map, little left in the best bag
    ("enemies", {"state": "party", "action": {"battle": "B0"}, "seed": 13, "frames": 5000, "repoke": [["7E%04X" % (0x6B44 + 256 * n), "58"] for n in range(4)]}),
    # enemies that cast spells with states, members that wear what keeps some of them away
    ("protected", {"state": "party", "action": {"battle": "110"}, "seed": 4, "frames": 5000,
                   "repoke": [["7E%04X" % (a + 256 * n), v] for n in range(4) for a, v in ((0x6B44, "58"), (0x6B48, "%02X" % (1 << n)), (0x6B4A, "01"), (0x6AD0, "A00F"))]
                   + [["7E%04X" % (0x81D6 + 256 * n), v] for n, v in enumerate(("0C", "15", "42", "09"))]}),
    ("escape", {"state": "party", "action": {"battle": "42"}, "seed": 14, "frames": 600, "profile": "flee"}),
    # poisoned with 1 HP: they die, and come back with a quarter
    ("back", {"state": "party", "action": {"poke": {"7E%04X" % (a + 256 * n): v for a, v in ((0x6AD0, "0100"), (0x6AAC, "01")) for n in range(4)}, "battle": "42"}, "seed": 15, "frames": 900,
              "repoke": [["7E%04X" % (0x6B49 + 256 * n), "02"] for n in range(4)]}),
    ("thing 61", {"state": "bare", "action": {"poke": HURT, "bag": {"3D": 5}, "battle": "42"}, "seed": 16, "frames": 900, "profile": "thing", "profile_opt": {"thing": "3D"}}),
    ("thing 63", {"state": "bare", "action": {"poke": HURT, "bag": {"3F": 5}, "battle": "42"}, "seed": 16, "frames": 900, "profile": "thing", "profile_opt": {"thing": "3F"}}),
    ("thing 244", {"state": "bare", "action": {"poke": HURT, "bag": {"F4": 5}, "battle": "42"}, "seed": 16, "frames": 900, "profile": "thing", "profile_opt": {"thing": "F4"}}),
    ("thing 251", {"state": "bare", "action": {"poke": HURT, "bag": {"FB": 5}, "battle": "42"}, "seed": 16, "frames": 900, "profile": "thing", "profile_opt": {"thing": "FB"}}),
    ("walk", {"state": "world", "action": {"poke": {"7E1484": "0900", "7E1486": "1000", "7E1488": "2000", "7E6AAC": "01", "7E6AD0": "1000"}},
              "inputs": "inputs/battle.inp", "frames": 2500, "profile": "none"}),
]


def job_of(spec):
    job = {"id": "fight", "profile": "fight", "input_after": 30, "set": "forced", **spec}
    job["state"] = STATES + job["state"] + ".mss"
    return job


def run(spec, rom, out):
    global ROM
    ROM = Rom(rom)
    lines, _res, _ram = play(job_of({k: v for k, v in spec.items() if k != "force"}), rom, out, spec.get("force", False))
    return lines


def check(rom, only):
    todo = [(n, s) for n, s in CHECKS if not only or n in only]
    counts, wrong = collections.Counter(), []
    with cf.ProcessPoolExecutor(4, max_tasks_per_child=1) as pool:
        for (name, _s), lines in zip(todo, pool.map(run, [s for _n, s in todo], [rom] * len(todo), ["build/fightlog/" + n.replace(" ", "_") for n, _s in todo])):
            global ROM
            ROM = Rom(rom)
            for kind, o, got, want, good in judge(lines):
                counts[kind, good] += 1
                if not good:
                    wrong.append("%s: %s left %s and not %s, from %s" % (name, kind, str(got)[:80], str(want)[:80], {k: v for k, v in o.items() if k == "draws" or not isinstance(v, (bytes, list))}))
    for kind in sorted({k for k, _g in counts}):
        print("%-14s %5d as reckoned, %d not" % (kind, counts[kind, True], counts[kind, False] + counts[kind, None]))
    print("\n".join(wrong[:20]))
    print("fightlog check: %d numbers, %d not as reckoned" % (sum(counts.values()), len(wrong)))
    return int(bool(wrong) or not counts)


# what `mod` changes, in the battle against group 66, two monsters of kind 13: (file, record, field, new value)
MOD = [("monsters.toml", "monster 13", "hp", 300), ("monsters.toml", "monster 13", "defence", 20), ("monsters.toml", "monster 13", "experience", 4001),
       ("monsters.toml", "monster 13", "money", 1234), ("monsters.toml", "monster 13", "loot2", 5), ("monsters.toml", "monster 13", "loot2Chance", 255),
       ("monsters.toml", "monster 13", "evade", 0), ("monsters.toml", "monster 13", "agility", 0), ("monsters.toml", "monster 13", "criticalChance", 0)]
WEAPON, COSTS = 77, {3: 1, 57: 1}              # attack that the weapon of the hero gets more; TP of two spells


def mod(build):
    sys.path[:0] = [os.path.join(TOOLS, "formats"), os.path.join(TOOLS, "formats", "stats")]
    import tomllib

    import statstree
    from stattest import edit
    spec = {"state": "party", "action": {"battle": "42"}, "seed": 21, "frames": 6000}
    old = run(spec, "baserom.sfc", build + "-play/old")
    hero = next(parse(line)[2]["record"] for line in old if line.startswith("member"))
    weapon = word(hero, 0x7B)
    tree = build + "-assets"
    for d in (build, tree):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(os.path.dirname(statstree.assets_dir()), tree)

    def now(name, record, field):
        kind, number = record.split()
        with open(os.path.join(tree, "stats", name), "rb") as f:
            return next(r for r in tomllib.load(f)[kind] if r["number"] == int(number)).get(field, 0)
    attack = now("things.toml", "thing %d" % weapon, "attack")
    changes = MOD + [("things.toml", "thing %d" % weapon, "attack", attack + WEAPON)] + [("spells.toml", "spell %d" % n, "tp", v) for n, v in COSTS.items()]
    for name, record, field, value in changes:
        path = os.path.join(tree, "stats", name)
        with open(path, encoding="utf-8") as f:
            text = edit(f.read(), record, field, value)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    # what must come of it, before the game has run
    want = {"HP of an enemy": 300, "defence of an enemy": 20, "attack of the hero": word(hero, 0x48) + WEAPON, "money of the battle": 2 * 1234,
            "experience of each": -(-2 * 4001 // 4), "chance to evade": 0, "loot": {5}, **{"TP of spell %d" % n: {v} for n, v in COSTS.items()}}
    r = subprocess.run([sys.executable, "tools/build.py", "--build-dir", build, "--mod", "--assets", tree], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("fightlog: the build failed\n" + (r.stdout + r.stderr)[-2000:])
    with cf.ProcessPoolExecutor(1) as pool:
        new = pool.submit(run, spec, os.path.join(build, "phantasia.sfc"), build + "-play/new").result()
    global ROM
    wrong = 0
    print("%-22s %10s %10s %10s" % ("", "original", "reckoned", "changed"))
    seen = []
    for lines, rom in ((old, "baserom.sfc"), (new, os.path.join(build, "phantasia.sfc"))):
        ROM = Rom(rom)
        heads = [parse(line) for line in lines if " | " in line]
        foe, member = (next(h[2]["record"] for h in heads if h[0] == k) for k in ("foe", "member"))
        rules = [h for h in heads if h[0] not in ("foe", "member", "healed", "got_tp", "use", "fled")]
        wrong += sum(not good for *_x, good in judge(lines))
        # the hero may have double or one and a half times: the second member's part is the plain one
        given = [int(n["result"].split(",")[1]) - int(o["before"].split(",")[1]) for k, o, n in rules if k == "experience"]
        paid = [n["result"] - o["before"] for k, o, n in rules if k == "money"]
        seen.append({"HP of an enemy": word(foe, 0x3F), "defence of an enemy": word(foe, 0x4C), "attack of the hero": word(member, 0x48),
                     "money of the battle": paid[0] if paid else None, "experience of each": given[0] if given else None,
                     "chance to evade": chance(word(foe, 0x55), word(foe, 0x50) >> 2, word(member, 0x63)), "loot": {n["result"] for k, _o, n in rules if k == "loot"},
                     **{"TP of spell %d" % c: {n["result"] for k, o, n in rules if k == "tp" and not o["kind"] and o["number"] == c} for c in COSTS}})
    for k, v in want.items():
        print("%-22s %10s %10s %10s%s" % (k, seen[0][k], v, seen[1][k], "" if v == seen[1][k] else "   WRONG"))
        wrong += v != seen[1][k]
    print("fightlog mod: %d values changed, %d wrong" % (len(changes), wrong))
    return int(bool(wrong))


CASTERS = [(1, 2, 0x1E, 0x30), (2, 3, 0, 0x18), (3, 6, 0x36, 0x42)]          # place in the state "bare", member, first skill, end


def cast(number, level, rom, out):
    """What one spell does in a battle that all begin wounded, cast by a member of this level."""
    place = next(p for p, _m, first, end in CASTERS if first < number <= end)
    poke = {"7E%04X" % (0x6AD0 + 256 * n): "3200" for n in range(4)}
    poke.update({"7E%04X" % (0x6AD8 + 256 * place): "%02X" % level, "7E%04X" % (0x6AD2 + 256 * place): "E703E703E703"})
    others = [["7E%04X" % (0x6B43 + 256 * n), "03"] for n in range(1, 4) if n != place]        # strategy 3: they do nothing
    spec = {"state": "bare", "action": {"poke": poke, "skills": ["%X" % (number - 1)], "battle": "42"}, "seed": 0, "frames": 1100, "repoke": others,
            "profile": "cast", "profile_opt": {"skill": "%X" % (number - 1)}}
    found = {}
    for line in run(spec, rom, out):
        name, o, new = parse(line) if " | " in line else ("", {}, {})
        if name == "spell":
            found.setdefault("damage, elements %s" % "+".join(str(n) for n in range(9) if o["elements"] >> n & 1), set()).add(o["value"])
        elif name in ("death", "state"):
            found.setdefault("chance of a state" if name == "state" else "chance of death", set()).add(o["chance"])
        elif name == "healed":
            found.setdefault("healing", set()).add(new["result"])
    return found


def spells(rom):
    """The strength of each spell at the levels 20 and 40; the other members do nothing."""
    todo = [(n, level) for _p, _m, first, end in CASTERS for n in range(first + 1, end + 1) for level in (20, 40)]
    with cf.ProcessPoolExecutor(4, max_tasks_per_child=1) as pool:
        jobs = {t: pool.submit(cast, *t, rom, "build/fightlog/spell%d_%d" % t) for t in todo}
        for n in sorted({n for n, _level in todo}):
            low, high = jobs[n, 20].result(), jobs[n, 40].result()
            for what in sorted(set(low) | set(high)):
                a, b_ = sorted(low.get(what, ())), sorted(high.get(what, ()))
                text = " / ".join("%d" % v for v in a) + "  ->  " + " / ".join("%d" % v for v in b_)
                if len(a) == len(b_) == 1 and what != "healing":
                    text += "   = %g * level + %g" % ((b_[0] - a[0]) / 20, 2 * a[0] - b_[0])
                print("spell %d: %s: %s" % (n, what, text), flush=True)
    return 0


def show(action, rom, state, frames, seed, profile):
    try:
        action = json.loads(action or "")
    except ValueError as e:
        raise SystemExit("fightlog: the action is no JSON, like {\"battle\": \"A\"}: %s" % e) from None
    lines = run({"state": state, "action": action, "frames": frames, "seed": seed, "profile": profile}, rom, "build/fightlog/show")
    for kind, o, got, want, good in judge(lines):
        what = " ".join("%s=%s" % (k, v) for k, v in o.items() if not isinstance(v, (bytes, list)))
        print("%-14s %s -> %s%s" % (kind, what, "level %d" % got[0x47] if isinstance(got, bytes) else got, "" if good else "   NOT as reckoned: %s" % (want,)))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("check", "mod", "show", "spells"))
    ap.add_argument("action", nargs="?")
    ap.add_argument("--rom", default="baserom.sfc")
    ap.add_argument("--only", action="append")
    ap.add_argument("--state", default="party")
    ap.add_argument("--profile", default="fight")
    ap.add_argument("--frames", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--build-dir", default="build/fightmod")
    a = ap.parse_args()
    if a.command == "check":
        return check(a.rom, a.only)
    if a.command == "mod":
        return mod(a.build_dir)
    if a.command == "spells":
        return spells(a.rom)
    return show(a.action, a.rom, a.state, a.frames, a.seed, a.profile)


if __name__ == "__main__":
    sys.exit(main())
