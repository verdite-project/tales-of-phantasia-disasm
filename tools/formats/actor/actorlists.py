"""Lists of sprites and lists of numbers: where they are, and their columns (docs/formats/actor.md)."""
from actorfile import BYTE, LOW, SBYTE, SWORD, TILES, WORD, ActorError, blocks


class List:
    """columns: [(name, kind)]. counted: a byte with the number of rows and a byte with the depth stand in front, and the list may have other
    lengths; the others have as many rows as in the ROM, because the number stands in the code."""

    def __init__(self, name, address, size, columns, text, counted=False):
        self.name, self.address, self.size, self.columns, self.text, self.counted = name, address, size, columns, text, counted
        self.row = sum(k[0] for _n, k in columns)
        self.rows = (size - 2 * counted) // self.row
        assert (size - 2 * counted) % self.row == 0, name

    def show(self, data):
        out = ["", "# " + self.text, "%s:%s" % (self.name, " depth %d" % data[1] if self.counted else "")]
        if self.counted and data[0] != self.rows:
            raise ActorError("%s: %d rows and a count of %d" % (self.name, self.rows, data[0]))
        for r in range(self.rows):
            at, words = 2 * self.counted + r * self.row, []
            for _n, (size, show, _read) in self.columns:
                words.append(show(data[at:at + size]))
                at += size
            out.append("  " + " ".join("%5s" % w for w in words).rstrip())
        return "\n".join(out) + "\n"

    def read(self, head, lines):
        out = bytearray()
        if self.counted:
            if len(head.words) != 4 or head.words[2] != "depth":
                head.fail("the head must be like \"%s: depth 40\"" % self.name)
            if not 1 <= len(lines) <= 128:
                head.fail("%s: %d sprites; a list has 1 to 128" % (self.name, len(lines)))
            out += bytes([len(lines), head.whole(head.words[3], 0, 63, "the depth")])
        else:
            if len(head.words) != 2:
                head.fail("nothing may stand behind the name of this list")
            if len(lines) != self.rows:
                (lines[-1] if lines else head).fail("%s has %d lines and must have %d: the number stands in the code" % (self.name, len(lines), self.rows))
        for line in lines:
            line.want(len(self.columns), ", ".join(n for n, _k in self.columns))
            for word, (name, (_size, _show, read)) in zip(line.words, self.columns):
                out += read(line, word, name)
        return bytes(out)


XYT = [("x", SWORD), ("y", SWORD), ("tile", TILES)]
XYB = [("x", SWORD), ("y", SWORD), ("low byte of the tile", LOW), ("depth", BYTE)]
FLY = [("x", SBYTE), ("y", SBYTE), ("tile", TILES)]
PATH = [("x", SWORD), ("y", SWORD), ("depth", SWORD)]
FIND = [("thing", WORD), ("highest number", WORD)]


def one(name, kind):
    return [(name, kind)]


def drawn(name, address, size, text):
    return List(name, address, size, XYT, text, True)


SPRITES = [
    List("Jet_Tiles", 0xC62F51, 16, one("tile", TILES), "behaviour $28: a tile for each row"),
    List("Arrow_Tiles", 0xC637A1, 48, one("tile", TILES), "behaviour $32: six for each direction"),
    List("HurtingFlame_Sprites", 0xC64889, 16, [("low byte of the tile", LOW), ("y", BYTE)], "behaviour $3E: two for each of four pictures"),
    drawn("BigThing_Sprites", 0xC64E0B, 38, "behaviour $44"),
    List("Machine_BodySprites", 0xC65267, 36, XYB, "behaviour $48"),
    List("Machine_Part2Sprites", 0xC6528B, 42, XYB, "behaviour $48, part 2"),
    List("Machine_Part1Sprites", 0xC652B5, 6, XYB, "behaviour $48, part 1: the routine draws four, this one and the first three of the next list"),
    List("Machine_Part3Sprites", 0xC652BB, 48, XYB, "behaviour $48, part 3"),
    List("Block0319_Sprites", 0xC65577, 90, XYT, "behaviour $4C, tiles from the packed block 319"),
    List("Block0352_Sprites", 0xC6567F, 60, XYT, "behaviour $4D, tiles from the packed block 352"),
    List("Block0189_Sprites0", 0xC65CE3, 36, XYB, "behaviour $51, thing 0, tiles from the packed block 189"),
    List("Block0189_Sprites1", 0xC65D07, 36, XYB, "thing 1"),
    List("Block0189_Sprites2", 0xC65D2B, 42, XYB, "thing 2"),
    List("Block0189_Sprites3", 0xC65D55, 42, XYB, "thing 3"),
    drawn("ListThing_Sprites0", 0xC65DBC, 62, "behaviour $52, thing 0"),
    drawn("ListThing_Sprites1", 0xC65DFA, 74, "thing 1"),
    drawn("ListThing_Sprites2", 0xC65E44, 74, "thing 2"),
    drawn("ListThing_Sprites3", 0xC65E8E, 62, "thing 3"),
    drawn("Block0342_Sprites0", 0xC66044, 38, "behaviour $54, picture 0, tiles from the packed block 342"),
    drawn("Block0342_Sprites1", 0xC6606A, 38, "picture 1"),
    drawn("Block0342_Sprites2", 0xC66090, 38, "picture 2"),
    drawn("Block0342_Sprites3", 0xC660B6, 38, "picture 3"),
    drawn("Blinking_Sprites1", 0xC66357, 44, "behaviour $56, first picture"),
    drawn("Blinking_Sprites2", 0xC66383, 44, "second picture"),
    drawn("Swinging_Sprites0", 0xC66469, 32, "behaviour $57, picture 0"),
    drawn("Swinging_Sprites1", 0xC66489, 32, "picture 1"),
    drawn("Swinging_Sprites2", 0xC664A9, 32, "picture 2"),
    List("Block0364_Sprites", 0xC665E7, 42, [("x", BYTE), ("y", BYTE), ("low byte of the tile", LOW)], "behaviour $59, tiles from the packed block 364"),
    drawn("Rock_Sprites0", 0xC668B0, 74, "behaviour $5C, form 0"),
    drawn("Rock_Sprites1", 0xC668FA, 26, "form 1"),
    drawn("Rock_Sprites2", 0xC66914, 8, "form 2"),
    drawn("Block0340_Sprites", 0xC66ABB, 98, "behaviour $5D, tiles from the packed block 340"),
    drawn("PictureBlock_Sprites", 0xC66C4A, 98, "behaviour $5F"),
    drawn("Burst_Sprites00", 0xC66D1E, 50, "behaviour $60, burst 0, picture 0"),
    drawn("Burst_Sprites01", 0xC66D50, 44, "picture 1"),
    drawn("Burst_Sprites02", 0xC66D7C, 44, "picture 2"),
    drawn("Burst_Sprites10", 0xC66DA8, 50, "burst 1, picture 0"),
    drawn("Burst_Sprites11", 0xC66DDA, 44, "picture 1"),
    drawn("Burst_Sprites12", 0xC66E06, 44, "picture 2"),
    List("Flight_BodySprites", 0xC6C4A0, 72, FLY, "the flying machine: six sprites straight on, six to the left, six to the right"),
    List("Flight_HeroSprites", 0xC6C4E8, 48, FLY, "the hero on it: two pictures of two sprites for each of the three positions"),
    List("Flight_Member2Sprites", 0xC6C518, 48, FLY, "member 2"),
    List("Flight_Member4Sprites", 0xC6C548, 48, FLY, "member 4"),
    List("Flight_Member6Sprites", 0xC6C578, 48, FLY, "member 6"),
    List("Flight_Member3Sprites", 0xC6C5A8, 60, FLY, "member 3 on the broom: five sprites for each of the three positions"),
]
NUMBERS = [
    List("Person_StepFrames", 0xC6E8FB, 32, one("frames", BYTE), "frames that a pose of a walking person stays, by speed: 1 is 64 (a quarter of a pixel in a frame), 2 is 128 ..."),
    List("Object_FloatHeights", 0xC6BEB7, 32, one("height", BYTE), "height of an object that floats, in each of 32 frames"),
    List("Party_BubbleOffsets", 0xC6BED7, 32, one("x", SBYTE), "how far to the side the bubble over the poisoned party goes, in each of 32 frames"),
    List("Faller_Heights", 0xC609F6, 32, one("height", BYTE), "behaviour $09: its arc, in each of 32 frames"),
    List("Chest_ShrinkScales", 0xC60B46, 30, one("scale", WORD), "behaviour $0A: scale of a chest that goes away; 256 divided by it is the size"),
    List("Balloon_Scales", 0xC61259, 16, one("scale", WORD), "behaviour $0D: scale of a balloon that grows, from the last frame to the first"),
    List("Pulsing_Offsets", 0xC61749, 48, one("height", SBYTE), "behaviour $11: added to the height, a step in 2 frames"),
    List("Circling_Path1", 0xC6283B, 144, PATH, "behaviour $24: way of the first sprite about the person"),
    List("Circling_Path2", 0xC628CB, 138, PATH, "way of the second"),
    List("Jet_Offsets", 0xC62F61, 128, one("offset", SWORD), "behaviour $28: a swing of 64 steps"),
    List("Party_FoundThings1", 0xC692D4, 120, FIND, "what the ring 271 finds: the first line whose number is not less than a random one from 0 to 255"),
    List("Party_FoundThings2", 0xC6934C, 120, FIND, "what the ring 79 finds"),
    List("Party_MournPlaces", 0xC69741, 96, [("x", SWORD), ("y", SWORD), ("direction", WORD)], "where up to 16 persons stand round the fallen player: from the place of the player; 0 up, 1 right, 2 down, 3 left"),
]


def to_text(head, lists):
    return lambda data: head + "".join(l.show(data[l.name]) for l in lists)


def from_file(lists):
    def read(path):
        known, out = {l.name: l for l in lists}, {}
        for head, lines in blocks(path):
            name = head.words[0]
            if name not in known or head.words[1] != ":":
                head.fail("%r is no list of this file" % " ".join(head.words[:-1] if head.words[-1] == ":" else head.words))
            if name in out:
                head.fail("%s stands there twice" % name)
            out[name] = known[name].read(head, lines)
        missing = [n for n in known if n not in out]
        if missing:
            raise ActorError("%s: %s is missing" % (path, ", ".join(missing)))
        return out
    return read
