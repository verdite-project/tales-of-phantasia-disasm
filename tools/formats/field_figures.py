"""The figures outside the battles: for each kind the pictures in bank CA, and the pixels of each.

    python tools/formats/field_figures.py

CA:A693 is a word for each of the 256 kinds: the start of its record, counted from CA:A693 itself (0: no such kind; the code reads the table with the number at +$08
of an object). A record has 6 bytes for the whole kind (C4:09F2, C6:016B: +0 and +1 to +$09 and +$0A of the object, a word that is multiplied by 16 to +$12, a byte to
+$0B, and a byte whose bit 0 asks for a shadow), then 6 bytes for each picture (C2:03F4, number at +$0C): the address of the pixels in 24 bits, a byte of flags and the
width and height in tiles of 16x16 (0: one tile of 8x8). Two pictures have the address 0. A record ends where the next one starts, the last one at CA:F24F, where bytes follow that make no picture.
"""

from __future__ import annotations

TABLE = 0xCAA693
KINDS = 256
END = 0xCAF24F
HEAD = 6
PICTURE = 6


def offset(address: int) -> int:
    return address & 0x3FFFFF if address >= 0xC00000 else 0x400000 | address & 0x3FFFFF


def records(rom: bytes):
    """(start, end) of each record, by address."""
    def word(a): return rom[offset(a)] | rom[offset(a) + 1] << 8
    starts = sorted({TABLE + v for v in (word(TABLE + 2 * k) for k in range(KINDS)) if v})
    return list(zip(starts, starts[1:] + [END]))


def pointer_fields(rom: bytes):
    """(address, target, why, form) of each address in the records."""
    for start, end in records(rom):
        for a in range(start + HEAD, end - PICTURE + 1, PICTURE):
            o = offset(a)
            if rom[o + 2]:
                yield a, rom[o] | rom[o + 1] << 8 | rom[o + 2] << 16, "field_figures", "ptr24"


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from snesdis import profile
    rom = profile.current().read_rom()
    recs = records(rom)
    odd = [(s, e) for s, e in recs if (e - s) % 6]
    found = list(pointer_fields(rom))
    banks = {}
    for a, t, _, _ in found:
        banks.setdefault(t >> 16, []).append(t & 0xFFFF)
    print(f"{len(recs)} records, {len(found)} pictures, first record {recs[0][0]:06X}, {len(odd)} of an odd length", *(f"{s:06X}-{e:06X}" for s, e in odd))
    for b, v in sorted(banks.items()):
        print(f"  {b:02X}: {len(v)} pictures, {min(v):04X} to {max(v):04X}")
