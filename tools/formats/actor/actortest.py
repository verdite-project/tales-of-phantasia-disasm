"""A game with changed persons and things, and what the codec refuses.

    python tools/formats/actor/actortest.py errors
    python tools/formats/actor/actortest.py mod [--build-dir build/actor-mod]

`mod` changes something in every file of assets/actor/, also lengths, builds with --mod and reads the new ROM the way the game does: the
pictures by their table and their 24-bit addresses, the animations by theirs, the lists by the names of the linker. All must be as the files
say, and the tiles of every pose must be those of the original. `errors` gives the codec what it must refuse, and looks for file and line
in the message. Both without the emulator.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (ROOT, os.path.join(ROOT, "tools"), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import actorpictures as P               # noqa: E402
import actortree as A                   # noqa: E402
from actorfile import ActorError        # noqa: E402
from snesdis import profile             # noqa: E402
from snesdis.c816 import to_off         # noqa: E402


def change(text, block, line, new):
    """The text with line `line` of a block (0 the head, then those below it) replaced; new None: taken out; a list: more lines."""
    lines = text.split("\n")
    at = next(i for i, l in enumerate(lines) if l.startswith(block + ":")) + line
    if new is None:
        del lines[at]
    else:
        lines[at:at + 1] = [new] if isinstance(new, str) else [lines[at]] + new
    return "\n".join(lines), at + 1


# file, block, line in it, new text (None: the line is taken out; a list: lines behind it)
CHANGES = [
    ("pictures.txt", "picture 0", 0, "picture 0: palette 5  size 1 2  shadow 2  depth 40"),
    ("pictures.txt", "picture 0", 1, "  actors/43_0000 16,32 1 2 hv"),
    ("pictures.txt", "picture 0", 2, ["  actors/40_A6F7 0,0 2 2 -", "  fighters/D5_4B84 0,0 1 1 h"]),
    ("pictures.txt", "picture 253", 1, None),
    ("animations.txt", "animation 0", 1, "  12 200"),
    ("animations.txt", "animation 0", 2, ["  13 7"]),
    ("animations.txt", "animation 29", 1, None),
    ("sprites.txt", "Swinging_Sprites0", 0, "Swinging_Sprites0: depth 50"),
    ("sprites.txt", "Swinging_Sprites0", 1, ["  -100 100 $1FF/7/3hv"]),
    ("sprites.txt", "Rock_Sprites0", 1, None),
    ("sprites.txt", "Flight_HeroSprites", 1, "  -128 127 $001/1/1"),
    ("numbers.txt", "Person_StepFrames", 1, "  99"),
    ("numbers.txt", "Circling_Path1", 24, "  -300 300 -7"),
]


def mod(build):
    game, tree, rom = profile.current(), build + "-assets", profile.current().read_rom()
    for d in (build, tree):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(os.path.dirname(A.assets_dir()), tree)
    for name, block, line, new in CHANGES:
        path = os.path.join(tree, "actor", name)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(change(text, block, line, new)[0])
    r = subprocess.run([sys.executable, "tools/build.py", "--build-dir", build, "--mod", "--map", "--assets", tree], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("actortest: the build failed\n" + (r.stdout + r.stderr)[-2000:])
    with open(os.path.join(build, game.name + ".sfc"), "rb") as f:
        new = f.read()
    with open(os.path.join(build, game.name + ".labels"), encoding="utf-8") as f:
        labels = {m[2]: int(m[1], 16) for m in re.finditer(r"^al ([0-9A-Fa-f]+) \.(\w+)", f.read(), re.M)}
    want, before, wrong, moved = A.build(os.path.join(tree, "actor")), A.original(rom), [], 0
    for name, (address, _size, label) in A.RANGES.items():
        at = labels.get(label) or labels["__mod_%06X" % address]
        moved += at != address
        got = new[to_off(at):to_off(at) + len(want[name])]
        if name == "pictures":
            shapes = {n: P.poses(got, s, e) for n, s, e in P.records(got) if s}
            asked = {n: P.poses(want[name], s, e) for n, s, e in P.records(want[name]) if s}
            for n in asked:
                for i, (g, w) in enumerate(zip(shapes[n], asked[n])):
                    size = max(32, 0x80 * w[2] * w[3])
                    if g[1:] != w[1:] or new[to_off(g[0]):][:size] != rom[to_off(w[0]):][:size]:
                        wrong.append("picture %d, pose %d" % (n, i))
        elif got != want[name]:
            wrong.append(name)
    changed = sum(want[n] != before[n] for n in want)
    print("\n".join(wrong[:20]))
    print("actortest mod: %d changes in %d files, %d ranges differ, %d lie elsewhere, %d wrong" % (len(CHANGES), len(A.FILES), changed, moved, len(wrong)))
    return int(bool(wrong) or changed != 8 or len({c[0] for c in CHANGES}) != len(A.FILES))


# the same, and the words that the message must hold behind file and line
BAD = [
    ("pictures.txt", "picture 5", 0, "picture 0: palette 5  size 1 2  shadow 1  depth 37", "twice"),
    ("pictures.txt", "picture 0", 0, "picture 7: palette 5  size 1 2  shadow 1  depth 37", "the first"),
    ("pictures.txt", "picture 0", 0, "picture 0: palette 8  size 1 2  shadow 1  depth 37", "palette"),
    ("pictures.txt", "picture 0", 0, "picture 0: palette 1  size 1 2  shadow 4  depth 37", "shadow"),
    ("pictures.txt", "picture 0", 0, "picture 0: color 1  size 1 2  shadow 1  depth 37", "begins with"),
    ("pictures.txt", "picture 0", 1, "  actors/43_0001 16,32 1 2 -", "no sheet"),
    ("pictures.txt", "picture 0", 1, "  actors/43_0000 17,32 1 2 -", "no corner"),
    ("pictures.txt", "picture 0", 1, "  actors/43_0000 256,32 1 2 -", "no corner"),
    ("pictures.txt", "picture 0", 1, "  actors/43_0000 0,9999 1 2 -", "no corner"),
    ("pictures.txt", "picture 0", 1, "  actors/43_0000 240,496 1 3 -", "last tile"),
    ("pictures.txt", "picture 0", 1, "  actors/43_0000 16,32 0 2 -", "together"),
    ("pictures.txt", "picture 0", 1, "  actors/43_0000 16,32 1 2 x", "one of"),
    ("pictures.txt", "picture 0", 1, "  16,32 1 2 -", "come first"),
    ("pictures.txt", "picture 254", 0, ["  actors/43_0000 16,32 1 2 -"], "no poses"),
    ("animations.txt", "animation 0", 1, "  300 5", "pose"),
    ("animations.txt", "animation 0", 1, "  3 256", "frames"),
    ("animations.txt", "animation 0", 1, "  on 99", "go on with"),
    ("animations.txt", "animation 0", 1, "  end sideways", "the end"),
    ("animations.txt", "animation 3", 0, "animation 4:", "must stand"),
    ("sprites.txt", "Swinging_Sprites0", 0, "Swinging_Sprites0:", "depth"),
    ("sprites.txt", "Swinging_Sprites0", 0, "Swinging_Sprites9: depth 3", "no list"),
    ("sprites.txt", "Swinging_Sprites0", 1, "  0 0 $200/1/2", "tile"),
    ("sprites.txt", "Swinging_Sprites0", 1, "  0 40000 $000/1/2", "y must"),
    ("sprites.txt", "Flight_HeroSprites", 1, None, "must have 12"),
    ("sprites.txt", "Flight_HeroSprites", 1, "  128 0 $000/1/2", "x must"),
    ("numbers.txt", "Person_StepFrames", 1, "  256", "frames"),
    ("numbers.txt", "Person_StepFrames", 1, "  many", "number"),
    ("numbers.txt", "Circling_Path1", 1, "  1 2", "2 words"),
]


def errors():
    data, top, bad = A.original(profile.current().read_rom()), os.path.join(ROOT, "build", "actor-errors"), 0
    os.makedirs(top, exist_ok=True)
    texts = {name: show(data) for name, (show, _read) in A.FILES.items()}
    for name, block, line, new, words in BAD:
        path = os.path.join(top, name)
        text, at = change(texts[name], block, line, new)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        try:
            A.build(top, [name])
            print("%s, %s: %r was taken" % (name, block, new))
            bad += 1
        except ActorError as e:
            m = re.match(re.escape(path.replace("\\", "/")) + r", line (\d+): ", str(e))
            if not m or words not in str(e) or abs(int(m[1]) - at) > (20 if words == "must have 12" else 1000 if words == "twice" else 1):
                print("%s, line %d: the message is %s" % (name, at, e))
                bad += 1
    print("actortest errors: %d of %d wrong files are refused with file and line" % (len(BAD) - bad, len(BAD)))
    for name in A.FILES:
        path = os.path.join(top, name)
        with open(path, "w", encoding="utf-8"):
            pass
        try:
            A.build(top, [name])
            print("%s: an empty file was taken" % name)
            bad += 1
        except ActorError as e:
            if not str(e).startswith(path.replace("\\", "/")) or "missing" not in str(e):
                print("%s, empty: the message is %s" % (name, e))
                bad += 1
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("mod", "errors"))
    ap.add_argument("--build-dir", default="build/actor-mod")
    a = ap.parse_args()
    return errors() if a.command == "errors" else mod(os.path.join(ROOT, a.build_dir))


if __name__ == "__main__":
    sys.exit(main())
