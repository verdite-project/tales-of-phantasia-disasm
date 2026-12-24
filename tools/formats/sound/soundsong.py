"""A song: the unpacked bytes <-> text (docs/formats/sound.md, "Songs").

    samples 24 1B 1D        the samples the song uses; nothing reads this list, sample_lists.txt decides
    tempo 60
    beat 24                 ticks of a beat for the main CPU: 24 or 48
    fixed 8 10              tracks that the command TRACK_TRANSPOSE leaves alone (drums)
    track 0: p1 p2 p2 p5
    p1:
        instrument=24 volume=100 c5:24,20,100 e5:24,20,100

A track is a list of patterns; one that is `off` stays silent. Patterns are laid out in the order of the file.
"""
import re

from soundevents import SoundError, at_place, fold, lines_of, number, read_events, write_events

TRACKS = 14
HEADERS, HEADER_SIZE, HEADER_COUNT = 0x23, 3, 15    # the fifteenth is empty in every song and not read
HEAD = HEADERS + HEADER_SIZE * HEADER_COUNT         # length of the head; the lists of patterns follow
SAMPLES, SAMPLE_COUNT = 0, 30
SAMPLES_END = b"\xfe\xff"
FLAGS, LENGTH, TEMPO = 0x1E, 0x20, 0x22
LONG_BEAT, ALWAYS = 0x80, 0x40
ACTIVE = 0x80
LIST_END = 0xFFFF
LEFT_OVER = b"\x49\x01"         # two bytes behind every song, which its length does not count and nothing reads
BEATS = {24: 0, 48: LONG_BEAT}


def _word(data, at):
    return data[at] | data[at + 1] << 8


def decode(s, title=""):
    """The unpacked bytes -> text."""
    if len(s) < HEAD or _word(s, LENGTH) != len(s) - len(LEFT_OVER) or s[-2:] != LEFT_OVER:
        raise SoundError("no song: its length or its end is not as expected")
    s = s[:-2]
    listed = s[:SAMPLE_COUNT]
    if SAMPLES_END in listed:
        k = listed.index(SAMPLES_END)
        if any(listed[k + 2:]):
            raise SoundError("bytes behind the end of the list of samples")
        listed = listed[:k]
    if not s[FLAGS] & ALWAYS:
        raise SoundError("flags $%02X" % s[FLAGS])
    lines = ["// " + title] if title else []
    lines += [" ".join(["samples"] + ["%02X" % n for n in listed]), "tempo %d" % s[TEMPO], "beat %d" % (48 if s[FLAGS] & LONG_BEAT else 24)]
    free = (s[FLAGS] & 0x3F) << 8 | s[FLAGS + 1]
    fixed = [str(t) for t in range(TRACKS) if not free >> t & 1]
    if fixed:
        lines.append(" ".join(["fixed"] + fixed))
    at, lists = HEAD, []
    for t in range(HEADER_COUNT):
        flag, start = s[HEADERS + 3 * t], _word(s, HEADERS + 3 * t + 1)
        if start != at or flag not in (0, ACTIVE):
            raise SoundError("track %d is not where it should be" % t)
        items = []
        while _word(s, at) != LIST_END:
            items.append(_word(s, at))
            at += 2
        at += 2
        if flag and not items:
            raise SoundError("track %d plays and has no pattern" % t)
        if items:
            lists.append((t, flag, items))
    order, body = [], []
    while at < len(s):
        order.append(at)
        words, at = at_place("pattern at +$%X" % at, write_events, s, at)
        body.append(words)
    names = {p: "p%d" % (i + 1) for i, p in enumerate(order)}
    played = {p for _t, _flag, items in lists for p in items}
    if played != set(names):
        raise SoundError("patterns that overlap, or that no track plays")
    for t, flag, items in lists:
        lines += ["", "track %d%s:" % (t, "" if flag else " off")] + fold([names[p] for p in items])
    for p, words in zip(order, body):
        lines += ["", names[p] + ":"] + fold(words)
    return "\n".join(lines) + "\n"


def encode(text, name="song"):
    """Text -> the unpacked bytes."""
    single, tracks, off, patterns, part = {}, {}, set(), {}, None        # part: the list of words that lines are added to
    for where, line in lines_of(text, name):
        words = line.split()
        head = re.fullmatch(r"track (\d+)( off)?:(.*)", line)
        start = re.fullmatch(r"(p\w+):(.*)", line)
        if head:
            t = int(head[1])
            if t >= TRACKS or t in tracks:
                raise SoundError("%s: tracks have the numbers 0 to %d, each once" % (where, TRACKS - 1))
            part = tracks[t] = [(where, w) for w in head[3].split()]
            if head[2]:
                off.add(t)
        elif start:
            if start[1] in patterns:
                raise SoundError("%s: a second pattern %s" % (where, start[1]))
            part = patterns[start[1]] = [(where, w) for w in start[2].split()]
        elif part is not None:
            part += [(where, w) for w in words]
        elif words[0] in ("samples", "tempo", "beat", "fixed") and words[0] not in single:
            base, low, high = {"samples": (16, 0, 0xFD), "tempo": (10, 1, 255), "beat": (10, 24, 48), "fixed": (10, 0, TRACKS - 1)}[words[0]]
            single[words[0]] = [number(w, low, high, "%s: %s" % (where, words[0]), base) for w in words[1:]]
            if words[0] in ("tempo", "beat") and len(words) != 2 or words[0] == "beat" and single["beat"][0] not in BEATS:
                raise SoundError("%s: want `tempo` with a number, `beat 24` or `beat 48`" % where)
        else:
            raise SoundError("%s: want samples, tempo, beat, fixed (each once), a track or a pattern, not %r" % (where, words[0]))
    if "tempo" not in single or "beat" not in single:
        raise SoundError("%s: want `tempo` and `beat`" % name)
    if not tracks:
        raise SoundError("%s: want a track" % name)
    listed = bytes(single.get("samples", []))
    if len(listed) > SAMPLE_COUNT:
        raise SoundError("%s: %d samples, at most %d" % (name, len(listed), SAMPLE_COUNT))
    if len(listed) < SAMPLE_COUNT:
        listed = (listed + SAMPLES_END).ljust(SAMPLE_COUNT, b"\0")[:SAMPLE_COUNT]
    free = 0x3FFF & ~sum(1 << t for t in set(single.get("fixed", [])))
    # patterns, then lists, whose size is known
    at = HEAD + sum(2 * len(tracks.get(t, [])) + 2 for t in range(HEADER_COUNT))
    places, body = {}, b""
    for key, words in patterns.items():
        places[key] = at + len(body)
        out = bytearray()
        for where, w in words[:-1]:
            if w == "next":
                raise SoundError("%s: something behind `next`" % where)
        for k, (where, w) in enumerate(words):
            out += at_place(where, read_events, [w])[:None if k == len(words) - 1 else -1]
        body += bytes(out) or read_events([])
    heads, lists = b"", b""
    for t in range(HEADER_COUNT):
        items = tracks.get(t, [])
        heads += bytes([ACTIVE if items and t not in off else 0]) + (HEAD + len(lists)).to_bytes(2, "little")
        for where, w in items:
            if w not in places:
                raise SoundError("%s: want names of patterns, not %r" % (where, w))
            lists += places[w].to_bytes(2, "little")
        lists += LIST_END.to_bytes(2, "little")
        if t in tracks and not items:
            raise SoundError("%s: track %d has no pattern" % (name, t))
    size = HEAD + len(lists) + len(body)
    if size > 0xFFFF:
        raise SoundError("%s: the song takes %d bytes" % (name, size))
    head = listed + bytes([BEATS[single["beat"][0]] | ALWAYS | free >> 8, free & 0xFF]) + size.to_bytes(2, "little") + bytes([single["tempo"][0]])
    return head + heads + lists + body + LEFT_OVER
