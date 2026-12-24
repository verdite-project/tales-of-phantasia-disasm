"""Checks of the codec of the sound beyond the round trip.

    python tools/formats/sound/selftest.py errors            edits that must be refused, and some that must not
    python tools/formats/sound/selftest.py edit DIR          copies the asset tree to DIR, makes a song longer and replaces a sample
    python tools/formats/sound/selftest.py play [--build-dir build/sound-edit]      builds that tree with --mod and plays it

`edit`: track 0 of song 05 gets a pattern of 64 notes in front; sample 39, which song 04 uses, becomes a shorter tone. `play` lets
both games run inputs/opening_songs.inp: until song 04 is loaded nothing may differ; song 04 has to play the same notes with the
new sample, and the samples behind it lie at other places; in song 05 the new notes have to come with the original's pitches for
them; song 06 has to play as before. The asset tree itself is never changed.
"""
import argparse
import contextlib
import io
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import soundbuild as B                  # noqa: E402
import soundlayout as L                 # noqa: E402
import soundmanifest as M               # noqa: E402
import soundsamples as samples          # noqa: E402
from snesdis import profile             # noqa: E402
from soundevents import SoundError      # noqa: E402

ROOT = profile.current().root
LONGER, REPLACED = "songs/05.txt", 0x39
STEPS = ("c4", "e4", "g4", "c5", "g4", "e4", "c4", "g3")
HALF_TONES = (0, 4, 7, 12, 7, 4, 0, -5)
BLOCKS, LOOP = 64, 32                   # of the new sample
WITHIN = 0.01                           # of the pitch: the table of the driver has whole numbers


# ---------------------------------------------------------------------------------- edits
def change(name, pattern, new):
    """An edit of a text file: the first match of the pattern is replaced."""
    def edit(tree):
        path = os.path.join(tree, *name.split("/"))
        with open(path, encoding="utf-8") as f:
            s, n = re.subn(pattern, lambda m: m.expand(new), f.read(), count=1, flags=re.M)
        if not n:
            raise AssertionError("%s: nothing matches %s" % (name, pattern))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
    return edit


def new_pattern(events, song=LONGER):
    """An edit that puts a pattern with these events in front of track 0."""
    def edit(tree):
        change(song, r"^track 0:", "track 0:\n    pnew")(tree)
        change(song, r"\Z", "\npnew:\n    " + events + "\n")(tree)
    return edit


def notes(count):
    """Notes of which no two are alike, so that packing cannot make them short."""
    return ["%s:8,%d,%d" % (STEPS[i % 8], 6 + i // 100 % 2, 127 - i % 100) for i in range(count)]


def phrase(count=64):
    words = notes(count)
    return "\n    ".join(["pan=64 volume=127 instrument=30"] + [" ".join(words[i:i + 8]) for i in range(0, count, 8)])


def new_wave(n, count, rate=samples.RATE):
    """An edit that replaces the values of a sample by a tone of that many blocks."""
    def edit(tree):
        pcm = [round(9000 * math.sin(math.pi * i / 16) + 3000 * math.sin(math.pi * i / 4)) for i in range(16 * count)]
        with wave.open(os.path.join(tree, "samples", "%02X.wav" % n), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(struct.pack("<%dh" % len(pcm), *pcm))
    return edit


def replace_sample(tree):
    new_wave(REPLACED, BLOCKS)(tree)
    change("samples/%02X.blocks" % REPLACED, r"^loop \d+", "loop %d" % LOOP)(tree)


def edit_tree(out):
    if os.path.exists(out):
        raise SystemExit("selftest: %s is there already" % out)
    if not os.path.isdir(M.assets_dir()):
        B.extract(profile.current().read_rom(), M.assets_dir())
    shutil.copytree(os.path.dirname(M.assets_dir()), out)
    new_pattern(phrase())(os.path.join(out, "sound"))
    replace_sample(os.path.join(out, "sound"))


# ---------------------------------------------------------------------------------- in the emulator
def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("%s failed:\n%s" % (" ".join(args), r.stdout[-3000:]))
    return r.stdout


def parts(rom, out):
    """{song: (all lines, key-ons without their frames)} of a run."""
    log = run("tools/formats/sound/portlog.py", rom, "inputs/opening_songs.inp", "--notes", "--out", out)
    songs, now = {}, None
    for line in log.split("\n"):
        m = re.search(r"== Sound_PlaySong (\w\w)", line)
        if m:
            now = songs.setdefault(int(m[1], 16), ([], []))
        if now:
            now[0].append(re.sub(r" from .*", "", line))
            if " slot " in line:
                now[1].append(line.split(None, 1)[1])
    return songs


def note(line):
    """(voice, slot, pitch)"""
    w = line.split()
    return int(w[1]), int(w[3], 16), int(w[5], 16)


def play(build_dir):
    tree = build_dir + "-tree"
    shutil.rmtree(os.path.join(ROOT, tree), ignore_errors=True)
    edit_tree(os.path.join(ROOT, tree))
    run("tools/build.py", "--build-dir", build_dir, "--mod", "--assets", tree)
    out = profile.current().output("sfc")
    with ThreadPoolExecutor(2) as pool:
        old, new = pool.map(parts, (profile.current().rom_path, os.path.join(build_dir, out)), (build_dir + "/log-old", build_dir + "/log-new"))
    bad = []

    def say(ok, text):
        print(("ok    " if ok else "FAIL  ") + text)
        if not ok:
            bad.append(text)
    before = [s for s in old if s not in (4, 5, 6)]
    say(all(old[s] == new[s] for s in before), "songs %s: the same commands and key-ons in the same frames" % ", ".join("%02X" % s for s in before))
    # it starts earlier, for the sample is shorter, and the game goes on at its own time
    both = min(len(old[4][1]), len(new[4][1]))
    say(both > 20 and [note(x) for x in old[4][1][:both]] == [note(x) for x in new[4][1][:both]], "song 04: the first %d key-ons have the same voice, slot and pitch" % both)
    used = sum(note(x)[1] == REPLACED for x in new[4][1])
    say(used > 0, "song 04: %d of them with the new sample" % used)

    def places(lines):
        return {int(w[2], 16): int(w[4] + w[3], 16) for w in map(str.split, lines) if w[1] == "SND_SAMPLE_BEGIN"}
    size = {}
    for k, folder in (("old", None), ("new", build_dir + "/assets/sound/sample_%02X.bin" % REPLACED)):
        if folder:
            with open(os.path.join(ROOT, folder), "rb") as f:
                size[k] = len(f.read())
        else:
            size[k] = len(L.sample_records(profile.current().read_rom())[REPLACED])
    a, b = places(old[4][0]), places(new[4][0])
    behind = [n for n in a if a[n] > a[REPLACED]]
    say(a.keys() == b.keys() and behind and all(b[n] == a[n] - (size["old"] - size["new"]) * (n in behind) for n in a),
        "song 04: %d samples lie %d bytes lower, the others where they were" % (len(behind), size["old"] - size["new"]))
    voiced = [note(x) for x in new[5][1] if note(x)[1] == 0x30]
    pitches = [n[2] for n in voiced if n[0] == voiced[0][0]][:64]
    right = len(pitches) == 64 and all(abs(p / pitches[0] / 2 ** (HALF_TONES[i % 8] / 12) - 1) < WITHIN for i, p in enumerate(pitches))
    say(right, "song 05: the 64 new notes in their pitches, on voice %d" % voiced[0][0])
    say(old[6][1][:40] == new[6][1][:40] and len(old[6][1]) >= 40, "song 06: its first 40 key-ons as before")
    return int(bool(bad))


# ---------------------------------------------------------------------------------- edits without the emulator
def copy_lines(name, pattern, times):
    """An edit that repeats the match."""
    return change(name, pattern, r"\g<0>" * times)


CASES = (       # what, edits, None = must build, else a word of the message
    ("nothing changed", (), None),
    ("a longer song", (new_pattern(phrase()),), None),
    ("a song over its buffer in work RAM", (new_pattern(phrase(3000)),), "buffer"),
    ("another sample, shorter", (replace_sample,), None),
    ("a sample that is too long for sound memory", (new_wave(REPLACED, 2500),), "behind their room"),
    ("a loop behind the end", (new_wave(REPLACED, 20),), "loop"),
    ("a stream with another rate", (new_wave(0x48, 200, 11025),), "values a second"),
    ("a longer stream", (new_wave(0x48, 1500, samples.stream_rate(150)),), None),
    ("a song without its samples", (change("sample_lists.txt", r"^song 05: .*", "song 05:"),), "start"),
    ("a sample that does not exist", (change("sample_lists.txt", r"^song 05: ", "song 05: 3C "),), "no sample"),
    ("a note that does not exist", (new_pattern("h4:8,8,100"),), "no event"),
    ("a value over its limit", (new_pattern("echo_volume=6"),), "between"),
    ("a pattern without a name", (change(LONGER, r"^track 0:", "track 0:\n    p999"),), "names of patterns"),
    ("an effect behind the last", (change("effects.txt", r"\Z", "effect 13E: play 00 priority 1\n"),), "numbers"),
    ("a longer script", (change("effects.txt", r"^    pitch ", "    wait 5   pitch "),), None),
    ("an effect of the sound CPU that is too long", (change("program_effects.txt", r"^    c", "    " + phrase(80).replace("\n", " ") + " c"),), "sound CPU"),
    ("a longer effect of the sound CPU", (copy_lines("program_effects.txt", r"^    .*\n", 2),), None),
    ("an instruction that does not exist", (change("program/song.s", r"^        mov ", "        mow "),), "sound CPU"),
)


def errors():
    rom, bad = profile.current().read_rom(), 0
    with tempfile.TemporaryDirectory() as tmp:
        base = os.path.join(tmp, "base")
        B.extract(rom, base)
        for what, edits, want in CASES:
            tree = os.path.join(tmp, "tree")
            shutil.rmtree(tree, ignore_errors=True)
            shutil.copytree(base, tree)
            for edit in edits:
                edit(tree)
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    B.build(rom, tree)
                got = None
            except SoundError as e:
                got = str(e).replace(tmp, "")
            ok = got is None if want is None else got is not None and want in got
            bad += not ok
            print("%s  %s: %s" % ("ok  " if ok else "FAIL", what, got or "builds"))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("errors", "edit", "play"))
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--build-dir", default="build/sound-edit")
    a = ap.parse_args()
    if a.command == "errors":
        return errors()
    if a.command == "play":
        return play(a.build_dir)
    if not a.dir:
        ap.error("edit needs a directory")
    edit_tree(a.dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
