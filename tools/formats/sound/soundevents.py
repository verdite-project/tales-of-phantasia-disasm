"""Events of a track, in songs and in the effects of the sound CPU: bytes <-> text (docs/formats/sound.md, "Events").

    c5:24,20,100        note, ticks until the next event (0: at once), ticks it sounds, velocity
    volume=100          a value; volume=100,6 waits 6 ticks before the next event
    instrument=1B       a sample, in hexadecimal like all numbers of samples, songs and effects
    wait=12  loop  again=4  again=forever  bend=-16,2  echo=on ...

An event without a text form is an error: nothing is copied.
"""
import re


class SoundError(Exception):
    pass


NOTES = ("c", "c#", "d", "d#", "e", "f", "f#", "g", "g#", "a", "a#", "b")
WAIT, NEXT_TOO, LOOP, AGAIN, NEXT = 0x90, 0x91, 0x92, 0x93, 0xFD
CENTER = 0x40
# code: (name, kinds of the values in their order; w = wait, b = 0-255, s = value - $40, i = number of a sample, f = on or off)
EVENTS = {
    0x94: ("bend", "ws"), 0x95: ("tempo", "wb"), 0x96: ("instrument", "i"), 0x97: ("volume", "wb"), 0x98: ("expression", "wb"),
    0x99: ("pan", "wb"), 0x9A: ("nothing", "wb"), 0x9B: ("vibrato", "f"), 0x9C: ("vibrato_shape", "bbb"), 0xA2: ("tuning", "s"),
    0xA3: ("echo", "f"), 0xAA: ("echo_feedback", "bb"), 0xAD: ("surround", "b"), 0xAE: ("random_velocity", "f"),
    0xAF: ("envelope", "bb"), 0xB0: ("echo_volume", "b"), 0xB2: ("random_timing", "f"),
}
CODES = {name: (code, kinds) for code, (name, kinds) in EVENTS.items()}
LIMITS = {("echo_feedback", 1): 3, ("envelope", 0): 127, ("echo_volume", 0): 5}
NOTE = re.compile(r"([a-g]#?)(\d+):(\d+),(\d+),(\d+)")


def length(data, at):
    """Bytes of the event at data[at]."""
    c = data[at]
    if c < 0x80:
        return 4
    if c in (WAIT, AGAIN):
        return 2
    if c in (NEXT_TOO, LOOP, NEXT):
        return 1
    if c in EVENTS:
        return 1 + len(EVENTS[c][1])
    raise SoundError("event $%02X, which the program of the sound CPU does not have" % c)


def write_event(data, at):
    """Text of the event at data[at], which is not NEXT or NEXT_TOO."""
    c, n = data[at], length(data, at)
    if at + n > len(data):
        raise SoundError("the last event goes over the end")
    if c < 0x80:
        return "%s%d:%d,%d,%d" % (NOTES[c % 12], c // 12, *data[at + 1:at + 4])
    if c == LOOP:
        return "loop"
    if c == AGAIN:
        return "again=%s" % (data[at + 1] or "forever")
    if c == WAIT:
        return "wait=%d" % data[at + 1]
    name, kinds = EVENTS[c]
    values, wait = [], 0
    for kind, v in zip(kinds, data[at + 1:at + n]):
        if kind == "w":
            wait = v
        elif kind == "s":
            values.append("%+d" % (v - CENTER))
        elif kind == "i":
            values.append("%02X" % v)
        elif kind == "f" and v < 2:
            values.append("on" if v else "off")
        else:
            if v > LIMITS.get((name, len(values)), 255):
                raise SoundError("%s with the value %d" % (name, v))
            values.append(str(v))
    return name + "=" + ",".join(values + [str(wait)] * (wait > 0))


def number(text, low, high, what, base=10):
    try:
        n = int(text, base)
    except ValueError:
        raise SoundError("%s: %r is no number" % (what, text)) from None
    if not low <= n <= high:
        form = "%X" if base == 16 else "%d"
        raise SoundError(("%s: " + form + " is not between " + form + " and " + form) % (what, n, low, high))
    return n


def read_event(word):
    """Bytes of an event."""
    m = NOTE.fullmatch(word)
    if m:
        n = NOTES.index(m[1]) + 12 * int(m[2]) if m[1] in NOTES else 128
        if n > 0x7F:
            raise SoundError("%s is no note from c0 to g10" % word)
        return bytes([n] + [number(m[k], 0, 255, word) for k in (3, 4, 5)])
    if word == "loop":
        return bytes([LOOP])
    name, eq, value = word.partition("=")
    if eq and name == "wait":
        return bytes([WAIT, number(value, 0, 255, name)])
    if eq and name == "again":
        return bytes([AGAIN, 0 if value == "forever" else number(value, 1, 255, name)])
    if not eq or name not in CODES:
        raise SoundError("%r is no event" % word)
    code, kinds = CODES[name]
    values = value.split(",")
    want = len(kinds) - kinds.count("w")
    if not want <= len(values) <= len(kinds):
        raise SoundError("%r: want %d value(s)%s" % (word, want, " and perhaps a wait" if "w" in kinds else ""))
    waits = [number(v, 0, 255, "the wait of " + name) for v in values[want:]] or [0]
    out, k = [code], 0
    for kind in kinds:
        if kind == "w":
            out.append(waits[0])
            continue
        v = values[k]
        if kind == "s":
            out.append(CENTER + number(v, -CENTER, 255 - CENTER, name))
        elif kind == "i":
            out.append(number(v, 0, 255, name, 16))
        elif kind == "f" and v in ("on", "off"):
            out.append(int(v == "on"))
        else:
            out.append(number(v, 0, LIMITS.get((name, k), 255), name))
        k += 1
    return bytes(out)


def write_events(data, at):
    """-> (words, offset behind the events and their end)."""
    words = []
    while True:
        if at >= len(data):
            raise SoundError("events without an end")
        c = data[at]
        if c in (NEXT, NEXT_TOO):
            return words + ["next"] * (c == NEXT_TOO), at + 1
        words.append(write_event(data, at))
        at += length(data, at)


def read_events(words):
    """Bytes of the events with their end, which needs no word."""
    out = bytearray()
    for i, w in enumerate(words):
        if w == "next":                     # the other code for the end; the ROM has it nowhere
            if i != len(words) - 1:
                raise SoundError("something behind `next`")
            return bytes(out) + bytes([NEXT_TOO])
        out += read_event(w)
    return bytes(out) + bytes([NEXT])


def fold(words, width=116, indent="    "):
    lines, row = [], indent
    for w in words:
        if len(row) + len(w) + 1 > width and row.strip():
            lines.append(row.rstrip())
            row = indent
        row += w + " "
    return lines + ([row.rstrip()] if row.strip() else [])


def lines_of(text, name):
    """[(place in the file for a message, line)] without comments and empty lines."""
    out = []
    for no, line in enumerate(text.split("\n"), 1):
        line = line.partition("//")[0].strip()
        if line:
            out.append(("%s:%d" % (name, no), line))
    return out


def at_place(where, function, *args):
    """function(*args), with the place in the message of an error."""
    try:
        return function(*args)
    except SoundError as e:
        raise SoundError("%s: %s" % (where, e)) from None
