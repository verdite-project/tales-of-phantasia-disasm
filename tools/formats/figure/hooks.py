"""What the generic tools ask the codec of the figures (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import figbase as B             # noqa: E402

whole = False
_trees = {}


def _tree(top):
    """The files in top/figure, read once; or those of the ROM."""
    import figbuild
    folder = os.path.join(top, "figure")
    if folder not in _trees:
        _trees[folder] = figbuild.Tree(folder)
    return _trees[folder]


def pointer_fields(rom):
    import tempfile
    import figbuild
    with tempfile.TemporaryDirectory() as folder:
        figbuild.extract(rom, folder)
        tree = figbuild.Tree(folder)
    out = []
    for start, fields in tree.fields.items():
        for at, target, form in fields:
            out.append((start + at, target if isinstance(target, int) else target[0] + target[1], "figure", form))
    return out


def edited_fields(address, _data, tree):
    t = _tree(tree)
    return t.fields[address] if address in t.fields else None
