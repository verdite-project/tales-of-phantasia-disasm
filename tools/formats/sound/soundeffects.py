"""The effects of the sound CPU: a table of offsets and events <-> text (docs/formats/sound.md, "Effects of the sound CPU").

    effect 5C: instrument=41 c5:10,8,127

The effects lie one behind the other in the order of their numbers.
"""
import re

from soundevents import SoundError, at_place, fold, lines_of, read_events, write_events

COUNT = 0xE3


def decode(data):
    """data: the table and the events."""
    at, lines = 2 * COUNT, []
    for i in range(COUNT):
        if data[2 * i] | data[2 * i + 1] << 8 != at - 2 * COUNT:
            raise SoundError("effect %02X of the sound CPU is not behind the one before it" % i)
        words, at = at_place("effect %02X of the sound CPU" % i, write_events, data, at)
        lines += ["effect %02X:" % i] + fold(words)
    if at != len(data):
        raise SoundError("%d bytes behind the last effect of the sound CPU" % (len(data) - at))
    return "\n".join(lines) + "\n"


def encode(text, name="program_effects.txt"):
    parts = []
    for where, line in lines_of(text, name):
        m = re.fullmatch(r"effect ([0-9A-F]{2}):(.*)", line)
        if m:
            if int(m[1], 16) != len(parts) or len(parts) == COUNT:
                raise SoundError("%s: want the effects 00 to %02X in their order, each once" % (where, COUNT - 1))
            parts.append([])
            line = m[2]
        elif not parts:
            raise SoundError("%s: want `effect 00:` first" % where)
        parts[-1] += [(where, w) for w in line.split()]
    if len(parts) != COUNT:
        raise SoundError("%s: want the effects 00 to %02X in their order, each once" % (name, COUNT - 1))
    table, body = b"", b""
    for words in parts:
        table += len(body).to_bytes(2, "little")
        for k, (where, w) in enumerate(words):
            out = at_place(where, read_events, [w])
            if w == "next" and k != len(words) - 1:
                raise SoundError("%s: something behind `next`" % where)
            body += out[:-1] if k < len(words) - 1 else out
        if not words:
            body += read_events([])
    return table + body
