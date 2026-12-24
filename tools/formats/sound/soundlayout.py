"""Where the sound is in the ROM: tables, objects, the banks they fill."""
from snesdis.c816 import to_off

import packing
import soundrecords as R

DRIVER = 0xF3BA66
EFFECT_TABLE = 0xC0283D                                     # words, up to the table of songs
SONG_TABLE, SONG_ENTRY = 0xC02AB9, 5                        # packed song (3 bytes), list of samples
SAMPLE_TABLE, SAMPLES = 0xC02C4E, 0xFF
LISTS, RECORDS, RECORDS_END = 0xC02F4B, 0xC0360E, 0xC0458E
CUT = {0xE9: 2, 0xFD: 2}                                    # the last bytes of two samples, which their length does not count
NO_SONG = 0                                                 # the song that only loads the common samples
BANK = 0x10000
LAST_BANK, LAST_BANK_END = 0xFF, 0x42D1                     # other data follows there
SONG_BUFFER = 0x1E80                                        # room for an unpacked song at 7F:D100


def number(rom, address, size):
    a = to_off(address)
    return int.from_bytes(rom[a:a + size], "little")


def block(rom, address, end):
    return rom[to_off(address):to_off(address) + end - address]


def song_starts(rom):
    """{song: address of its packed bytes}"""
    return {i: number(rom, SONG_TABLE + SONG_ENTRY * i, 3) for i in range(R.SONGS) if i != NO_SONG}


def list_starts(rom):
    return [number(rom, SONG_TABLE + SONG_ENTRY * i + 3, 2) - (LISTS & 0xFFFF) for i in range(R.SONGS)]


def effect_starts(rom):
    return [number(rom, EFFECT_TABLE + 2 * i, 2) - (RECORDS & 0xFFFF) for i in range(R.EFFECTS)]


def sample_starts(rom):
    """{sample: address}; numbers without a sample are left out"""
    all_ = {i: number(rom, SAMPLE_TABLE + 3 * i, 3) for i in range(SAMPLES)}
    return {i: a for i, a in all_.items() if a}


def sample_end(rom, n, address):
    return address + 3 * number(rom, address, 2) + CUT.get(n, 0)


def sample_records(rom):
    """{sample: head and blocks}"""
    return {n: block(rom, a, sample_end(rom, n, a)) for n, a in sample_starts(rom).items()}


def objects(rom):
    """[(name, address, end)] of the driver, the songs and the samples, by address."""
    out = [("driver", DRIVER, DRIVER + packing.unpack(rom, to_off(DRIVER))[1])]
    out += [("song_%02X" % i, a, a + packing.unpack(rom, to_off(a))[1]) for i, a in song_starts(rom).items()]
    out += [("sample_%02X" % i, a, sample_end(rom, i, a)) for i, a in sample_starts(rom).items()]
    return sorted(out, key=lambda x: x[1])


def tables(rom):
    return [("effect_table", EFFECT_TABLE, SONG_TABLE), ("song_table", SONG_TABLE, SAMPLE_TABLE), ("sample_table", SAMPLE_TABLE, LISTS),
            ("sample_lists", LISTS, RECORDS), ("effects", RECORDS, RECORDS_END)]


def windows(rom):
    """[(name of the built file, address, end)] of everything the codec builds."""
    return tables(rom) + objects(rom)


def banks(rom):
    """{bank: names of its objects}"""
    out = {}
    for name, a, _b in objects(rom):
        out.setdefault(a >> 16, []).append(name)
    return out


def room(bank):
    return LAST_BANK_END if bank == LAST_BANK else BANK
