"""The program of the sound CPU: blocks -> source, source and effects -> blocks.

The main CPU sends a list of blocks (length, address, bytes; length 0 ends it, and its address is where the program
starts): tables, the program with the effects, the code that prepares the sound chip. The source is made from the ROM and
driver.map when the assets are extracted, and is then an asset like the others. The effects in it come from
program_effects.txt.
"""
import os
import shutil
import tempfile

import soundeffects as effects
import textfile
from snesdis.spc700 import asm, gensrc
from soundevents import SoundError

HERE = os.path.dirname(os.path.abspath(__file__))
AUTOMATIC = ("sub_", "loc_", "data_")
START, EFFECTS = "Driver_Start", "Effect_Offsets"
# the parts that are sent: first label, label behind it
PARTS = (("Vibrato_Wave", "Memory_Low"), (START, "Memory_High"), ("Driver_Init", None))
DATA = "effects_data.s"


def read_blocks(data):
    """-> ([(address, bytes)], start address)."""
    out, at = [], 0
    while True:
        n, dest = data[at] | data[at + 1] << 8, data[at + 2] | data[at + 3] << 8
        at += 4
        if n == 0:
            if at != len(data):
                raise SoundError("bytes behind the last block of the program of the sound CPU")
            return out, dest
        out.append((dest, data[at:at + n]))
        at += n


def image(data):
    """-> (address, bytes) of the program in sound memory; what is not sent is 0."""
    blocks, _start = read_blocks(data)
    base, out = blocks[0][0], b""
    for at, part in blocks:
        out = out.ljust(at - base, b"\0") + part
    return base, out


def _effect_source(data):
    return "".join("        .byte %s\n" % ", ".join("$%02X" % b for b in data[i:i + 16]) for i in range(0, len(data), 16))


def extract(data, outdir):
    """Writes the source -> text of the effects."""
    base, program = image(data)
    if os.path.isdir(outdir):
        shutil.rmtree(outdir)
    os.makedirs(outdir)
    shutil.copy(os.path.join(HERE, "spc700.inc"), outdir)
    labels, locs = gensrc.write(program, gensrc.Map(os.path.join(HERE, "driver.map")), outdir)
    auto = [n for n in list(labels.values()) + list(locs.values()) if n.lstrip("@").startswith(AUTOMATIC)]
    if auto:
        raise SoundError("driver.map lacks names for %s" % ", ".join(auto))
    path = os.path.join(outdir, "effects.s")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    syms = _assemble(outdir)[2]
    head, tail = text.index(EFFECTS + ":"), text.index("; Not sent.")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text[:head] + EFFECTS + ':\n        .include "%s"       ; made from program_effects.txt by the build\n\n' % DATA + text[tail:])
    return effects.decode(program[syms[EFFECTS] - base:syms["Memory_High"] - base])


def _assemble(srcdir):
    try:
        return asm.assemble(os.path.join(srcdir, "driver.s"))
    except asm.AsmError as e:
        raise SoundError("sound CPU: %s" % e) from None
    except OSError as e:
        raise SoundError("sound CPU: program/%s is missing or no file" % os.path.basename(e.filename)) from None


def build(srcdir, effect_text):
    """-> the list of blocks."""
    data = effects.encode(effect_text)
    if not os.path.isfile(os.path.join(srcdir, "driver.s")):
        raise SoundError("%s is missing" % os.path.join(srcdir, "driver.s"))
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "program")
        os.makedirs(work)
        for f in sorted(os.listdir(srcdir)):
            if os.path.isfile(os.path.join(srcdir, f)) and not f.startswith("."):
                with open(os.path.join(work, f), "w", encoding="utf-8", newline="\n") as out:
                    out.write(textfile.read(os.path.join(srcdir, f), SoundError))
        # the addresses of the effects count from the place behind their table
        with open(os.path.join(work, DATA), "w", encoding="utf-8", newline="\n") as f:
            f.write(_effect_source(data[:2 * effects.COUNT]) + "Effect_Data:\n" + _effect_source(data[2 * effects.COUNT:]))
        program, org, syms, _lst = _assemble(work)
    missing = [n for part in PARTS for n in part if n and n not in syms]
    if missing:
        raise SoundError("sound CPU: the label %s is missing" % missing[0])
    out = b""
    for first, behind in PARTS:
        a, b = syms[first], syms[behind] if behind else org + len(program)
        out += (b - a).to_bytes(2, "little") + a.to_bytes(2, "little") + program[a - org:b - org]
    return out + b"\0\0" + syms[START].to_bytes(2, "little")
