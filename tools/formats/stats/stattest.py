"""A game with changed numbers, and what the codec refuses.

    python tools/formats/stats/stattest.py errors
    python tools/formats/stats/stattest.py mod [--build-dir build/stats-mod]

`mod` changes one number or list in every file of assets/stats/, builds with --mod and reads the new ROM: each changed field
must hold the new value at the place where the game reads it, and every other byte of these tables must be as before.
`errors` gives the codec what cannot be written. Both without the emulator.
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

import cli                              # noqa: E402
import packing                          # noqa: E402
import statstree as S                   # noqa: E402
import stattables as T                  # noqa: E402
from snesdis import profile             # noqa: E402
from snesdis.c816 import to_off         # noqa: E402
from statfile import StatError          # noqa: E402

# file, record ("" the top of the file), field, new value, where it must stand: (table, offset, bytes)
CHANGES = [
    ("monsters.toml", "monster 1", "hp", 4321, (T.MONSTERS, 0x02, 2)),
    ("monsters.toml", "monster 176", "againstDeath", 17, (T.MONSTERS, 175 * 0x3C + 0x27, 1)),
    ("groups.toml", "group 0", "flags", 1, None),
    ("things.toml", "thing 1", "price", 70000, ("things", 0, 3)),
    ("things.toml", "thing 319", "against3", 2, ("things", 318 * 0x23 + 0x17, 1)),
    ("arts.toml", "art 1", "tp", 9, ("art_costs", 0, 1)),
    ("spells.toml", "spell 1", "castFrames", 200, ("cast_frames", 0, 1)),
    ("members.toml", "", "speeds", [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11], ("member_speeds", 0, 2)),
    ("uses.toml", "", "targets", [1] + [0] * 16, ("target_kinds", 0, 1)),
    ("encounters.toml", "set 0", "groups", [9], ("encounter_sets", 0, 2)),
    ("shops.toml", "shop 0", "things", [319], ("shop_lists", 0, 2)),
]


def edit(text, record, field, value):
    """The text with another value for a field of a record; the field is added when it was 0 and so did not stand there."""
    if record:
        kind, number = record.split()
        head = re.search(r"^\[\[%s\]\]\nnumber = %s\n" % (kind, number), text, re.M)
        begin = head.end()
        end = text.find("\n[[", begin) % (len(text) + 1)
    else:
        begin, end = text.index("\n\n"), len(text)
    body = text[begin:end]
    line = "%s = %s\n" % (field, value)
    body, n = re.subn(r"^%s = (\[[^\]]*\]|.*)\n?" % field, lambda _m: line, body, count=1, flags=re.M)
    return text[:begin] + (body if n else line + body) + text[end:]


def tables(rom, labels):
    """{name: bytes}: the tables where the linker put them, the packed blocks unpacked. A name that no other file uses is not among the
    labels; a changed build gives such a place the name __mod_ with its old address."""
    out = {n: rom[to_off(labels.get(cli.LABELS[n]) or labels["__mod_%06X" % a]):][:size] for n, (a, size) in T.RANGES.items()}
    out.update({name: packing.unpack(rom, to_off(labels["Packed_Block%04d" % n]))[0] for n, name in T.BLOCKS.items()})
    return out


def mod(build):
    game, tree = profile.current(), build + "-assets"
    for d in (build, tree):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(os.path.dirname(S.assets_dir()), tree)
    for name, record, field, value, _place in CHANGES:
        path = os.path.join(tree, "stats", name)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        new = edit(text, record, field, value)
        if new == text:
            raise SystemExit("stattest: %s %s: %s did not change" % (name, record, field))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
    r = subprocess.run([sys.executable, "tools/build.py", "--build-dir", build, "--mod", "--map", "--assets", tree], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("stattest: the build failed\n" + (r.stdout + r.stderr)[-2000:])
    with open(os.path.join(build, game.name + ".sfc"), "rb") as f:
        rom = f.read()
    with open(os.path.join(build, game.name + ".labels"), encoding="utf-8") as f:
        labels = {m[2]: int(m[1], 16) for m in re.finditer(r"^al ([0-9A-Fa-f]+) \.(\w+)", f.read(), re.M)}
    found, before = tables(rom, labels), S.original(game.read_rom())
    want = S.build(os.path.join(tree, "stats"))
    wrong = [n for n in want if found[n] != want[n]]
    for name, record, field, value, place in CHANGES:
        if place:
            table, at, size = place
            got = int.from_bytes(found[table][at:at + size], "little")
            value = value[0] if isinstance(value, list) else value << 4 | before[table][at] & 15 if field == "against3" else value
            if got != value:
                wrong.append("%s %s: %s is %d and not %d" % (name, record, field, got, value))
    alike = [n for n in ("masterable", "pairs", "learn_arts", "learn_spells", "spell_costs", "spell_kinds", "experience", "witch_powers") if found[n] != before[n]]
    print("\n".join(wrong + ["%s changed" % n for n in alike]))
    differ = sum(a != b for n in found for a, b in zip(found[n], before[n]))
    print("stattest mod: %d fields changed in %d files, %d bytes of the tables differ, %d wrong" % (len(CHANGES), len(T.FILES), differ, len(wrong) + len(alike)))
    return int(bool(wrong or alike) or len({c[0] for c in CHANGES}) != len(T.FILES))


BAD = [
    ("monsters.toml", "monster 1", "hp", 65536), ("monsters.toml", "monster 1", "hq", 1), ("things.toml", "thing 1", "blowRest", -129),
    ("things.toml", "thing 1", "against0", 16), ("groups.toml", "group 0", "enemies", []), ("arts.toml", "art 1", "parts", [1, 2]),
    ("spells.toml", "spell 77", "castFrames", 1), ("members.toml", "", "speeds", [1]), ("uses.toml", "", "targets", [9] * 17),
    ("encounters.toml", "set 0", "groups", [1] * 9), ("encounters.toml", "set 1", "limits", [3, 2, 1]), ("shops.toml", "shop 0", "things", [1] * 300),
    ("shops.toml", "shop 0", "number", 1), ("monsters.toml", "monster 1", "loot1", 320), ("monsters.toml", "monster 1", "spell1", 77),
    ("monsters.toml", "monster 1", "nameNumber", 174), ("things.toml", "thing 1", "use", 60), ("things.toml", "thing 1", "use", 180), ("things.toml", "thing 1", "kind", 13),
]


def errors():
    rom, top = profile.current().read_rom(), os.path.join(ROOT, "build", "stats-errors")
    data, bad = S.original(rom), 0
    os.makedirs(top, exist_ok=True)
    for name, record, field, value in BAD:
        path = os.path.join(top, name)
        text = T.FILES[name][0](data)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(re.sub(r"number = 0\n", "number = 1\n", text, count=1) if field == "number" else edit(text, record, field, value))
        try:
            S.build(top, [name])
            print("%s: %s %s = %s was taken" % (name, record, field, value))
            bad += 1
        except StatError:
            pass
    print("stattest errors: %d of %d wrong values are refused" % (len(BAD) - bad, len(BAD)))
    path = os.path.join(top, "uses.toml")
    text = T.FILES["uses.toml"][0](data)
    for what, raw, good in (("a mark in front (BOM)", b"\xef\xbb\xbf" + text.encode(), True), ("CRLF", text.replace("\n", "\r\n").encode(), True),
                            ("no UTF-8", text.encode() + b"\xff", False), ("nothing in it", b"", False)):
        with open(path, "wb") as f:
            f.write(raw)
        try:
            S.build(top, ["uses.toml"])
            taken = True
        except StatError as e:
            taken = path not in str(e)
        if taken != good:
            print("uses.toml, %s: %s" % (what, "taken" if taken else "refused"))
            bad += 1
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("mod", "errors"))
    ap.add_argument("--build-dir", default="build/stats-mod")
    a = ap.parse_args()
    return errors() if a.command == "errors" else mod(os.path.join(ROOT, a.build_dir))


if __name__ == "__main__":
    sys.exit(main())
