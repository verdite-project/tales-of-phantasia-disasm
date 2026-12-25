"""What the generic tools ask the codec of the texts (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import textcredits as C             # noqa: E402

whole = True


def _fields(data):
    """The list of the opening holds addresses. The offsets of the numbered texts count from the start of the texts and are none."""
    words = [int.from_bytes(data[i:i + 2], "little") for i in range(0, len(data) - 2, 2)]
    return [(2 * i, w) for i, w in enumerate(words)]


def pointer_fields(rom):
    at = C.LIST & 0x3FFFFF
    return [(C.LIST + i, C.LIST & 0xFF0000 | w, "text: opening", "ptr16") for i, w in _fields(rom[at:at + C.LINES - C.LIST])]


def edited_fields(address, data, _tree):
    if address != C.LIST:
        return []
    first = min(w for _i, w in _fields(data))
    return [(i, (C.LINES, w - first), "ptr16") for i, w in _fields(data)]
