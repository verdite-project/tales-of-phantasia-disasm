"""db/assets/sound.txt: which ranges of the ROM the codec of the sound builds."""
import os

import soundlayout as L
from snesdis import profile
from snesdis.c816 import fa

LABELS = {"driver": "Sound_DriverPacked", "effect_table": "Sound_EffectTable", "song_table": "Sound_SongTable", "sample_table": "Sound_SampleTable",
          "sample_lists": "Sound_SampleLists", "effects": "Sound_Effects"}


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "sound")


def label(name):
    return LABELS.get(name) or name[:1].upper() + name[1:]


def write(rom):
    path = os.path.join(profile.current().root, "db", "assets", "sound.txt")
    lines = ["# The sound, rebuilt by tools/formats/sound/cli.py from assets/sound/. What the ranges are: docs/formats/sound.md.",
             "# Written by `python tools/formats/sound/cli.py manifest`.",
             "!build {python} tools/formats/sound/cli.py build --build-dir {build}", ""]
    for name, a, b in L.windows(rom):
        lines.append("%s  +$%X  {build}/assets/sound/%s.bin  label=%s" % (fa(a), b - a, name, label(name)))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
