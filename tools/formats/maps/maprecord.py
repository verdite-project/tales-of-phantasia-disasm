"""The record of a map in the directory EF:3800 as named values, and back (docs/map.md has the code that reads each).

    decode(names, start)        -> Record: {name: text}, in the order in which the record has them
    encode(names, values, ...)  -> the bytes
The names are those of the properties in the TMX file. The flags that only say which parts a record has are not among them: they follow from the parts."""
import mapbase as B
from mapbase import MapError, number, word

FLAGS = {"frontDriftsFree": 0x0002, "frontDrifts": 0x0004, "groundDriftsFree": 0x0008, "groundDrifts": 0x0010, "thirdDriftsFree": 0x0020, "thirdDrifts": 0x0040,
         "frontRepeats": 0x0080, "steps": 0x0100, "thirdRepeats": 0x0200, "thirdAdded": 0x0400, "coveredByThird": 0x0800, "spritesInFront": 0x1000,
         "flag13": 0x2000, "movingTiles": 0x4000, "covered": 0x8000}
FLAGS2 = {"lights": 0x0200, "unread10": 0x0400, "mirrorsAbove": 0x0800, "unread14": 0x4000, "unread15": 0x8000}
THIRD, OWN_LAYOUT, OFFSET, LATER = 0x0001, 0x0100, 0x1000, 0x2000
SPEEDS = ("speedFront", "speedGround")
DRIFTS = (("driftFront", 0x0006), ("driftGround", 0x0018), ("driftThird", 0x0060))
SETS = 4                                # of moving tiles
MOVING = (("to", 0xFFFF), ("bytes", 0xFFFF), ("pictures", 255), ("frames", 255), ("pause", 255))


def pair(b, at):
    """x and y: how far the layer goes while the party goes 512, or its own way in each frame."""
    return "%d %d" % (signed(word(b, at)), signed(word(b, at + 2)))


def signed(v):
    return v - 0x10000 if v & 0x8000 else v


def flag_names(value, table):
    return [n for n, bit in table.items() if value & bit]


def decode(names, start):
    """The record as {name: text}."""
    b, at = names.directory.data, start
    out = {"script": str(word(b, at))}
    at += 2

    def pointer(kind, none="-"):
        nonlocal at
        value = int.from_bytes(b[at:at + 3], "little")
        at += 3
        if value >> 8 in (0, 0xFFFF):
            if value not in (0, B.KEEP) or (value == B.KEEP) != (kind == "MapTilesUpper"):
                raise MapError("the pointer $%06X at $%X of the directory has no form here" % (value, at - 3))
            return "keep" if value else none
        return names.name[kind, value]
    kinds = pointer("MapAttributes")
    out["spriteColours"] = " ".join(pointer("palette") for _ in range(7))
    out["tilesLow"], out["tilesHigh"], out["layout"] = pointer("MapTiles"), pointer("MapTilesUpper"), pointer("MapLayout")
    out["metatilesFront"], out["metatilesGround"] = pointer("MapMetatiles"), pointer("MapMetatilesUpper")
    if names.address["MapAttributes", kinds] != kinds_of(names, out["metatilesGround"]):
        raise MapError("a set of metatiles with two sets of kinds")
    out["colours"] = pointer("colours")
    out["doorNarrow"], out["doorWide"] = str(b[at]), str(b[at + 1])
    at += 2
    out["speedFront"], out["speedGround"] = pair(b, at), pair(b, at + 4)
    flags, more = word(b, at + 8), word(b, at + 10)
    out["flags"] = " ".join(flag_names(flags, FLAGS) + flag_names(more, FLAGS2))
    out["colourMath"] = "$%02X" % (more & 0xFF)
    out["mirrorDistance"], out["battleGround"], out["battleSteps"] = (str(v) for v in b[at + 12:at + 15])
    out["enemies"] = str(word(b, at + 15))
    at += 17
    if more & LATER:
        out["enemiesLater"] = str(word(b, at))
        at += 2
    if flags & FLAGS["movingTiles"]:
        for n in range(SETS):
            name = pointer("MapMovingTiles")
            if name != "-":
                v = (word(b, at), word(b, at + 2), b[at + 4], b[at + 5], b[at + 6])
                name += "".join(" %s=%s" % (k, "$%04X" % x if k == "to" else x) for (k, _top), x in zip(MOVING, v))
                at += 7
            out["moving%d" % (n + 1)] = name
    for name, mask in DRIFTS:
        if flags & mask:
            out[name] = pair(b, at)
            at += 4
    if flags & THIRD:
        out["thirdTo"] = "$%04X" % word(b, at)
        at += 2
        if more & OFFSET:
            out["thirdFrom"] = "$%04X" % word(b, at)
            at += 2
        if more & OWN_LAYOUT:
            out["thirdLayout"] = pointer("MapThirdLayout")
        out["tilesThird"], out["metatilesThird"] = pointer("MapThirdTiles"), pointer("MapThirdMetatiles")
        out["speedThird"] = pair(b, at)
        at += 4
    elif more & (OFFSET | OWN_LAYOUT):
        raise MapError("a third layer that is not there has parts")
    return out, at


def kinds_of(names, ground):
    """The address of the kinds of ground that go with this set of metatiles: in the ROM each set has its own."""
    if not hasattr(names, "pairs"):
        names.pairs = {}
        b = names.directory.data
        for start in names.directory.starts:
            a, g = (int.from_bytes(b[start + k:start + k + 3], "little") for k in (2, 2 + 3 * 12))
            if names.pairs.setdefault(g, a) != a:
                raise MapError("a set of metatiles with two sets of kinds")
    return names.pairs[names.address["MapMetatilesUpper", ground]]


def encode(names, values):
    """The bytes of the record. values: {name: text}; "layout" is the name of a block here."""
    values, out = dict(values), bytearray()

    def take(name, optional=False):
        if name not in values:
            if optional:
                return None
            raise MapError("property %s is missing" % name)
        return values.pop(name).strip()

    def put(v, n=2):
        out.extend(v.to_bytes(n, "little"))

    def value(name, size=1, most=None):
        put(number(take(name), 256 ** size - 1 if most is None else most, "property %s" % name), size)

    def two(name, text=None):
        parts = (take(name) if text is None else text).split()
        if len(parts) != 2:
            raise MapError("property %s: want two numbers, for x and y" % name)
        for p in parts:
            put(number(p, 0xFFFF, "property %s" % name, -0x8000) & 0xFFFF)

    def pointer(kind, text, what, none=()):
        if text in none:
            put(B.KEEP if text == "keep" else 0, 3)
            return
        try:
            put(names.find(kind, text), 3)
        except MapError as e:
            raise MapError("property %s: %s" % (what, e)) from None
    third = "tilesThird" in values
    bits = take("flags").split()
    for b in bits:
        if b not in FLAGS and b not in FLAGS2:
            raise MapError("property flags: %r is none of %s" % (b, " ".join([*FLAGS, *FLAGS2])))
    flags = sum(v for n, v in FLAGS.items() if n in bits) | (THIRD if third else 0)
    more = sum(v for n, v in FLAGS2.items() if n in bits) | number(take("colourMath"), 255, "property colourMath")
    more |= (LATER if "enemiesLater" in values else 0) | (OFFSET if "thirdFrom" in values else 0) | (OWN_LAYOUT if "thirdLayout" in values else 0)
    value("script", 2, B.SCRIPTS - 1)
    ground = values.get("metatilesGround", "").strip()
    names_ground = names.find("MapMetatilesUpper", ground)
    put(kinds_of(names, names.name["MapMetatilesUpper", names_ground]), 3)
    colours = take("spriteColours").split()
    if len(colours) != 7:
        raise MapError("property spriteColours: want 7 names, - for none")
    for c in colours:
        pointer("palette", c, "spriteColours", "-")
    pointer("MapTiles", take("tilesLow"), "tilesLow")
    pointer("MapTilesUpper", take("tilesHigh"), "tilesHigh", ("keep",))
    pointer("MapLayout", take("layout"), "layout")
    pointer("MapMetatiles", take("metatilesFront"), "metatilesFront")
    pointer("MapMetatilesUpper", take("metatilesGround"), "metatilesGround")
    pointer("colours", take("colours"), "colours")
    value("doorNarrow")
    value("doorWide")
    for s in SPEEDS:
        two(s)
    put(flags)
    put(more)
    value("mirrorDistance")
    value("battleGround", 1, B.GROUNDS - 1)
    value("battleSteps")
    value("enemies", 2, B.ENEMIES - 1)
    if more & LATER:
        value("enemiesLater", 2, B.ENEMIES - 1)
    if flags & FLAGS["movingTiles"]:
        for n in range(1, SETS + 1):
            what = "moving%d" % n
            name, *rest = take(what).split() or [""]
            pointer("MapMovingTiles", name, what, "-")
            if name == "-":
                continue
            given = dict(r.partition("=")[::2] for r in rest)
            if list(given) != [k for k, _top in MOVING]:
                raise MapError("property %s: want NAME %s" % (what, " ".join(k + "=" for k, _top in MOVING)))
            for k, top in MOVING:
                put(number(given[k], top, "property %s, %s" % (what, k), 1 if k in ("bytes", "pictures") else 0), 2 if top > 255 else 1)
    for name, mask in DRIFTS:
        if flags & mask:
            two(name)
    if third:
        value("thirdTo", 2)
        if more & OFFSET:
            value("thirdFrom", 2)
        if more & OWN_LAYOUT:
            pointer("MapThirdLayout", take("thirdLayout"), "thirdLayout")
        pointer("MapThirdTiles", take("tilesThird"), "tilesThird")
        pointer("MapThirdMetatiles", take("metatilesThird"), "metatilesThird")
        two("speedThird")
    if values:
        raise MapError("property %s: there is none of this name, or it needs a flag that is not set" % ", ".join(sorted(values)))
    return bytes(out)
