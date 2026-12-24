"""The rows of the world maps (docs/formats/packing.md): four maps of 256 rows with 128 metatiles, each row packed for itself.

The third pointer of a record of the worlds (CB:0000, +$0B) leads to a table of 256 words, the distances of the rows from the end of the table.
$FFFF: the row is the one of the map at ED:0000."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import packing_forms as F       # noqa: E402
from packing import PackError   # noqa: E402
from snesdis.c816 import to_off     # noqa: E402

RECORDS, STEP, ROWS_AT, COUNT = 0xCB0000, 24, 0x0B, 4
FIRST = 0xED0000                # the map whose rows the others take over
SIZE = 2 * F.WORLD_ROWS * F.ROW_WORDS


def addresses(rom):
    """The addresses of the four maps, the one the others need first."""
    at = to_off(RECORDS) + ROWS_AT
    out = [int.from_bytes(rom[at + STEP * i:at + STEP * i + 3], "little") for i in range(COUNT)]
    if FIRST not in out:
        raise PackError("no world map at ED:0000")
    return sorted(out, key=lambda a: (a != FIRST, a))


def unpack(rom, address, first=None):
    """-> (256 rows of 256 bytes, bytes used)"""
    start, used, rows = to_off(address), 2 * F.WORLD_ROWS, []
    for y in range(F.WORLD_ROWS):
        place = int.from_bytes(rom[start + 2 * y:start + 2 * y + 2], "little")
        if place == F.SAME_ROW:
            rows.append(first[256 * y:256 * y + 256])
            continue
        words, end = F.unpack_row(rom, start + 2 * F.WORLD_ROWS + place)
        rows.append(b"".join(w.to_bytes(2, "little") for w in words))
        used = max(used, end - start)
    return b"".join(rows), used


def pack(data, first=None):
    if len(data) != SIZE:
        raise PackError("a world map has %d bytes, not %d" % (SIZE, len(data)))
    table, rows = bytearray(), bytearray()
    for y in range(F.WORLD_ROWS):
        row = data[256 * y:256 * y + 256]
        if first is not None and row == first[256 * y:256 * y + 256]:
            table += F.SAME_ROW.to_bytes(2, "little")
            continue
        if len(rows) >= F.SAME_ROW:
            raise PackError("a world map needs more than 65,535 bytes")
        table += len(rows).to_bytes(2, "little")
        rows += F.pack_row([row[i] | row[i + 1] << 8 for i in range(0, 256, 2)])
    return bytes(table + rows)


def maps(rom):
    """[(address, unpacked bytes, length in the ROM)]"""
    out = []
    for a in addresses(rom):
        data, used = unpack(rom, a, out[0][1] if out else None)
        out.append((a, data, used))
    return out
