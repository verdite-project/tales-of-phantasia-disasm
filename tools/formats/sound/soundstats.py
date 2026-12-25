"""Counts of what the ROM holds (`cli.py stats`), for docs/formats/sound.md."""
import collections
import re

import packing
import soundbuild as B
import sounddriver as driver
import soundeffects as effects
import soundlayout as L
import soundrecords as records
import soundsamples as samples
import soundsong as song
from snesdis.c816 import fa, to_off
from soundevents import lines_of


def _events(text):
    """Counter of the events in a text of patterns."""
    out = collections.Counter()
    part = None
    for _where, line in lines_of(text, ""):
        if line.endswith(":"):
            part = line.split()[0]
        elif part and part != "track":
            out.update("note" if ":" in w else w.partition("=")[0] for w in line.split())
    return out


def _list(counter):
    return ", ".join("%s %d" % x for x in counter.most_common())


def show(rom):
    starts = L.song_starts(rom)
    blocks = {n: B.unpacked_song(rom, a) for n, a in starts.items()}
    texts = {n: song.decode(d) for n, d in blocks.items()}
    sizes = {n: len(d) - len(song.LEFT_OVER) for n, d in blocks.items()}
    ends = {name: b - a for name, a, b in L.objects(rom)}
    count = collections.Counter()
    for t in texts.values():
        count.update(_events(t))
    print("songs: %d, tracks %d, patterns %d; unpacked %d to %d bytes, together %d; packed %d" % (
        len(texts), sum(len(re.findall(r"^track", t, re.M)) for t in texts.values()), sum(len(re.findall(r"^p\w+:", t, re.M)) for t in texts.values()),
        min(sizes.values()), max(sizes.values()), sum(sizes.values()), sum(ends["song_%02X" % n] for n in texts)))
    print("events of songs: " + _list(count))
    blocks, start = driver.read_blocks(packing.unpack(rom, to_off(L.DRIVER))[0])
    print("program: %s; start $%04X; packed %d bytes" % (", ".join("$%04X-$%04X" % (a, a + len(d) - 1) for a, d in blocks), start, ends["driver"]))
    at, data = blocks[1]
    text = effects.decode(data[0x2610 - at:])
    print("effects of the sound CPU: %d, bytes %d with their table; events: %s" % (effects.COUNT, len(data) - (0x2610 - at), _list(_events(text))))

    recs = records.write_effects(L.block(rom, L.RECORDS, L.RECORDS_END), L.effect_starts(rom))
    kinds = collections.Counter(re.findall(r"^effect .*?: (\w+)", recs, re.M))
    print("effects of the main CPU: %d; %s; unused records %d" % (records.EFFECTS, _list(kinds), len(re.findall(r"^unused", recs, re.M))))
    data = L.sample_records(rom)
    sent = B.streams(records.read_effects(recs)[2], data)
    whole = [len(d) for n, d in data.items() if n not in sent]
    print("samples: %d, %d bytes; %d are sent as a whole (%d bytes), %d are streams (%d bytes)" % (
        len(data), sum(map(len, data.values())), len(whole), sum(whole), len(sent), sum(len(data[n]) for n in sent)))
    for kind, group in enumerate(records.RATES):
        mine = [n for n, (rate, _ring) in sent.items() if rate == samples.stream_rate(group)]
        size = sum(len(data[n]) - samples.HEAD for n in mine)
        print("  rate %d, %d bytes a frame, %d Hz, ring of %d blocks: %d streams, %.1f seconds" % (
            kind, group, samples.stream_rate(group), records.RINGS[kind], len(mine), size / group / samples.FRAMES))
    title = [(int(n, 16), int(g)) for n, g in re.findall(r"sample (\w+) rate (\d+)", re.search(r"^effect 127: .*\n(?:    .*\n)*", recs, re.M)[0]) if int(n, 16)]
    size = sum(len(data[n]) - samples.HEAD for n, _g in title)
    print("effect 127, the title song: %d pieces, %d samples, %d bytes, %.1f seconds; end inside a block: %s" % (
        len(title), len({n for n, _g in title}), size, sum((len(data[n]) - samples.HEAD) / g for n, g in title) / samples.FRAMES,
        ", ".join("%02X" % n for n, d in data.items() if (len(d) - samples.HEAD) % 9)))
    lists = records.write_lists(L.block(rom, L.LISTS, L.RECORDS), L.list_starts(rom), B.sizes(data))
    print("lists of samples: %d, unused %d" % (len(re.findall(r"^song", lists, re.M)), len(re.findall(r"^unused", lists, re.M))))
    print("banks:")
    for bank, names in L.banks(rom).items():
        a = min(x for n, x, _y in L.objects(rom) if n in names)
        b = max(y for n, _x, y in L.objects(rom) if n in names)
        kinds = collections.Counter(n.split("_")[0] for n in names)
        print("  %s-%s  %s; free %d" % (fa(a), fa(b - 1), _list(kinds), L.room(bank) - sum(ends[n] for n in names)))
