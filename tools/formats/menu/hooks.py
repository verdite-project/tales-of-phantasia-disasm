"""What the generic tools ask the codec of the menus (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import menutables                   # noqa: E402

whole = True


def edited_fields(address, _data, _tree):
    """No range holds an address of the ROM: texts have numbers, places count from the start of a tile map."""
    return [] if any(address == row[0] for row in menutables.ranges().values()) else None
