"""Enemies, groups, things, arts, spells, levels, encounters and shops as text (docs/formats/stats.md).

    python tools/formats/stats/cli.py extract  [--assets assets/stats]
    python tools/formats/stats/cli.py build    [--assets assets/stats] [--build-dir build/default]
    python tools/formats/stats/cli.py verify   [--build-dir build/default]   both, in a fresh directory, and the comparison with the ROM
    python tools/formats/stats/cli.py manifest                               write db/assets/stats.txt

`build` extracts missing files first and never changes one that is there. The enemies and their groups are packed
blocks: the codec `packed` takes them from here (hook packed_blocks).
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import stattables as T                  # noqa: E402
import statstree as S                   # noqa: E402
from snesdis import profile             # noqa: E402
from statfile import StatError          # noqa: E402

LABELS = {
    "witch_elements": "Battle_WitchElements", "summoner_elements": "Battle_SummonerElements", "witch_powers": "Battle_WitchPowers",
    "summoner_powers": "Battle_SummonerPowers", "target_kinds": "Thing_TargetKinds",
    "learn_arts": "Level_HeroArts", "learn_spells": "Level_HealerSpells", "masterable": "Level_Masterable", "pairs": "Level_Pairs",
    "experience": "Level_Experience", "art_costs": "Art_Costs", "member_speeds": "Member_Speeds", "things": "Things",
    "spell_costs": "Spell_Costs", "cast_frames": "Spell_CastFrames", "spell_kinds": "Spell_Kinds", "encounter_sets": "Encounter_Sets",
    "world_zones": "Encounter_WorldZones", "world_index": "Encounter_WorldIndex", "world_lists": "Encounter_WorldLists",
    "shop_index": "Shop_Index", "shop_lists": "Shop_Lists",
}
HEAD = """# Numbers of battles, things and shops, rebuilt by tools/formats/stats/cli.py from assets/stats/: docs/formats/stats.md.
# Written by `python tools/formats/stats/cli.py manifest`.
!build {python} tools/formats/stats/cli.py build --build-dir {build}

"""


def verify(rom, build_dir):
    top = os.path.join(build_dir, "verify", "stats")
    shutil.rmtree(top, ignore_errors=True)
    S.extract(rom, top)
    bad = S.compare(rom, S.build(top))
    size = sum(n for _a, n in T.RANGES.values())
    print("stats: %d ranges, %d bytes, and the packed blocks %s: %s" % (len(T.RANGES), size, " and ".join(map(str, T.BLOCKS)), "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "manifest"))
    ap.add_argument("--assets", default=S.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(profile.current().root, "build", "default"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            S.extract(rom, a.assets)
        elif a.command == "build":
            S.extract(rom, a.assets, only_missing=True)
            out = os.path.join(a.build_dir, "assets", "stats")
            os.makedirs(out, exist_ok=True)
            for name, data in S.build(a.assets).items():
                if name in T.RANGES:
                    with open(os.path.join(out, name + ".bin"), "wb") as f:
                        f.write(data)
        elif a.command == "verify":
            return verify(rom, a.build_dir)
        else:
            with open(os.path.join(profile.current().root, "db", "assets", "stats.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(HEAD + "".join("%02X:%04X  +$%X  {build}/assets/stats/%s.bin  label=%s\n" % (at >> 16, at & 0xFFFF, size, name, LABELS[name])
                                       for name, (at, size) in sorted(T.RANGES.items(), key=lambda r: r[1])))
    except StatError as e:
        print("stats: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
