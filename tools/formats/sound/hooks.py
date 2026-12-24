"""What the generic tools ask the codec of the sound (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import soundlayout as L             # noqa: E402
from snesdis import profile         # noqa: E402

whole = True


def _fields(rom, name, data):
    """[(offset, target or (start of its range, offset there), form)] of the pointers in one of the tables."""
    def value(at, size):
        return int.from_bytes(data[at:at + size], "little")
    if name == "effect_table":
        return [(at, (L.RECORDS, value(at, 2) - (L.RECORDS & 0xFFFF)), "ptr16") for at in range(0, len(data), 2)]
    if name == "song_table":
        out = [(at, (value(at, 3), 0), "ptr24") for at in range(L.SONG_ENTRY, len(data), L.SONG_ENTRY)]     # song 0 has none
        return out + [(at + 3, (L.LISTS, value(at + 3, 2) - (L.LISTS & 0xFFFF)), "ptr16") for at in range(0, len(data), L.SONG_ENTRY)]
    if name == "sample_table":
        return [(at, (value(at, 3), 0), "ptr24") for at in range(0, len(data), 3) if value(at, 3)]
    return []


def pointer_fields(rom):
    return [(base + at, begin + offset, "sound: " + name, form) for name, base, end in L.tables(rom)
            for at, (begin, offset), form in _fields(rom, name, L.block(rom, base, end))]


def edited_fields(address, data, _tree):
    rom = profile.current().read_rom()
    for name, base, _end in L.tables(rom):
        if address == base:
            return _fields(rom, name, data)
    return []
