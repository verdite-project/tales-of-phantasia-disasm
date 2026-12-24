"""What the main CPU has about effects and samples: records and lists <-> text (docs/formats/sound.md, "Effects", "Lists of samples").

    effect 001: play 1D priority 64                 an effect of the sound CPU
    effect 000: script 02 priority 128              one that a script changes while it plays
        pitch 64 126 +512   loop 32   play 02   wait 3   again
    effect 062: stream D5 priority 128 delay 5 sample 67 rate 60
        wait 12   play 95 delay 2   sample 71 rate 60

    song 02: 31 start 3A 1B 1F 2B@5CA0 1D 42 51

Both files are in the order of the ROM; `unused` is a record or a list to which nothing points. A sample of a list lies in
sound memory behind the one before it, or at the address behind @.
"""
import re

from soundevents import SoundError, at_place, fold, lines_of, number

EFFECTS, SONGS = 0x13E, 0x51
PLAIN, SCRIPT, END = 0xFF, 0xFE, 0xFF
RATES = (78, 102, 150, 60, 30)              # bytes for each frame, for the kinds 0 to 4
RINGS = (104, 102, 100, 100, 100)           # blocks of the ring buffer, for the same
# commands of a script: name and kinds of the values (b = 0-255, s = signed word, h = hexadecimal)
SCRIPT_WORDS = (("play", "h"), ("pitch", "bbs"), ("pan", "bbs"), ("volume", "bbs"), ("until", "b"), ("wait", "b"), ("surround", "b"),
                ("release", ""), ("loop", "b"), ("again", ""), ("skip", ""), ("stop", ""))
STREAM_WORDS = {0xFE: "wait", 0xFD: "position", 0xFC: "play", 0xFB: "loop", 0xFA: "again"}
SAMPLE_BASE, SAMPLE_TOP = 0x8E83, 0xCFA8    # sound memory for the samples of a song; the ring buffers follow
COMMON_BASE = 0x6000
START, LIST_END = 0xFE, 0xFF


# ---------------------------------------------------------------------------------- effects
def _sample(slot, sample):
    return "sample %02X%s" % (sample, "" if slot == sample & 0xFF else " slot %02X" % slot)


def _rate(kind):
    if kind >= len(RATES):
        raise SoundError("rate %d of a stream" % kind)
    return "rate %d" % RATES[kind]


def _write_script(data, at):
    words = []
    while data[at] != END:
        c = data[at]
        if c >= len(SCRIPT_WORDS):
            raise SoundError("command %d of a script" % c)
        name, kinds = SCRIPT_WORDS[c]
        word = [name]
        at += 1
        for k in kinds:
            if k == "s":
                word.append("%+d" % int.from_bytes(data[at:at + 2], "little", signed=True))
                at += 1
            else:
                word.append(("%02X" if k == "h" else "%d") % data[at])
            at += 1
        words.append(" ".join(word))
    return words, at + 1


def write_record(data, at):
    """-> (head, lines of words, offset behind the record)."""
    number_, kind, priority = data[at:at + 3]
    if kind == PLAIN:
        return "play %02X priority %d" % (number_, priority), [], at + 3
    words = []
    if kind == SCRIPT:
        words, at = _write_script(data, at + 3)
        return "script %02X priority %d" % (number_, priority), words, at
    slot, sample, rate = data[at + 3], data[at + 4] | data[at + 5] << 8, data[at + 6]
    head = "stream %02X priority %d delay %d %s %s" % (number_, priority, kind, _sample(slot, sample), _rate(rate))
    at += 7
    while data[at] != END:
        c = data[at]
        if c == 0xFC:
            words.append("play %02X delay %d" % (data[at + 1], data[at + 2]))
            at += 3
        elif c == 0xFA:
            words.append("again")
            at += 1
        elif c in STREAM_WORDS:
            words.append("%s %d" % (STREAM_WORDS[c], data[at + 1]))
            at += 2
        else:
            words.append("%s %s" % (_sample(c, data[at + 1] | data[at + 2] << 8), _rate(data[at + 3])))
            at += 4
    return head, words, at + 1


def write_effects(data, starts):
    """data: all records; starts: offsets of the effects. A record without a number is `unused`."""
    names = {}
    for i, a in enumerate(starts):
        names.setdefault(a, []).append("%03X" % i)
    at, lines = 0, []
    while at < len(data):
        name = "effect " + " ".join(names.pop(at)) if at in names else "unused"
        try:
            head, words, at = write_record(data, at)
        except SoundError as e:
            if name != "unused":
                raise SoundError("%s: %s" % (name, e)) from None
            words, at = _write_script(data, at)     # one is a script without its first three bytes
            head = "commands"
        lines.append("%s: %s" % (name, head))
        lines += fold([w.replace(" ", "\0") for w in words])
    if names:
        raise SoundError("effects that start in the middle of a record: " + " ".join(sum(names.values(), [])))
    return "\n".join(lines).replace("\0", " ") + "\n"


class _Words:
    def __init__(self, words):
        self.words, self.at = words, 0

    def more(self):
        return self.at < len(self.words)

    def next(self, what="a word"):
        if not self.more():
            raise SoundError("%s is missing" % what)
        self.at += 1
        return self.words[self.at - 1]

    def value(self, what, low=0, high=255, base=10):
        return number(self.next("a value of " + what), low, high, what, base)

    def named(self, name, low=0, high=255, base=10):
        if self.next("`%s`" % name) != name:
            raise SoundError("want `%s`, not %r" % (name, self.words[self.at - 1]))
        return self.value(name, low, high, base)

    def sample(self, first):
        """what follows the word `sample` -> slot, sample (two bytes), rate"""
        n = self.value("sample", 0, 0xFFFF, 16)
        slot = n & 0xFF
        if self.words[self.at:self.at + 1] == ["slot"]:
            slot = self.named("slot", 0, 0xFF, 16)
        if slot >= 0xFA and not first:
            raise SoundError("sample %02X needs `slot` with a number below FA here, for $%02X is a command" % (n, slot))
        rate = self.named("rate")
        if rate not in RATES:
            raise SoundError("rate %d: want one of %s" % (rate, ", ".join(map(str, RATES))))
        return bytes([slot]) + n.to_bytes(2, "little") + bytes([RATES.index(rate)])


def _read_script(w):
    out = bytearray()
    names = {n: (c, kinds) for c, (n, kinds) in enumerate(SCRIPT_WORDS)}
    while w.more():
        name = w.next()
        if name not in names:
            raise SoundError("%r is no command of a script" % name)
        code, kinds = names[name]
        out.append(code)
        for k in kinds:
            if k == "s":
                out += w.value(name, -0x8000, 0x7FFF).to_bytes(2, "little", signed=True)
            else:
                out.append(w.value(name, 0, 255, 16 if k == "h" else 10))
    return bytes(out) + bytes([END])


def read_record(words):
    """-> (bytes, [(sample, rate)])."""
    w = _Words(words)
    kind = w.next("play, script or stream")
    if kind == "commands":
        return _read_script(w), []
    if kind not in ("play", "script", "stream"):
        raise SoundError("want play, script or stream, not %r" % kind)
    effect = w.value(kind, 0, 255, 16)
    priority = w.named("priority")
    used = []
    if kind == "play":
        if w.more():
            raise SoundError("something behind the priority: %r" % w.next())
        return bytes([effect, PLAIN, priority]), used
    if kind == "script":
        return bytes([effect, SCRIPT, priority]) + _read_script(w), used
    out = bytearray([effect, w.named("delay", 0, 0xFD), priority])
    if w.next("`sample`") != "sample":
        raise SoundError("want `sample` behind the delay")
    codes = {n: c for c, n in STREAM_WORDS.items()}
    name = "sample"
    while True:
        if name == "sample":
            part = w.sample(not used)
            used.append((part[1] | part[2] << 8, part[3]))
            out += part
        elif name == "play":
            out += bytes([codes[name], w.value(name, 0, 255, 16), w.named("delay")])
        elif name == "again":
            out.append(codes[name])
        elif name in codes:
            out += bytes([codes[name], w.value(name)])
        else:
            raise SoundError("%r is no command of a stream" % name)
        if not w.more():
            return bytes(out) + bytes([END]), used
        name = w.next()


def _blocks(text, name, kind, count, digits):
    """[(place, numbers, words)] of a file of `kind NUMBER: words` and `unused: words`; each number once."""
    out, seen = [], set()
    for where, line in lines_of(text, name):
        m = re.fullmatch(r"(?:%s((?: [0-9A-F]{%d})+)|unused):(.*)" % (kind, digits), line)
        if m:
            numbers = [int(x, 16) for x in (m[1] or "").split()]
            for n in numbers:
                if n >= count or n in seen:
                    raise SoundError("%s: want the numbers 0 to %X, each once" % (where, count - 1))
                seen.add(n)
            out.append((where, numbers, m[2].split()))
        elif out:
            out[-1][2].extend(line.split())
        else:
            raise SoundError("%s: want `%s` with a number first" % (where, kind))
    if len(seen) != count:
        raise SoundError("%s: %s %0*X is missing" % (name, kind, digits, min(set(range(count)) - seen)))
    return out


def read_effects(text, name="effects.txt"):
    """-> (records, offsets of the effects, {sample: (rate, place)})."""
    out, starts, used = b"", [0] * EFFECTS, {}
    for where, numbers, words in _blocks(text, name, "effect", EFFECTS, 3):
        for n in numbers:
            starts[n] = len(out)
        if numbers and words[:1] == ["commands"]:
            raise SoundError("%s: `commands` has no number of an effect" % where)
        data, samples = at_place(where, read_record, words)
        out += data
        for n, rate in samples:
            if numbers:
                used.setdefault(n, []).append((rate, where))
    return out, starts, used


# ---------------------------------------------------------------------------------- lists of samples
def write_lists(data, starts, sizes):
    """data: all lists; starts: offset of the list of each song; sizes: bytes of each sample in sound memory."""
    names = {}
    for i, a in enumerate(starts):
        names.setdefault(a, []).append("%02X" % i)
    at, lines = 0, []
    while at < len(data):
        name = "song " + " ".join(names.pop(at)) if at in names else "unused"
        words, places, after = [], [], COMMON_BASE if name == "song 00" else SAMPLE_BASE
        while data[at] != LIST_END:
            n, place = data[at], data[at + 1] | data[at + 2] << 8
            at += 3
            if n == START:
                places.append(place)
                words.append("start")
                continue
            if n not in sizes:
                raise SoundError("%s: there is no sample %02X" % (name, n))
            words.append("%02X" % n + ("" if place == after else "@%04X" % place))
            if place >= SAMPLE_BASE or name == "song 00":
                after = place + sizes[n]
        if any(p != after for p in places) or len(places) > 1:
            raise SoundError("%s: the word behind `start` is not the end of the samples" % name)
        at += 1
        lines += ["%s: %s" % (name, " ".join(words))]
    if names:
        raise SoundError("lists that start in the middle of another")
    return "\n".join(lines) + "\n"


def read_lists(text, sizes, songs, name="sample_lists.txt"):
    """songs: length of each song in sound memory. -> (lists, offset of the list of each song)."""
    out, starts, ends = bytearray(), [0] * SONGS, {}
    for where, numbers, words in _blocks(text, name, "song", SONGS, 2):
        common = 0 in numbers
        after, marks, low = COMMON_BASE if common else SAMPLE_BASE, [], COMMON_BASE
        for n in numbers:
            starts[n] = len(out)
        for w in words:
            if w == "start":
                if marks:
                    raise SoundError("%s: a second `start`" % where)
                marks.append(len(out) + 1)
                out += bytes([START, 0, 0])
                continue
            m = re.fullmatch(r"([0-9A-F]{2})(?:@([0-9A-F]{4}))?", w)
            if not m:
                raise SoundError("%s: want numbers of samples and `start`, not %r" % (where, w))
            n = int(m[1], 16)
            if n not in sizes:
                raise SoundError("%s: there is no sample %02X" % (where, n))
            place = int(m[2], 16) if m[2] else after
            if place > 0xFFFF:
                if numbers:
                    raise SoundError("%s: the samples go over the end of sound memory, behind their room ($%04X)" % (where, SAMPLE_TOP))
                place = 0               # in a list that nothing uses
            out += bytes([n]) + place.to_bytes(2, "little")
            if place >= SAMPLE_BASE or common:
                after = place + sizes[n]
            else:
                low = min(low, place)
                if numbers and place + sizes[n] > COMMON_BASE:
                    raise SoundError("%s: sample %02X at $%04X runs into the common samples at $%04X" % (where, n, place, COMMON_BASE))
        if numbers and after > (SAMPLE_BASE if common else SAMPLE_TOP):
            raise SoundError("%s: the samples end at $%04X in sound memory, %d bytes behind their room" % (
                where, after, after - (SAMPLE_BASE if common else SAMPLE_TOP)))
        if not marks and not common and numbers:
            raise SoundError("%s: want `start`: nothing else starts the song" % where)
        for a in marks:
            out[a:a + 2] = (after & 0xFFFF).to_bytes(2, "little")
        for n in numbers:
            ends[n] = low
        out.append(LIST_END)
    for n, size in songs.items():
        if 0x4000 + size > ends[n]:
            raise SoundError("songs/%02X.txt: the song ends at $%04X in sound memory, %d bytes behind its room" % (n, 0x4000 + size, 0x4000 + size - ends[n]))
    return bytes(out), starts
