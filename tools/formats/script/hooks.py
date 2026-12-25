"""What the codec of the packed blocks asks this one (tools/formats/plugin.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packing                      # noqa: E402
import scriptfiles as F             # noqa: E402
import scriptrom as R               # noqa: E402
from snesdis import profile         # noqa: E402

whole = True


def packed_blocks(top):
    """{number: unpacked bytes} of the 100 blocks: events and texts of each script. Without files in the tree, those of the ROM."""
    rom, tree = profile.current().read_rom(), os.path.join(top, "script")
    numbers = R.blocks(rom)
    if not os.path.isfile(os.path.join(tree, F.file_name(0))):
        pairs = R.unpacked(rom)
    else:
        try:
            pairs = [built[:2] for built in F.build(tree)]
        except F.FileError as e:
            raise packing.PackError(str(e)) from None
    out = {}
    for (n, _a, m, _b), (events, texts) in zip(numbers, pairs):
        out[n], out[m] = events, texts
    return out


def source_blocks():
    """The numbers of the blocks that are written as source, because they hold addresses of the ROM"""
    import scriptcolours
    return scriptcolours.blocks()


def packings():
    """{name in the `overlay` lines: how it is packed} of the scripts that hold addresses of the ROM"""
    import scriptcolours
    return scriptcolours.packings()


def change_block(top, number, random):
    """For the test of the packed blocks: a change of the script that has this block."""
    script = next(i for i, (n, _a, m, _b) in enumerate(R.blocks(profile.current().read_rom())) if number in (n, m))
    path = os.path.join(top, "script", F.file_name(script))
    line = 'say\n        "%s"' % "".join(random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(24))
    with open(path, encoding="utf-8") as f:
        text = f.read()
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\nadded:\n    v1 = %d\n    %s\n    end\n" % (random.randrange(256), line))
