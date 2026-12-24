"""The tree of asset files <-> the ranges of db/assets/sound.txt."""
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import packing
import sounddriver as driver
import soundlayout as L
import soundrecords as records
import soundsamples as samples
import soundsong as song
from snesdis.c816 import to_off
from soundevents import SoundError, at_place

WORKERS = 6
NO_SAMPLE, NO_SONG = b"\0\0\0", b"\xff\xff\0"      # what the tables have in the place of an address


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        raise SoundError("%s is missing" % path) from None


def _side_by_side(function, jobs):
    """[function(*job)] in several processes."""
    with ProcessPoolExecutor(min(WORKERS, os.cpu_count() or 1)) as pool:
        return list(pool.map(function, *zip(*jobs), chunksize=4))


def sizes(data):
    """{sample: bytes in sound memory}, a whole number of the groups in which they are sent"""
    return {n: len(d) // samples.GROUP * samples.GROUP for n, d in data.items()}


def streams(used, sizes):
    """{sample: (Hz, blocks of the ring buffer)} from what the effects play (read_effects)."""
    out = {}
    for n, plays in used.items():
        if n not in sizes:
            if n:               # effect 127 begins with sample 0, which does not exist: its script goes on with the next one
                raise SoundError("%s: there is no sample %02X" % (plays[0][1], n))
            continue
        kinds = {kind for kind, _where in plays}
        if len(kinds) > 1:
            raise SoundError("%s: sample %02X is sent at two rates" % (plays[-1][1], n))
        kind = kinds.pop()
        out[n] = samples.stream_rate(records.RATES[kind]), records.RINGS[kind]
    return out


# ---------------------------------------------------------------------------------- ROM -> files
def unpacked_song(rom, address):
    return packing.unpack(rom, to_off(address))[0]


def extract(rom, top):
    texts = {}
    unpacked = packing.unpack(rom, to_off(L.DRIVER))[0]
    texts["program_effects.txt"] = driver.extract(unpacked, os.path.join(top, "program"))
    texts["effects.txt"] = records.write_effects(L.block(rom, L.RECORDS, L.RECORDS_END), L.effect_starts(rom))
    data = L.sample_records(rom)
    texts["sample_lists.txt"] = records.write_lists(L.block(rom, L.LISTS, L.RECORDS), L.list_starts(rom), sizes(data))
    for n, a in L.song_starts(rom).items():
        texts["songs/%02X.txt" % n] = at_place("song %02X" % n, song.decode, unpacked_song(rom, a), "song %02X" % n)
    for name, text in texts.items():
        _write(os.path.join(top, name), text)
    sent = streams(records.read_effects(texts["effects.txt"])[2], data)
    os.makedirs(os.path.join(top, "samples"), exist_ok=True)
    _side_by_side(samples.write_files, [(os.path.join(top, "samples", "%02X" % n), d) + sent.get(n, (None, None)) for n, d in data.items()])


# ---------------------------------------------------------------------------------- files -> ROM
def _numbers(folder, pattern, wanted):
    """Refuses files that would silently do nothing, and a missing one."""
    if not os.path.isdir(folder):
        raise SoundError("%s is missing" % folder)
    seen = set()
    for f in sorted(os.listdir(folder)):
        m = re.fullmatch(pattern, f)
        if not m or int(m[1], 16) not in wanted:
            raise SoundError("%s: the game has no such number" % os.path.join(folder, f))
        seen.add(int(m[1], 16))
    if set(wanted) - seen:
        raise SoundError("%s: %02X is missing" % (folder, min(set(wanted) - seen)))


def read_songs(rom, top):
    """{song: unpacked bytes}"""
    folder, out = os.path.join(top, "songs"), {}
    wanted = L.song_starts(rom)
    _numbers(folder, r"([0-9A-F]{2})\.txt", wanted)
    for n in wanted:
        name = "songs/%02X.txt" % n
        out[n] = song.encode(_read(os.path.join(folder, "%02X.txt" % n)), name)
        if len(out[n]) > L.SONG_BUFFER:
            raise SoundError("%s: the song takes %d bytes, %d more than its buffer in work RAM" % (name, len(out[n]), len(out[n]) - L.SONG_BUFFER))
    return out


def read_samples(rom, top, sent):
    """{sample: bytes}"""
    folder, wanted = os.path.join(top, "samples"), L.sample_starts(rom)
    _numbers(folder, r"([0-9A-F]{2})\.(?:wav|blocks)", wanted)
    got = _side_by_side(samples.read_files, [(os.path.join(folder, "%02X" % n),) + sent.get(n, (None, None)) for n in wanted])
    out = {}
    for n, (data, changed) in zip(wanted, got):
        if changed:
            print("sound: sample %02X: %d of %d blocks are the nearest the format can do" % (n, changed, len(data) // samples.BLOCK), file=sys.stderr)
        out[n] = data
    return out


def pack_songs(rom, songs, others):
    """{song: packed bytes}. In a bank that would get too full songs are packed as short as possible, edited ones first, then those
    that gain most, until all fits. others: {name: bytes}."""
    out = dict(zip(songs, _side_by_side(packing.pack, [(d,) for d in songs.values()])))
    starts = L.song_starts(rom)
    for bank, names in L.banks(rom).items():
        inside = [int(n[5:], 16) for n in names if n.startswith("song_")]
        over = sum(len(others[n]) for n in names if n in others) + sum(len(out[n]) for n in inside) - L.room(bank)
        if over <= 0:
            continue
        tight = {n: packing.pack_tight(songs[n]) for n in inside}
        for n in sorted(inside, key=lambda n: (songs[n] == unpacked_song(rom, starts[n]), len(tight[n]) - len(out[n]))):
            if over > 0:
                over -= len(out[n]) - len(tight[n])
                out[n] = tight[n]
    return out


def build(rom, top):
    """-> {name of a built file: bytes}. A table holds the old address of each object: the build gives them the new ones
    (hooks.edited_fields)."""
    effects, effect_starts, used = records.read_effects(_read(os.path.join(top, "effects.txt")))
    sent = streams(used, L.sample_starts(rom))
    songs, data = read_songs(rom, top), read_samples(rom, top, sent)
    lists, list_starts = records.read_lists(_read(os.path.join(top, "sample_lists.txt")), sizes(data),
                                            {n: len(d) - len(song.LEFT_OVER) for n, d in songs.items()})
    out = {"sample_%02X" % n: d for n, d in data.items()}
    out["driver"] = packing.pack(driver.build(os.path.join(top, "program"), _read(os.path.join(top, "program_effects.txt"))))
    out.update({"song_%02X" % n: d for n, d in pack_songs(rom, songs, out).items()})
    # as long together as in the ROM, if they fit: then nothing behind them moves
    out["effects"], out["sample_lists"] = effects.ljust(L.RECORDS_END - L.LISTS - len(lists), b"\xff"), lists
    out["effect_table"] = b"".join(((L.RECORDS & 0xFFFF) + s).to_bytes(2, "little") for s in effect_starts)
    starts, sample_starts = L.song_starts(rom), L.sample_starts(rom)
    out["song_table"] = b"".join((starts[n].to_bytes(3, "little") if n in starts else NO_SONG) + ((L.LISTS & 0xFFFF) + s).to_bytes(2, "little")
                                 for n, s in enumerate(list_starts))
    out["sample_table"] = b"".join(sample_starts[n].to_bytes(3, "little") if n in sample_starts else NO_SAMPLE for n in range(L.SAMPLES))
    return out


def compare(rom, out):
    """Names of the ranges that differ from the ROM."""
    return [n for n, a, b in L.windows(rom) if out[n] != L.block(rom, a, b)]
