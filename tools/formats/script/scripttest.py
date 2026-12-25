"""Checks of the scripts and texts beyond the round trip.

    python tools/formats/script/scripttest.py errors                 script files that must be refused, with file and line, and some that must not
    python tools/formats/script/scripttest.py longer DIR             copies the asset tree to DIR; the first scene and some texts get longer there
    python tools/formats/script/scripttest.py mod [--build-dir D]    builds that tree with --mod and reads the ROM: every block, table and text where the pointers say
    python tools/formats/script/scripttest.py play [--build-dir D]   plays the game that `mod` has built and the original: the new scene in the village, its money, the menu

The asset tree itself is never changed.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (_ROOT, os.path.join(_ROOT, "tools"), os.path.dirname(HERE), HERE, os.path.join(os.path.dirname(HERE), "text")):
    if _p not in sys.path:
        sys.path.append(_p)

import packing                  # noqa: E402
import scriptcolours            # noqa: E402
import scriptfiles as F         # noqa: E402
import scriptrom as R           # noqa: E402
import textfiles                # noqa: E402
import textsmall                # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import to_off     # noqa: E402

MAIN = "on zone 0 a\n\nmain:\n%s\n    end\n\na:\n    end\n"
WRONG = [       # body of a script, line of the error in it, words of the message
    ("    walk 1, 2, 3", 4, "walk has 4 values"), ("    wlak 1, 2, 3, 4", 4, "no command"), ("    goto b", 4, "no label b"), ("    wait 5000000", 4, "too large"),
    ("    say\n    end", 5, "no text"), ('    say\n        "漢€"', 5, "no letter"), ('    say\n        "{nmae 1}"', 5, "not known"), ('    "abc"', 4, "without a command"),
    ("    v1 = 300", 4, "does not fit"), ("    v300 = 1", 4, "no variable"), ("    set_flag 512", 4, "512"), ("    wait:\n        1", 4, "cannot have rows"),
    ("    if v1 = 2 else a", 4, ""), ("    if v1 == 2", 4, "LABEL"), ("    if v1 == 2 and v2 == 3 or v3 == 1 else a", 4, "cannot be mixed"), ("    if v1 or v2 and v3 else a", 4, "cannot be mixed"), ("    set_flag door", 4, "door"), ("a:\n    end", 8, "in line 4 as well"), ("    colours 0, 5", 4, "address of the ROM"),
    ("    turn 1, north", 4, "north"), ("    v1 = (v2 + 3", 4, "too early"), ("    zone:\n    end", 5, "no rows"), ("\tset_flag $4214D0", 4, "address"),
    ("    set_flag 1 -> v3", 4, "system variable"), ("    wait 70000", 4, "-32768 to 32767"), ("    start_scene 142", 4, "0 to 141"), ("    go_map 548, 0, 1, 1, up", 4, "0 to 547"),
    ("    song 80, 0, 0", 4, "0 to 79"), ("    battle 372, 0", 4, "0 to 371"), ("    give_item 320, 1", 4, "1 to 319"), ("    learn 137", 4, "0 to 136"), ("    v255.w = 1", 4, "no variable"),
    ('    say\n        "{name 8}"', 5, "0 to 7"), ('    say\n        "{item 3002}"', 5, "has no text 3002"), ('    say\n        "{glyph 1632}"', 5, "0 to 1631"),
    ('    caption\n        "ABCDEFGHIJKLMNOP"', 5, "15 letters"),
]
NAMES = [("flag 1 = a\nflag 1 = b", 2), ("flag 1 = a\nflag 2 = a", 2), ("flag 512 = a", 1), ("flag 1 = v5", 1), ("flag 1 = gald", 1), ("flag 1 a", 1)]
RIGHT = ["    if v1 == 2 and map > 3 then a", "    v1.w = (v2.w + 3) * 4 - v3.w", '    say\n        "{name 1}{page}"\n        "0{number v99.w}"', "    zone:\n        1, 2, 0\n        3, 4, 0",
         "    test_flag 5 -> r1", "    colours 128, $4214D0"]


def try_script(top, body):
    path = os.path.join(top, F.file_name(0))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(MAIN % body)
    try:
        F.assemble(path, F.S.Names(), {3001})
    except F.FileError as e:
        return str(e)
    return None


def errors():
    bad = 0
    with tempfile.TemporaryDirectory() as top:
        for body, line, why in WRONG:
            said = try_script(top, body)
            if said is None or "%s:%d: " % (F.file_name(0), line) not in said or why not in said:
                print("%r: %s" % (body, said))
                bad += 1
        for body in RIGHT:
            said = try_script(top, body)
            if said:
                print("%r: %s" % (body, said))
                bad += 1
        for text, line in NAMES:
            with open(os.path.join(top, F.NAMES), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            try:
                F.names_of(top)
                said = "taken"
            except F.FileError as e:
                said = str(e)
            if "%s:%d: " % (F.NAMES, line) not in said:
                print("%r in names.txt: %s" % (text, said))
                bad += 1
        long = '    say\n        "%s"\n' % ("ABCDEFGH" * 4) * 500
        said = try_script(top, long.rstrip("\n"))
        if not said or "there is room for" not in said:
            print("a script of %d bytes: %s" % (len(long), said))
            bad += 1
    bad += colours()
    print("script errors: %d cases, %d wrong" % (len(WRONG) + len(RIGHT) + len(NAMES) + 2, bad))
    return int(bool(bad))


def colours():
    """A longer script in a build where the colours lie elsewhere: made-up linked images, in which bank 42 is 16 bytes farther on and bank DA 32 less."""
    C, rom = scriptcolours, profile.current().read_rom()

    def moved(address):
        return address + (0x10 if address >> 16 == 0x42 else -0x20)
    with tempfile.TemporaryDirectory() as top:
        F.extract(rom, os.path.join(top, "script"))
        for n in C.scripts():
            linked = bytearray(R.unpacked(rom)[n][0])
            for at, address in C.places(*R.unpacked(rom)[n]):
                linked[at:at + 3] = moved(address).to_bytes(3, "little")
            with open(os.path.join(top, C.image(n) + ".bin"), "wb") as f:
                f.write(linked)
        with open(os.path.join(top, "script", F.file_name(5)), "a", encoding="utf-8") as f:
            f.write("\nadded:\n    colours 16, $4210F0\n    colours 16, $4210D0\n    colours 16, $DA6028\n    end\n")
        built = F.build(os.path.join(top, "script"))[5]
        out = C.edited(5, os.path.join(top, "script"), top)
        good = [int.from_bytes(out[at:at + 3], "little") for at, _a in C.places(*built[:2])] == [moved(a) for _at, a in C.places(*built[:2])]
        good = good and len(out) == len(built[0]) and C.edited(7, os.path.join(top, "script"), top) is None
        good = good and C.moved(0x500010, {0x500000: 0x500000, 0x500020: 0x500040}) is None
    if not good:
        print("colours of a changed script in a build that moves them: wrong")
    return int(not good)


SCRIPT = 1                      # the village of the first map with control
TEXT_FOR_ALL = '    say\n        "THIS TEXT IS NEW"\n        "IT HAS 3 LINES"\n        "GALD {number gald}{page}"\n        "AND A SECOND PAGE"\n    wait_window\n    set_flag 511\n    gald += 500\n'


SCENE = '    begin_scene\n%s    end_scene\n' % TEXT_FOR_ALL
PLAY = """wait 100
press Start 4 200
press Start 4 30
press A 4 60
press A 4 26
press A 4 20
mash A 9100 8
wait 60
shot village
press X 4 70
shot menu
wait 4
"""


def replace(path, pattern, new, count=1):
    with open(path, encoding="utf-8") as f:
        text, n = re.subn(pattern, new, f.read(), count=count, flags=re.M)
    if not n:
        raise SystemExit("%s: nothing fits %s" % (path, pattern))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def longer(to):
    """Every person of the village says something new first; a menu word, an item, its description and the names at the end get longer.
    A line of the opening
    gets shorter: list and names keep their size there."""
    source = os.path.dirname(F.assets_dir())
    if not os.path.isdir(source):
        raise SystemExit("there is no asset tree: build once")
    if os.path.exists(to):
        if not os.path.isdir(os.path.join(to, "script")):
            raise SystemExit("%s exists and is no asset tree" % to)
        shutil.rmtree(to)
    shutil.copytree(source, to)
    replace(os.path.join(to, "script", F.file_name(SCRIPT)), r"^(person_\d+:\n)", lambda m: m[1] + TEXT_FOR_ALL, 0)
    replace(os.path.join(to, "script", F.file_name(SCRIPT)), r'(^    caption\n +".*"\n)', lambda m: m[1] + SCENE)
    short, long = os.path.join(to, "text", "short.txt"), os.path.join(to, "text", "long.txt")
    replace(short, r'^30000 ".*"$', '30000 "NEW STATUS"')
    replace(short, r'^3001 ".*"$', '3001 "A LONGER NAME"')
    replace(short, r'^30012 "', '30999 "ONE MORE NUMBER"\n30012 "')
    replace(long, r'^30000 ".*"$', '30000 "A NEW HEADING"')
    replace(long, r'^3000 "', '3000 "NEW WORDS IN FRONT. ')
    replace(os.path.join(to, "text", "opening.txt"), r'^1 +"[^"]+"', '1 "Boss"')
    replace(os.path.join(to, "text", "end.txt"), r'^(roll:\n)', lambda m: m[1] + '"A NEW LINE"\n')


COLOURS = (5, 7, 13)


def mod(build):
    tree, game = build + "-assets", profile.current()
    longer(tree)
    for n in COLOURS:                       # a longer script with addresses of colours; the colours change places as well
        with open(os.path.join(tree, "script", F.file_name(n)), "a", encoding="utf-8", newline="\n") as f:
            f.write("\nadded:\n    colours 16, $4210F0\n    colours 16, $DA6028\n    end\n")
    shutil.rmtree(build, ignore_errors=True)
    r = subprocess.run([sys.executable, "tools/build.py", "--build-dir", build, "--mod", "--map", "--assets", tree], cwd=_ROOT, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit("scripttest: the build failed\n" + (r.stdout + r.stderr)[-2500:])
    with open(os.path.join(build, game.name + ".sfc"), "rb") as f:
        new = f.read()
    with open(os.path.join(build, game.name + ".labels"), encoding="utf-8") as f:
        labels = {m[2]: int(m[1], 16) for m in re.finditer(r"^al ([0-9A-Fa-f]+) \.(\w+)", f.read(), re.M)}
    old, wrong, moved, colours, away = game.read_rom(), [], 0, 0, 0

    def place(address, label):              # a changed build also names every range of a codec by its old address
        return labels.get(label) or labels["__mod_%06X" % address]

    def pointer(at):
        return int.from_bytes(new[at:at + 3], "little")
    for i, ((_n, a, _m, b), built) in enumerate(zip(R.blocks(old), F.build(os.path.join(tree, "script")))):
        for k, was in enumerate((a, b)):
            now = pointer(to_off(R.TABLE) + 6 * i + 3 * k)
            moved += now != was
            block = bytearray(packing.unpack(new, to_off(now))[0])
            for at, address in scriptcolours.places(*built[:2]) if k == 0 else ():
                there = int.from_bytes(block[at:at + 3], "little")
                if new[to_off(there):][:32] != old[to_off(address):][:32]:
                    wrong.append("script %d: the colours of %06X are not at %06X" % (i, address, there))
                block[at:at + 3] = built[k][at:at + 3]
                colours, away = colours + 1, away + (there != address)
            if block != built[k]:
                wrong.append("script %d, %s: the block at %06X has other bytes" % (i, "texts" if k else "events", now))
    made = textfiles.build(old, os.path.join(tree, "text"))
    now = {label: place(a, label) for a, _e, _n, label in textfiles.ranges()}
    for a, _e, name, label in textfiles.ranges():
        at = to_off(now[label])
        if name != "opening_list" and new[at:at + len(made[name])] != made[name]:
            wrong.append("%s at %06X has other bytes" % (label, now[label]))
        moved += now[label] != a
    at, first = to_off(now["Text_OpeningList"]), now["Text_Opening"]
    lines = textfiles.C.pack_opening(textfiles.read(os.path.join(tree, "text"), "opening.txt")[0])[2]
    if [int.from_bytes(new[at + 2 * i:at + 2 * i + 2], "little") for i in range(len(lines))] != [(first + n) & 0xFFFF for n in lines]:
        wrong.append("the list of the opening names other places")
    # the instructions that name the tables, at the places where the original has them
    for label, sites in readers(old).items():
        for site in sites:
            if new[site:site + 2] != (now[label] & 0xFFFF).to_bytes(2, "little"):
                wrong.append("the instruction at offset %06X does not name %s" % (site, label))
    print("\n".join(wrong[:20]))
    print("scripttest mod: %d blocks and %d ranges read back, %d of them at another address; %d addresses of colours, %d of them changed; %d wrong" % (
        2 * R.COUNT, len(textfiles.ranges()), moved, colours, away, len(wrong)))
    return int(bool(wrong) or not moved)


def readers(old):
    """{label: [offsets of 16-bit operands]} of `lda table,x` and `lda table,y` in the banks whose code did not move."""
    out = {}
    for which in textsmall.SETS:
        for address, label in ((which.texts, ""), (which.ids, "Numbers"), (which.offsets, "Offsets")):
            word = (address & 0xFFFF).to_bytes(2, "little")
            sites = [m.start() + 1 for m in re.finditer(rb"[\xbd\xb9]" + re.escape(word), old[0x90000:0x9E000])]
            out["Text_" + which.name.capitalize() + label] = [0x90000 + s for s in sites]
    return out


def play(build):
    """The new scene comes when the player gets control for the first time, about 9,400 frames after power-on."""
    game, runs = profile.current(), []
    if not os.path.exists(os.path.join(build, game.name + ".sfc")):
        raise SystemExit("scripttest: no changed game in %s; `scripttest.py mod` with the same --build-dir makes it" % build)
    for name, rom in (("script_original", os.path.join(_ROOT, "baserom.sfc")), ("script_changed", os.path.join(build, game.name + ".sfc"))):
        out = os.path.join(build, "play", name)
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(out)
        with open(os.path.join(out, "play.inp"), "w", encoding="utf-8", newline="\n") as f:
            f.write(PLAY)
        runs.append((out, subprocess.Popen([sys.executable, "tools/emu/run.py", "--rom", rom, "--inputs", os.path.join(out, "play.inp"), "--name", name, "--out", out, "--no-apu",
                                            "--no-spc", "--quiet", "--shot-every", "20", "--watch", "7E14B3:2,7E1380:2,7E13C4:2,7E13CD:2,7E1502:1"], cwd=_ROOT)))
    gald, seen = [], []
    for out, process in runs:
        if process.wait():
            raise SystemExit("scripttest: the run in %s failed" % out)
        with open(os.path.join(out, "watch.tsv"), encoding="utf-8") as f:
            rows = [line.split() for line in f if not line.startswith("#")]
        gald.append(int(rows[-1][1], 16))
        seen.append(rows[-1])
        print("%s: last frame %s, map %s, money %d, flags 504 to 511 $%s; pictures in %s" % (os.path.basename(out), rows[-1][0], rows[-1][2], gald[-1], rows[-1][5], os.path.join(out, "shots")))
    good = gald[1] - gald[0] == 500 and int(seen[1][5], 16) & 0x80 and seen[0][2] == seen[1][2]
    print("scripttest play: %s" % ("the new scene ran: 500 more, flag 511 set, the same map" if good else "WRONG"))
    return int(not good)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("errors", "longer", "mod", "play"))
    ap.add_argument("to", nargs="?")
    ap.add_argument("--build-dir", default="build/script-mod")
    a = ap.parse_args()
    if a.command == "errors":
        return errors()
    if a.command == "longer":
        if not a.to:
            ap.error("longer needs a directory")
        return longer(a.to)
    build = os.path.join(_ROOT, a.build_dir)
    return mod(build) if a.command == "mod" else play(build)


if __name__ == "__main__":
    sys.exit(main())
