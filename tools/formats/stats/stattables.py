"""The tables of numbers that battles, menus and shops use: where they are and what each field means (docs/battle.md).

FILES: file name -> (to text, from tree). Each works on a dict {range name: bytes}; RANGES says where each range is, and
the packed blocks 0 and 306 come through the codec `packed`.
"""
from statfile import Field, StatError, check, legend, numbers, only, pack, records, rows, unpack

# name: address, bytes. Every end is the start of the next table or of code (docs/formats/stats.md, "Lengths").
RANGES = {
    "witch_elements": (0xC07885, 24),       # member 3, spells 1 to 24
    "summoner_elements": (0xC0789D, 12),    # member 6, spells 55 to 66
    "witch_powers": (0xC078A9, 72),
    "summoner_powers": (0xC078F1, 36),
    "target_kinds": (0xC15576, 17),
    "learn_arts": (0xC177EE, 29),
    "learn_spells": (0xC1780B, 37),
    "masterable": (0xC17AE5, 19),
    "pairs": (0xC17AF8, 36),
    "experience": (0xC17B1C, 294),
    "art_costs": (0xC1A7CD, 37),
    "member_speeds": (0xC88913, 22),
    "things": (0xC89BA1, 319 * 0x23),
    "spell_costs": (0xCA73D0, 82),
    "cast_frames": (0xCA7422, 76),
    "spell_kinds": (0xCA746E, 76),
    "encounter_sets": (0xCB16B5, 80 * 32),
    "world_zones": (0xCB20B5, 0x300),
    "world_index": (0xCB23B5, 42),
    "world_lists": (0xCB23DF, 0x186),
    "shop_index": (0xCB2565, 112),
    "shop_lists": (0xCB25D5, 0x414),
}
GROUPS, MONSTERS = "block 0", "block 306"
BLOCKS = {0: GROUPS, 306: MONSTERS}

RESIST = "how an attack with element %d hurts: 0 as it is, 1 double, 2 half, 3 not at all, 4 and more: it heals"
MONSTER = [
    Field("nameNumber", 0x00, 2, "number of the name"),
    Field("hp", 0x02, 2, "HP"),
    Field("tp", 0x04, 2, "TP"),
    Field("level", 0x06, 1, "level: decides how strong its spells are, and how long an escape takes"),
    Field("unread07", 0x07, 1, "not read"),
    Field("width", 0x08, 1, "width in pixels, from the place of the enemy to the right"),
    Field("unread09", 0x09, 1, "not read"),
    Field("height", 0x0A, 1, "height in pixels"),
    Field("unread0B", 0x0B, 1, "not read"),
    Field("attack", 0x0C, 2, "attack; less 4 times the defence of the member it is the damage"),
    Field("agility", 0x0E, 2, "a quarter of it counts for evading"),
    Field("unread10", 0x10, 1, "copied to the record of the enemy and not read there"),
    Field("unread11", 0x11, 1, "not read"),
    Field("evade", 0x12, 2, "chance to evade in 256, before the accuracy of the attacker is taken off"),
    Field("accuracy", 0x14, 2, "is taken off the chance of a member to evade"),
    Field("money", 0x16, 2, "money after the battle"),
    Field("experience", 0x18, 2, "experience after the battle, shared by those who can fight"),
    Field("speed", 0x1A, 2, "speed of walking in 256ths of a pixel a frame"),
    Field("defence", 0x1C, 2, "4 times as much is taken off the attack of a member"),
    Field("loot1", 0x1E, 2, "thing that it can leave behind"),
    Field("loot2", 0x20, 2, "thing that it can leave behind when it leaves no loot1"),
] + [Field("against%d" % n, 0x22 + n, 1, RESIST % n) for n in range(5)] + [
    Field("againstDeath", 0x27, 1, "taken off the chance of an attack that kills at once; 255: never"),
    Field("againstStates", 0x28, 1, "taken off the chance of poison, paralysis and what weakens; 255: never"),
    Field("against7", 0x29, 1, RESIST % 7),
    Field("against8", 0x2A, 1, RESIST % 8),
    Field("blowStatus", 0x2B, 1, "what its blow can cause, bits: 1 poison, 2 petrified, 4 paralysed; for the kinds whose blow takes HP away: how much, in eights"),
    Field("drainsTp", 0x2C, 1, "for the kinds whose blow takes TP away: how much, in fours; it gets them"),
    Field("strikeChance", 0x2D, 1, "chance in 256 to strike when a member is near"),
    Field("counterChance", 0x2E, 1, "chance in 256 to strike while the member near it strikes"),
    Field("loot1Chance", 0x2F, 1, "chance of loot1 in 256; the luck of the party is added"),
    Field("loot2Chance", 0x30, 1, "chance of loot2 in 256"),
    Field("spell1", 0x31, 1, "spell; 0 none"),
    Field("spell2", 0x32, 1, "spell that takes its place in 156 of 256 cases, if it is not 0"),
    Field("spell3", 0x33, 1, "the same"),
    Field("spell4", 0x34, 1, "the same"),
    Field("unread35", 0x35, 1, "copied to the record of the enemy and overwritten there"),
    Field("specialChance", 0x36, 1, "monster 22 only: chance in 256, every 32nd frame, of an action that it does once"),
    Field("airborne", 0x37, 1, "1: it flies: it evades in the air too"),
    Field("criticalChance", 0x38, 1, "chance in 256 that its blow does one and a half times the damage"),
    Field("pushPower", 0x39, 1, "how far its blow pushes, in pixels a frame"),
    Field("weight", 0x3A, 1, "taken off the push of a blow that it gets"),
    Field("bodyClass", 0x3B, 1, "how it stands in the way of the others: 0 nobody passes it"),
]
THING = [
    Field("price", 0x00, 3, "price in a shop"),
    Field("food", 0x03, 2, "what it fills into a food bag"),
    Field("reach", 0x05, 1, "bow: how far an arrow flies, in pixels; the reach of all that is worn is added"),
    Field("unread06", 0x06, 1, "not read"),
    Field("attack", 0x07, 2, "added to attack"),
    Field("thrust", 0x09, 2, "added to thrust, the attack of a blow of the hero with \"Up\""),
    Field("blowRest", 0x0B, 1, "added to the frames of rest after a blow", signed=True),
    Field("blowRestAir", 0x0C, 1, "the same for the second kind of blow", signed=True),
    Field("criticalChance", 0x0D, 1, "added to the chance of a critical blow, in 256"),
    Field("accuracy", 0x0E, 1, "added to accuracy"),
    Field("agility", 0x0F, 1, "added to agility"),
    Field("unread10", 0x10, 1, "not read"),
    Field("unread11", 0x11, 1, "not read"),
    Field("defence", 0x12, 1, "added to defence"),
    Field("evade", 0x13, 1, "added to evade"),
    Field("luck", 0x14, 1, "added to luck"),
    Field("pushPower", 0x15, 1, "added to the push of a blow"),
    Field("against0", 0x16, 1, RESIST % 0 + "; the highest of all that is worn counts", nibble=0),
    Field("against1", 0x16, 1, RESIST % 1, nibble=1),
    Field("against2", 0x17, 1, RESIST % 2, nibble=0),
    Field("against3", 0x17, 1, RESIST % 3, nibble=1),
    Field("against4", 0x18, 1, RESIST % 4),
    Field("againstDeath", 0x19, 1, "taken off the chance of an attack that kills at once; 255: never"),
    Field("againstStates", 0x1A, 1, "taken off the chance of poison, paralysis and what weakens; 255: never"),
    Field("against7", 0x1B, 1, RESIST % 7, nibble=0),
    Field("against8", 0x1B, 1, RESIST % 8, nibble=1),
    Field("usable", 0x1C, 1, "bits: 1 in the menu, 2 in a battle", nibble=0),
    Field("blowStatus", 0x1C, 1, "what a blow with it can cause, bits: 1 poison, 2 petrified, 4 paralysed", nibble=1),
    Field("wearers", 0x1D, 1, "who can wear it, a bit for each member: 1 the hero, 2, 4, 8, 16, 32, 64", hexa=True),
    Field("kind", 0x1E, 1, "0 a thing to use or to keep, 1-7 weapon, 8-11 the four other places, 12 accessory"),
    Field("use", 0x1F, 1, "thing: its use (uses.toml); worn: 128 and more: its power (docs/battle.md)"),
    Field("becomes", 0x20, 1, "thing that it turns into when it is examined"),
    Field("elements", 0x21, 2, "elements of a blow with it, a bit for each of against0 to against8"),
]
SIZE_MONSTER, SIZE_THING = 0x3C, 0x23


def word(data, at):
    return data[at] | data[at + 1] << 8


def words(values):
    return b"".join(v.to_bytes(2, "little") for v in values)


def names(fields):
    return [(f.name, f.text) for f in fields]


def fit(data, size, where, filler=0):
    if len(data) > size:
        raise StatError("%s: %d bytes, and there is room for %d" % (where, len(data), size))
    return bytes(data) + bytes([filler]) * (size - len(data))


# --- monsters.toml, things.toml

def _records_text(head, kind, fields, size):
    def text(data):
        return legend(head, [("number", "number of the %s" % kind)] + names(fields)) + records(kind, (
            {"number": i + 1, **unpack(fields, data, i * size)} for i in range(len(data) // size)))
    return text


def _records_data(kind, fields, size, count):
    def data(tree, path):
        only(tree, path, [kind])
        return b"".join(pack(fields, r, size, "%s: %s %d" % (path, kind, r["number"])) for r in rows(tree, path, kind, 1, count, [f.name for f in fields]))
    return data


# --- groups.toml: packed block 0, a word for each group, then for each: seven bytes for an enemy, 0, flags, three words

ENEMY = [
    Field("kind", 0, 1, "monster"),
    Field("palette", 1, 1, "which of the three palettes of the group it has: 5, 6 or 7"),
    Field("x", 2, 2, "place in the field, 0 to 480"),
    Field("y", 4, 2, "height of its ground: smaller is higher"),
    Field("stance", 6, 1, "1 looks to the left, 255 to the right, 2 and 254 the same for one that no attack can kill at once"),
]


def groups_text(data):
    out = []
    for n in range(word(data, 0) // 2):
        at, enemies = word(data, 2 * n), []
        while data[at]:
            enemies.append({f.name: f.get(data, at) for f in ENEMY})
            at += 7
        out.append({"number": n, "flags": data[at + 1], "palettes": ([word(data, at + 2 + 2 * i) for i in range(3)], True), "enemies": enemies})
    return legend("""Groups of enemies: who stands where at the start of a battle. Packed block 0.
Where they appear: encounters.toml and the events of the maps.""", [
        ("number", "number of the group"), ("flags", "bits: 1 no escape, 2 the enemies are nearer at the start"),
        ("palettes", "addresses of the palettes 5, 6 and 7 in bank DA"), ("enemies", "up to eight:")] + [("  " + f.name, f.text) for f in ENEMY]) + records("group", out)


def groups_data(tree, path):
    only(tree, path, ["group"])
    found = rows(tree, path, "group", 0, 372, ["flags", "palettes", "enemies"])
    index, body = [], b""
    for r in found:
        where = "%s: group %d" % (path, r["number"])
        index.append(2 * len(found) + len(body))
        enemies = r.get("enemies")
        if type(enemies) is not list or not 1 <= len(enemies) <= 8:
            raise StatError(where + " needs one to eight enemies")
        for e in enemies:
            if type(e) is not dict or set(e) != {f.name for f in ENEMY}:
                raise StatError("%s: an enemy needs %s" % (where, ", ".join(f.name for f in ENEMY)))
            check(e["kind"], 1, 176, where + ": kind")
            body += pack(ENEMY, e, 7, where)
        body += bytes((0, check(r.get("flags", 0), 0, 255, where + ": flags"))) + words(numbers(r.get("palettes"), 0, 0xFFFF, where + ": palettes", 3, 3))
    if 2 * len(found) + len(body) > 0x4000:
        raise StatError("%s: the groups need more than the $4000 bytes at 7F:C000" % path)
    return words(index) + body


# --- arts.toml, spells.toml, uses.toml, members.toml, levels.toml

def _pairs(data, count, first=0):
    return [[data[2 * i], data[2 * i + 1] + first] for i in range(count) if data[2 * i]]


def _learn(tree, path, count, first=0):
    found = tree.get("learn")
    if type(found) is not list or len(found) > count:
        raise StatError("%s: learn must be a list of up to %d pairs" % (path, count))
    out = b""
    for p in found:
        level, what = numbers(p, 1, 99, path + ": learn", 2, 2)
        out += bytes((level, check(what - first, 1, count if first else 37, path + ": learn, %d less" % first if first else path + ": learn")))
    return fit(out, 2 * count + 1, path)


def arts_text(t):
    out = []
    for n in range(37):
        row = {"number": n + 1, "tp": t["art_costs"][n]}
        if n < 19:
            row["masterable"] = bool(t["masterable"][n])
        else:
            row["parts"] = [t["pairs"][2 * (n - 19)] + 1, t["pairs"][2 * (n - 19) + 1] + 1]
        out.append(row)
    return legend("The arts of the hero.", [
        ("learn", "[level, art]: what the hero learns by the level; up to 14"),
        ("number", "number of the art"), ("tp", "what it costs"), ("masterable", "arts 1 to 19: it is mastered when it was used 100 times"),
        ("parts", "arts 20 to 37: the two arts that must be mastered for it")]) + "\nlearn = %s\n" % _show(_pairs(t["learn_arts"], 14)) + records("art", out)


def _show(value):
    import statfile
    return statfile.show(value)


def arts_data(tree, path):
    only(tree, path, ["learn", "art"])
    found = rows(tree, path, "art", 1, 37, ["tp", "masterable", "parts"])
    costs, master, pairs = bytearray(), bytearray(), bytearray()
    for r in found:
        where = "%s: art %d" % (path, r["number"])
        costs.append(check(r.get("tp", 0), 0, 255, where + ": tp"))
        if ("masterable" in r) != (r["number"] <= 19) or ("parts" in r) == (r["number"] <= 19):
            raise StatError(where + ": the arts 1 to 19 have masterable, the others parts")
        if r["number"] <= 19:
            if type(r["masterable"]) is not bool:
                raise StatError(where + ": masterable is true or false")
            master.append(r["masterable"])
        else:
            pairs += bytes(v - 1 for v in numbers(r["parts"], 1, 37, where + ": parts", 2, 2))
    return {"art_costs": bytes(costs), "masterable": bytes(master), "pairs": bytes(pairs), "learn_arts": _learn(tree, path, 14)}


def spells_text(t):
    out, elements, powers = [], t["witch_elements"] + t["summoner_elements"], t["witch_powers"] + t["summoner_powers"]
    for n in range(82):
        row = {"number": n + 1, "tp": t["spell_costs"][n]}
        if n < 76:
            row.update(castFrames=t["cast_frames"][n], ownPicture=bool(t["spell_kinds"][n]))
        i = _guess(n + 1)
        if i is not None:
            row["guess"] = {"element": elements[i] // 2, "shift": powers[3 * i], "base": word(powers, 3 * i + 1)}
        out.append(row)
    return legend("""The spells: of the members 2, 3 and 6, of the enemies and of things. How strong each is stands in its routine
(docs/battle.md, "Spells").""", [
        ("learn", "[level, spell]: what member 2 learns by the level, spells 31 to 48; up to 18"),
        ("number", "number of the spell"), ("tp", "what it costs"), ("castFrames", "frames until it begins; the spells 77 to 82 have none"),
        ("ownPicture", "true: the battle stands still while it runs"),
        ("guess", "what the computer thinks of a spell of the members 3 and 6:"),
        ("  element", "which field against0 .. it looks at"), ("  shift", "power = shift * 2^shift + base; the level does not count"),
        ("  base", "65535: 0, but 3000 with a chance of 1/4")]) + "\nlearn = %s\n" % _show(_pairs(t["learn_spells"], 18, 30)) + records("spell", out)


def _guess(number):
    return number - 1 if number <= 24 else number - 0x37 + 24 if 0x37 <= number < 0x43 else None


def spells_data(tree, path):
    only(tree, path, ["learn", "spell"])
    costs, frames, kinds, elements, powers = bytearray(), bytearray(), bytearray(), bytearray(36), bytearray(108)
    for r in rows(tree, path, "spell", 1, 82, ["tp", "castFrames", "ownPicture", "guess"]):
        n, where = r["number"], "%s: spell %d" % (path, r["number"])
        costs.append(check(r.get("tp", 0), 0, 255, where + ": tp"))
        if ("castFrames" in r) != (n <= 76) or ("ownPicture" in r) != (n <= 76) or ("guess" in r) != (_guess(n) is not None):
            raise StatError(where + " has a field too many or too few")
        if n <= 76:
            frames.append(check(r["castFrames"], 0, 255, where + ": castFrames"))
            if type(r["ownPicture"]) is not bool:
                raise StatError(where + ": ownPicture is true or false")
            kinds.append(r["ownPicture"])
        if "guess" in r:
            g, i = r["guess"], _guess(n)
            if type(g) is not dict or set(g) != {"element", "shift", "base"}:
                raise StatError(where + ": guess needs element, shift and base")
            elements[i] = 2 * check(g["element"], 0, 11, where + ": element")
            powers[3 * i] = check(g["shift"], 0, 15, where + ": shift")
            powers[3 * i + 1:3 * i + 3] = words([check(g["base"], 0, 0xFFFF, where + ": base")])
    return {"spell_costs": bytes(costs), "cast_frames": bytes(frames), "spell_kinds": bytes(kinds), "witch_elements": bytes(elements[:24]),
            "summoner_elements": bytes(elements[24:]), "witch_powers": bytes(powers[:72]), "summoner_powers": bytes(powers[72:]), "learn_spells": _learn(tree, path, 18, 30)}


def members_text(t):
    return legend("""Levels and speeds of the members. What a member grows by at a level and the values it joins with stand in code
(docs/battle.md, "Levels").""", [
        ("experience", "experience that the levels 2 to 99 need, 98 numbers"),
        ("speeds", "speed of the members 1 to 7 and of the four of the opening battle, in 256ths of a pixel a frame")]) + "\nexperience = [\n%s]\nspeeds = %s\n" % (
        "".join("  %s,\n" % ", ".join(str(int.from_bytes(t["experience"][3 * i:3 * i + 3], "little")) for i in range(a, min(a + 10, 98))) for a in range(0, 98, 10)),
        _show([word(t["member_speeds"], 2 * i) for i in range(11)]))


def members_data(tree, path):
    only(tree, path, ["experience", "speeds"])
    return {"experience": b"".join(v.to_bytes(3, "little") for v in numbers(tree.get("experience"), 0, 0xFFFFFF, path + ": experience", 98, 98)),
            "member_speeds": words(numbers(tree.get("speeds"), 0, 0xFFFF, path + ": speeds", 11, 11))}


def uses_text(t):
    return legend("Who can be chosen when a thing is used in a battle, by the use of the thing (things.toml).", [
        ("targets", "for the uses 1 to 17: 0 a member who is neither dead nor petrified, 1 an enemy, 2 nobody is asked for, 3 a member who is dead or petrified, 4 one who is poisoned, petrified or paralysed, 5 a dead one")]) + "\ntargets = %s\n" % _show(list(t["target_kinds"]))


def uses_data(tree, path):
    only(tree, path, ["targets"])
    return {"target_kinds": bytes(numbers(tree.get("targets"), 0, 5, path + ": targets", 17, 17))}


# --- encounters.toml

WORLD = [
    Field("ground", 0, 1, "kind of ground on which the party stands"),
    Field("background", 1, 1, "background of the battle"),
    Field("set", 2, 1, "which [[set]]"),
    Field("steps", 3, 1, "least steps to the next battle"),
    Field("unread4", 4, 1, "not read"),
]


def encounters_text(t):
    sets, data = [], t["encounter_sets"]
    for n in range(80):
        found, limits = [], [word(data, 32 * n + 16 + 2 * i) for i in range(8)]
        for i in range(8):
            if word(data, 32 * n + 2 * i) == 0xFFFF:
                break
            found.append(word(data, 32 * n + 2 * i))
        while len(limits) > len(found) and limits[-1] == limits[-2]:
            limits.pop()
        sets.append({"number": n, "groups": found, "limits": limits})
    zones = t["world_zones"]
    lists = []
    for n in range(1, 21):
        at, entries = word(t["world_index"], 2 * n), []
        while t["world_lists"][at] != 0xFF:
            entries.append({f.name: f.get(t["world_lists"], at) for f in WORLD})
            at += 5
        lists.append({"number": n, "entries": entries})
    maps = "".join("\n# world map %d\nmap%d = [\n%s]\n" % (m, m, "".join("  " + " ".join("%2d," % v for v in zones[256 * m + 16 * r:256 * m + 16 * r + 16]) + "\n" for r in range(16))) for m in range(3))
    return legend("""Which groups of enemies appear where. The records of the maps name a set, a background and the least steps; the world maps
have a zone for each square of 16 x 16 tiles.""", [
        ("map0, map1, map2", "world maps: the zone of each square, 16 rows of 16; 0 no battles"),
        ("[[set]]", "up to eight groups; one is chosen by chance:"), ("  groups", "numbers of groups (groups.toml)"),
        ("  limits", "rising: a number from 0 to 255 is drawn, the first limit that is not less wins; past the last group the last one; limits behind it have no effect"),
        ("[[zone]]", "zone of the world maps, 1 to 20: up to eight entries, the first with the right ground counts:")] + [("  " + f.name, f.text) for f in WORLD]) \
        + maps + records("set", sets) + records("zone", lists)


def encounters_data(tree, path):
    only(tree, path, ["map0", "map1", "map2", "set", "zone"])
    sets = b""
    for r in rows(tree, path, "set", 0, 80, ["groups", "limits"]):
        where = "%s: set %d" % (path, r["number"])
        g = numbers(r.get("groups"), 0, 371, where + ": groups", 8, 1)
        l = numbers(r.get("limits"), 0, 256, where + ": limits", 8, 1)
        if len(g) > len(l) or l != sorted(l):
            raise StatError(where + " needs a limit for each group, and none smaller than the one before")
        sets += words((g + [0xFFFF] + [0] * 8)[:8]) + words((l + [l[-1]] * 8)[:8])
    index, lists = [0], b""
    for r in rows(tree, path, "zone", 1, 20, ["entries"]):
        where = "%s: zone %d" % (path, r["number"])
        entries = r.get("entries")
        if type(entries) is not list or not 1 <= len(entries) <= 8:
            raise StatError(where + " needs one to eight entries")
        index.append(len(lists))
        for e in entries:
            if type(e) is not dict or set(e) != {f.name for f in WORLD}:
                raise StatError("%s: an entry needs %s" % (where, ", ".join(f.name for f in WORLD)))
            check(e["ground"], 0, 254, where + ": ground")
            check(e["set"], 0, 79, where + ": set")
            lists += pack(WORLD, e, 5, where)
        lists += b"\xFF\xFF"
    zones = b"".join(bytes(numbers(tree.get("map%d" % m), 0, 20, "%s: map%d" % (path, m), 256, 256)) for m in range(3))
    return {"encounter_sets": sets, "world_zones": zones, "world_index": words(index), "world_lists": fit(lists, RANGES["world_lists"][1], path + ": zones", 0xFF)}


# --- shops.toml

def shops_text(t):
    out = []
    for n in range(56):
        at, things = word(t["shop_index"], 2 * n), []
        while word(t["shop_lists"], at) != 0xFFFF:
            things.append(word(t["shop_lists"], at))
            at += 2
        out.append({"number": n, "things": things})
    return legend("What the shops have. The events of the maps say which shop opens.", [("number", "number of the shop"), ("things", "numbers of things (things.toml)")]) + records("shop", out)


def shops_data(tree, path):
    only(tree, path, ["shop"])
    index, lists = [], b""
    for r in rows(tree, path, "shop", 0, 56, ["things"]):
        index.append(len(lists))
        lists += words(numbers(r.get("things"), 1, 319, "%s: shop %d" % (path, r["number"]), 319, 1) + [0xFFFF])
    return {"shop_index": words(index), "shop_lists": fit(lists, RANGES["shop_lists"][1], path, 0xFF)}


_MONSTERS = "The kinds of enemies. Packed block 306."
_THINGS = "The things: what can be used, worn, eaten or kept."
FILES = {
    "monsters.toml": (lambda t, f=_records_text(_MONSTERS, "monster", MONSTER, SIZE_MONSTER): f(t[MONSTERS]),
                      lambda tree, path, f=_records_data("monster", MONSTER, SIZE_MONSTER, 176): {MONSTERS: f(tree, path)}),
    "groups.toml": (lambda t: groups_text(t[GROUPS]), lambda tree, path: {GROUPS: groups_data(tree, path)}),
    "things.toml": (lambda t, f=_records_text(_THINGS, "thing", THING, SIZE_THING): f(t["things"]),
                    lambda tree, path, f=_records_data("thing", THING, SIZE_THING, 319): {"things": f(tree, path)}),
    "arts.toml": (arts_text, arts_data),
    "spells.toml": (spells_text, spells_data),
    "members.toml": (members_text, members_data),
    "uses.toml": (uses_text, uses_data),
    "encounters.toml": (encounters_text, encounters_data),
    "shops.toml": (shops_text, shops_data),
}
