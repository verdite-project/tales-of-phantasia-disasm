"""What the generic tools ask the codec of the persons and things (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import actortree as A               # noqa: E402

whole = True
START = {address: name for name, (address, _size, _label) in A.RANGES.items()}


def pointer_fields(rom):
    """The tiles of each pose: 24-bit addresses."""
    import actorpictures as P
    data, out = A.original(rom)["pictures"], []
    for n, start, end in P.records(data):
        if start:
            for i, (address, _turned, _w, _h) in enumerate(P.poses(data, start, end)):
                if address:
                    out.append((A.RANGES["pictures"][0] + start + P.HEAD + i * P.POSE, address, "pose %d of picture %d" % (i, n), "ptr24"))
    return out


def edited_fields(address, _data, tree):
    if address not in START:
        return None
    return A.pointers(os.path.join(tree, "actor")) if START[address] == "pictures" else []
