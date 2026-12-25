"""What cli.py prints about the scripts: numbers, users of flags and commands, and the page of the commands."""
import collections
import os

import scriptfiles as F
import scriptlang as S
import scriptrom as R
from snesdis import profile

PAGE = os.path.join(profile.current().root, "docs", "formats", "script-commands.md")


def decoded(rom):
    return [S.decode(*pair) for pair in R.unpacked(rom)]


def ops(script):
    return [x for x in script.items if isinstance(x, S.Op)]


def stats(rom, _what, _check):
    scripts = decoded(rom)
    all_ops = [op for s in scripts for op in ops(s)]
    kinds = collections.Counter(k for s in scripts for k, _n, _to in s.events)
    texts = [row for op in all_ops if S.is_text(S.COMMANDS[op.code]) for row in op.rows]
    sizes = [(len(e) + len(t), i) for i, (e, t) in enumerate(R.unpacked(rom))]
    print("%d scripts for %d maps, %d events of persons, %d of zones" % (len(scripts), sum(map(len, R.users(rom).values())), kinds[S.PERSON], kinds[S.ZONE]))
    print("%d commands, %d with rows; %d of the %d commands that exist are used" % (
        len(all_ops), sum(op.group for op in all_ops), len({op.code for op in all_ops} | ({S.STORE} if any(op.store for op in all_ops) else set())), len(S.COMMANDS)))
    print("not used: " + ", ".join("%02X %s" % (n, c.name) for n, c in sorted(S.COMMANDS.items()) if n not in {op.code for op in all_ops} and n != S.STORE))
    print("%d texts, %d lines" % (len(texts), sum(map(len, texts))))
    print("largest: " + ", ".join("script %d %d bytes" % (i, n) for n, i in sorted(sizes, reverse=True)[:4]) + "; the limit is %d" % R.LIMIT)
    colours = [i for i, s in enumerate(scripts) if any(isinstance(v, S.Address) for op in ops(s) for v in _numbers(op))]
    print("%d scripts name addresses of colours in the ROM: %s" % (len(colours), " ".join(map(str, colours))))
    return 0


def _tight(data):
    import packing
    return len(packing.pack_tight(data))


def room(rom, _what, _check):
    """What the packer of the build gains over the bytes of the ROM, bank by bank, and the free bytes of each script in RAM."""
    import multiprocessing
    import packed_list
    import packing
    from snesdis.c816 import to_off
    blocks = [b for b in packed_list.blocks(rom) if 0xE80000 <= b.address < 0xED0000]
    with multiprocessing.Pool(4) as pool:
        tight = pool.map(_tight, [packing.unpack(rom, to_off(b.address))[0] for b in blocks])
    gain = collections.Counter()
    for b, size in zip(blocks, tight, strict=True):
        gain[b.address >> 16] += b.size - size
    print("free for longer scripts, packed: " + ", ".join("bank $%X %d" % x for x in sorted(gain.items())))
    print("free in RAM, unpacked: " + " ".join("%d:%d" % (i, R.LIMIT - len(e) - len(t)) for i, (e, t) in enumerate(R.unpacked(rom))))
    return 0


def _numbers(op):
    def deep(x):
        if isinstance(x, (tuple, list)):
            for y in x:
                yield from deep(y)
        else:
            yield x
    return deep(op.rows)


def uses(rom, what, _check):
    count, where = collections.Counter(), collections.defaultdict(set)
    for i, s in enumerate(decoded(rom)):
        for op in ops(s):
            for n in [op.code] + ([S.STORE] if op.store else []):
                count[n] += 1
                where[n].add(i)
    for n, c in sorted(S.COMMANDS.items()):
        if not what or c.name in what or "%02X" % n in [w.upper() for w in what]:
            print("%02X %-16s %5d  %s" % (n, c.name, count[n], F.spans(where[n]) if what or len(where[n]) < 12 else "%d scripts" % len(where[n])))
    return 0


FLAG = {"set_flag": "set", "clear_flag": "cleared", "test_flag": "tested"}


def flags(rom, what, _check):
    table = collections.defaultdict(lambda: collections.defaultdict(set))
    for i, s in enumerate(decoded(rom)):
        for op in ops(s):
            c = S.COMMANDS[op.code]
            if c.name in FLAG:
                for row in op.rows:
                    table[row[0] if isinstance(row[0], int) else str(row[0])][FLAG[c.name]].add(i)
    names = S.Names(F.given_names()).name
    numbers = sorted((k for k in table if isinstance(k, int))) + sorted(k for k in table if isinstance(k, str))
    for n in numbers:
        if not what or str(n) in what:
            print("%-5s %-22s %s" % (n, names.get(("flag", n), ""), "; ".join("%s in %s" % (how, F.spans(table[n][how])) for how in FLAG.values() if table[n][how])))
    plain = [n for n in numbers if isinstance(n, int)]
    kinds = (("tested, but never set or cleared", {"tested"}), ("tested and cleared, but never set", {"tested", "cleared"}), ("set, but never tested", {"set"}),
             ("set and cleared, but never tested", {"set", "cleared"}), ("only cleared", {"cleared"}))
    print("%d flags of 512 in the scripts, %d numbers out of a variable" % (len(plain), len(numbers) - len(plain)))
    for text, how in kinds:
        print("%s: %s" % (text, F.spans([n for n in plain if {h for h in FLAG.values() if table[n][h]} == how]) or "none"))
    return 0


def handlers(rom, _what, _check):
    import scripthandlers
    return scripthandlers.main(rom)


HEAD = """# Commands of the event scripts

Made by `python tools/formats/script/cli.py docs` from `tools/formats/script/commands.txt`. The language and the interpreter: [script.md](../script.md); what may stand
in a text: [text.md](text.md). `python tools/formats/script/cli.py handlers` compares this table with the code of the handlers, `uses NAME` lists the scripts that have a command.

| "Goes on" | |
|---|---|
| next | the command behind it runs at once, in the same frame |
| waits | the command runs again in a later frame until it can go on |
| jumps | it can go on at another place |
| ends | nothing behind it is read |
| result | it sets the variable `result`; `-> r1` behind a command keeps it in r1, r2, r3 or r4 |

| Type of a value | |
|---|---|
| n | a number from -32768 to 32767, or a variable |
| person, chest, change, flag, skill, member | a number, a variable, or a name of `names.txt`; persons and members up to 255, skills up to 136, flags up to 511, chests up to 1023 |
| item | a number: 1 to 319; from 400 on key items, 400 to 420 have a name |
| scene, map, song, group | a number: scenes up to 141, maps up to 547 and 1024 to 1026 for the worlds, songs up to 79, groups of enemies up to 371 |
| dir | `up`, `right`, `down`, `left` (0 to 3), a number or a variable |
| colours | an address of the ROM: `$4214D0` |
| to | a label of the file |
| text | strings in the lines below, one for each line on the screen |
| variable | a variable |
| byte | a number from 0 to 255, no variable |

A name with `:` behind it takes rows of values, one in a line: the command runs once for each row. Commands that wait, jump or have a text cannot have rows; `change_map` can.

| No. | In a script file | Goes on | What it does |
|---|---|---|---|
"""


def page():
    out = HEAD
    for n, c in sorted(S.COMMANDS.items()):
        call = {1: "`v96 = v111.w - 1`", 2: "`v96++`", 3: "`v96--`", 7: "`if v96 == 3 and v97 else L5`"}.get(n)
        if call is None:
            call = "`%s`" % " ".join([c.name] + [", ".join(name if kind == "n" else "%s:%s" % (name, kind) if name != kind else name for name, kind in c.params)]).strip()
        out += "| %02X | %s | %s | %s |\n" % (n, call, c.flow, c.what.replace("|", "\\|"))
    return out


def docs(_rom, _what, check):
    if check:
        with open(PAGE, encoding="utf-8") as f:
            same = f.read() == page()
        print("script-commands.md: %s" % ("as made from commands.txt" if same else "is old: python tools/formats/script/cli.py docs"))
        return int(not same)
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(page())
    return 0
