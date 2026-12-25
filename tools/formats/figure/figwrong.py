"""Edits made wrong on purpose: each must be refused with the file and the line in the message; and edits that must be taken."""
import os
import re

import figbase as B
import figbuild

ARCHER, BOXES = "members/archer", "boxes"
# what, file, pattern, what stands there after the edit, words of the message
WRONG = (
    ("a film that no table can find", ARCHER, r"^  1 pose1$", "  1 poze1", "names the film poze1"),
    ("a pose left out", ARCHER, r"^  3 pose3\n", "", "the next pose is 3"),
    ("a picture that is not there", ARCHER, r"^  5 pose1_2$", "  5 pose1_9", "names the picture pose1_9"),
    ("a step of 0 frames", ARCHER, r"^  5 pose1_1$", "  0 pose1_1", "from 1 to 254"),
    ("a film without its end", ARCHER, r"^  5 pose1_2\n  again\n", "  5 pose1_2\n", "has no end"),
    ("a film that goes on behind its last frame", ARCHER, r"^(film pose1\n(?:  \d.*\n)*)  again", r"\1  from 20", "cannot go on from 20"),
    ("two pictures of one name", ARCHER, r"^picture pose1_2 ", "picture pose1_1 ", "is already in line"),
    ("sprites that are not there", ARCHER, r"^(picture pose1_2 .*sprites )\w+", r"\1nothing", "names the sprites nothing"),
    ("a box that is not there", ARCHER, r"^(picture pose1_2 .*boxes )\w+", r"\1body999", "names the box body999"),
    ("a place out of reach", ARCHER, r"^picture pose3_1 .*?sprites", "picture pose3_1 at 200,0 sprites", "from -128 to 127"),
    ("a palette too high", ARCHER, r"palette \d", "palette 9", "from 0 to 7"),
    ("a tile behind the end of the sheet", ARCHER, r"^(  16 .*? )(\w+)/\d+", r"\1\2/99999", "has the tiles 0 to"),
    ("a sheet that is not there", ARCHER, r"^(  16 .*? )\w+/", r"\1XX_0000/", "there is no picture XX_0000"),
    ("a sprite of another size", ARCHER, r"^  16 ( *-?\d+ +-?\d+ )", r"  32 \1", "8 or 16"),
    ("a flip that is none", ARCHER, r"^(  16 .*/\d+)$", r"\1 q", "'q' is none of h, v, hv"),
    ("a word of no meaning", ARCHER, r"^film pose1$", "movie pose1", "'movie' is none of"),
    ("a part left out", ARCHER, r"^\[weapons\]$", "", "the part [weapons] is missing"),
    ("something of another bank", ARCHER, r"^  5 pose1_1$", "  5 enemies/ghoul:pose1_1", "can only name things in bank C3"),
    ("a box without its last edge", BOXES, r"^(body3 .*) +-?\d+$", r"\1", "LEFT TOP RIGHT BOTTOM"),
    ("a box twice", BOXES, r"^body4 ", "body3 ", "is already in line"),
)
RIGHT = (
    ("a longer film", ARCHER, r"^  5 pose1_1$", "  5 pose1_1\n  9 pose1_3", 3),
    ("a picture without a place", ARCHER, r"^picture pose3_1 at \S+", "picture pose3_1", -2),
    ("one sprite more", ARCHER, r"^(sprites pose1_1 .*\n)(.*\n)", r"\1\2\2", 8),
    ("another number of frames", ARCHER, r"^  5 pose1_1$", "  $30 pose1_1", 0),
)


def run(top):
    bad, size = 0, None

    def total(edit=None):
        if edit:
            path = figbuild.path_of(top, edit[1])
            with open(path, encoding="utf-8") as f:
                before = f.read()
            after, n = re.subn(edit[2], edit[3], before, count=1, flags=re.M)
            if not n:
                raise AssertionError("figure: no place for the edit: %s" % edit[0])
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(after)
        try:
            return sum(len(d) for d in figbuild.Tree(top).data.values())
        finally:
            if edit:
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(before)
    size = total()
    for edit in WRONG:
        try:
            total(edit)
            text = "taken"
        except B.FigureError as e:
            text = str(e)
        place = os.path.basename(figbuild.path_of(top, edit[1]))
        ok = edit[4] in text and (re.search(re.escape(place) + r":\d+: ", text) or "is missing" in text)
        bad += not ok
        if not ok:
            print("  NOT REFUSED as it should be: %s: %s" % (edit[0], text))
    for edit in RIGHT:
        try:
            grown = total(edit) - size
        except B.FigureError as e:
            grown = str(e)
        if grown != edit[4]:
            bad += 1
            print("  %s: %s, not %+d bytes" % (edit[0], grown, edit[4]))
    print("figure: %d wrong edits refused with file and line, %d right ones taken%s" % (len(WRONG), len(RIGHT), ", %d FAILED" % bad if bad else ""))
    return int(bool(bad))
