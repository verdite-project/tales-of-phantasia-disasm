"""What the generic tools ask the codec of the numbers (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import stattables as T              # noqa: E402

whole = True


def packed_blocks(top):
    import statstree                # it needs the list of the packed blocks, which the codecs load while they start
    return statstree.packed_blocks(top)


def edited_fields(address, _data, _tree):
    """No range holds an address of the ROM: the tables of the zones and of the shops count from the start of their lists."""
    return [] if any(address == a for a, _size in T.RANGES.values()) else None
