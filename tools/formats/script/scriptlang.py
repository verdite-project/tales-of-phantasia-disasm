"""The language of the event scripts: bytes of a block -> a Script -> text, and back (docs/script.md, docs/formats/script-commands.md).

    script = decode(events, texts)      the two unpacked blocks
    script = parse(text, names)         a script file; ScriptError has the line
    text = show(script, names, notes)
    events, texts, addresses = assemble(script)     addresses: [(offset in events, address of the ROM)]
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_TEXT = os.path.join(os.path.dirname(HERE), "text")
if _TEXT not in sys.path:
    sys.path.append(_TEXT)

import texttalk as T            # noqa: E402

PERSON, ZONE = 0, 2             # types of events
EVENTS = {PERSON: "person", ZONE: "zone"}
DIRECTIONS = ("up", "right", "down", "left")
MOST_ROWS = 126                 # $80 | n in front of a command; $FF is `end`

# The system variables: number, name, bytes. Their addresses: table C4:2DEF.
SYSTEM = {0: ("gald", 2), 1: ("cell_14B7", 0), 2: ("cell_14B8", 0), 3: ("soundPort0", 0), 4: ("soundPort1", 0), 5: ("soundPort2", 0), 6: ("soundPort3", 0),
          7: ("result", 1), 8: ("r1", 1), 9: ("r2", 1), 10: ("r3", 1), 11: ("r4", 1), 12: ("map", 1), 13: ("windowPlace", 0), 14: ("playingSong", 0),
          15: ("mapByte12", 0), 16: ("battleGround", 0), 17: ("stepsToBattle", 0), 18: ("mapEnemies", 1), 19: ("mapSong", 0), 20: ("doubleSpeed", 0),
          21: ("worldHeight", 0), 22: ("worldAngle", 0), 23: ("keepSong", 0), 24: ("flying", 0), 25: ("afterNaming", 0), 26: ("worldScale", 1),
          27: ("worldHorizon", 0), 28: ("worldZoom", 1), 29: ("bareWindow", 1), 30: ("townPrices", 0), 31: ("effectState", 0), 32: ("leaveGame", 0),
          33: ("worldMap", 1), 34: ("dayTime", 1), 35: ("frameCounter", 0), 36: ("battlesFought", 2)}
SYSTEM_NUMBER = {name: i for i, (name, _s) in SYSTEM.items()}
SIZES = "bwl"
ASSIGN = ("=", "+=", "-=", "*=", "/=", "|=", "&=")
COMPARE = ("==", ">", "<", "!=", ">=", "<=")
TRUE = 6
OPERATORS = {4: ("+", 3), 5: ("-", 3), 6: ("*", 4), 7: ("/", 4), 8: ("|", 1), 9: ("&", 2)}
OPERATOR = {s: (code, level) for code, (s, level) in OPERATORS.items()}
STORE = 0x1A
END = 0xFF


class ScriptError(Exception):
    pass


class Command:
    def __init__(self, line):
        code, self.name, params, flow, self.what = [p.strip() for p in line.split(" | ")] if line.count(" | ") == 4 else _cells(line)
        self.code, self.flow = int(code, 16), flow
        self.form = params == "form"
        self.params = [] if self.form else [tuple(p.split(":")) for p in params.split()]
        self.waits, self.result = "waits" in flow, "result" in flow


def _cells(line):
    raise ValueError("commands.txt: five parts are needed: " + line)


def commands():
    with open(os.path.join(HERE, "commands.txt"), encoding="utf-8") as f:
        return [Command(line.rstrip("\n").replace("| |", "|  |")) for line in f if line.strip() and not line.startswith("#")]


COMMANDS = {c.code: c for c in commands()}
BY_NAME = {c.name: c for c in COMMANDS.values()}
RANGE = {"person": ((0, 255),), "flag": ((0, 511),), "chest": ((0, 1023),), "member": ((0, 255),), "skill": ((0, 136),), "change": ((0, 0x7FFF),),
         "item": ((1, 319), (400, 431)), "scene": ((0, 141),), "map": ((0, 547), (1024, 1026)), "song": ((0, 79),), "group": ((0, 371),),
         "dir": ((0, 255),), "n": ((-0x8000, 0x7FFF),)}


def check_range(kind, n, what):
    """The numbers of a kind that the game has something for; others would read behind the tables without a word."""
    if kind in RANGE and not any(a <= n <= b for a, b in RANGE[kind]):
        raise ScriptError("%s is not from %s" % (what, " or ".join("%d to %d" % r for r in RANGE[kind])))


class Var:
    """A variable: number, bytes less 1, one of the system or of the scripts."""

    def __init__(self, system, number, size):
        self.key = (bool(system), number, size)
        self.system, self.number, self.size = self.key

    def __eq__(self, other):
        return isinstance(other, Var) and self.key == other.key

    def __hash__(self):
        return hash(self.key)

    def __str__(self):
        if self.system:
            name, size = SYSTEM[self.number]
        else:
            name, size = "v%d" % self.number, 0
        return name if size == self.size else name + "." + SIZES[self.size]


class Address(int):
    """A number that is an address of the ROM."""


class Op:
    """One command. rows: its operands, more than one row for a command with `:`; targets are labels (in a decoded script their offsets)."""

    def __init__(self, code, rows, line=0, group=False, store=None):
        self.code, self.rows, self.line, self.group, self.store = code, rows, line, group, store
        self.at = None

    @property
    def args(self):
        return self.rows[0]


class Script:
    def __init__(self):
        self.events = []        # [(type, number, label)]
        self.items = []         # Op or label (str)


# ------------------------------------------------------------------------------------------------ bytes -> Script

class Reader:
    def __init__(self, code, texts):
        self.code, self.texts, self.at, self.addresses = code, texts, 0, []

    def byte(self):
        self.at += 1
        return self.code[self.at - 1]

    def word(self):
        self.at += 2
        return int.from_bytes(self.code[self.at - 2:self.at], "little")

    def var(self, data=None):
        t = self.byte()
        n, self.at = T.index(self.code, self.at)
        if t & 3 == 3 or not t & 0x80 or t & 0x40 and n not in SYSTEM:
            raise ScriptError("the variable $%02X %d has no form" % (t, n))
        return Var(t & 0x40, n, t & 3), t >> 3 & 7

    def value(self, where=None):
        """An operand. where: gets the literal's size."""
        t = self.code[self.at]
        if t & 0x80:
            v, op = self.var()
            if op:
                raise ScriptError("a variable with $%02X" % t)
            return v
        size = self.byte()
        if size > 2:
            raise ScriptError("a number with $%02X in front" % size)
        n = int.from_bytes(self.code[self.at:self.at + size + 1], "little")
        self.at += size + 1
        if where is not None:
            where.append(size)
        if size == 2 and 0x400000 <= n < 0x1000000 - 0x800000 // 0x100:
            self.addresses.append((self.at - 3, n))
            return Address(n)
        return n - (1 << 8 * size + 8) if size and n >> 8 * size + 7 else n

    def operands(self, count):
        out, plain = [], 0
        for _ in range(count):
            if plain:
                plain -= 1
                out.append(self.byte())
            elif self.code[self.at] >= 0xF0:
                plain = self.byte() & 15
                out.append(self.byte())
            else:
                out.append(self.value())
        if plain:
            raise ScriptError("$%04X: %d plain bytes too many" % (self.at, plain))
        return out

    def text(self, number):
        try:
            return T.show(self.texts, int.from_bytes(self.texts[2 * number:2 * number + 2], "little"), read_var)[0]
        except T.TalkError as e:
            raise ScriptError("text %d: %s" % (number, e))

    def expression(self):
        dest, op = self.var()
        stack = []
        while self.code[self.at] != END:
            if self.code[self.at] & 0x3C:
                code = self.byte()
                if code not in OPERATORS or len(stack) < 2:
                    raise ScriptError("$%04X: an expression with $%02X" % (self.at, code))
                b, a = stack.pop(), stack.pop()
                stack.append((code, a, b))
            else:
                size = []
                stack.append(self.value(size))
                if size and size[0] != dest.size:
                    raise ScriptError("$%04X: a number of another size than its variable" % self.at)
        self.at += 1
        if len(stack) != 1 or op >= len(ASSIGN):
            raise ScriptError("$%04X: an expression with %d values" % (self.at, len(stack)))
        return [dest, op, stack[0]]

    def condition(self):
        """-> [then, else, [(operator, a, b, connector: 'and', 'or' or None)]]"""
        yes, no, parts = self.word(), self.word(), []
        while True:
            op, a = self.byte(), self.value()
            size = []
            b = None if op == TRUE else self.value(size)
            if op > TRUE or not isinstance(a, Var) or size and size[0] != max(natural(b), a.size):
                raise ScriptError("$%04X: a condition without a form" % self.at)
            c = self.byte()
            parts.append((op, a, b, {0: "or", 1: "and", END: None}[c]))
            if c == END:
                return [yes, no, parts]

    def command(self, texts):
        at, code, group = self.at, self.byte(), 0
        if 0x80 < code < END:
            group, code = code & 0x7F, self.byte()
        if code not in COMMANDS:
            raise ScriptError("$%04X: command $%02X does not exist" % (at, code))
        c, rows = COMMANDS[code], []
        for _ in range(group or 1):
            if code == 1:
                row = self.expression()
            elif code == 7:
                row = self.condition()
            elif code in (2, 3):
                row = [self.var()[0]]
            else:
                kinds = [t for _n, t in c.params]
                if kinds == ["to"]:
                    row = [self.word()]
                elif kinds and kinds[0] in ("text", "byte"):
                    if kinds[0] == "byte":
                        n = self.byte()
                    else:
                        n, self.at = T.index(self.code, self.at)
                    if n != len(texts):
                        raise ScriptError("$%04X: text %d is out of order" % (at, n))
                    texts.append(n)
                    row = self.text(n)
                elif kinds == ["cell"]:
                    n = self.byte()
                    row = [Var(True, n, SYSTEM[n][1])]
                elif code == 0x13:
                    row = [self.value()]
                else:
                    row = self.operands(len([k for k in kinds if k != "byte"])) + [self.byte() for k in kinds if k == "byte"]
            rows.append(row)
        op = Op(code, rows, group=bool(group))
        op.at = at
        return op


def read_var(data, at):
    r = Reader(data, b"")
    r.at = at
    v, op = r.var()
    if op:
        raise T.TalkError("a variable without a form")
    return str(v), r.at


def natural(n):
    """Bytes less 1 that a number needs."""
    if isinstance(n, Var) or n is None:
        return 0
    return 0 if 0 <= n < 0x100 else 1 if -0x8000 <= n < 0x8000 else 2


def targets(op):
    if op.code in (4, 5):
        return [row[0] for row in op.rows]
    return op.args[:2] if op.code == 7 else []


def decode(events, texts, addresses=None):
    """addresses: a list that gets the place in `events` of every address of the ROM, with the address."""
    word = lambda at: int.from_bytes(events[at:at + 2], "little")       # noqa: E731
    s, base, at = Script(), word(0), 4
    if word(2):
        raise ScriptError("the main script does not begin the code")
    while events[at] < 0x80:
        if events[at] not in EVENTS:
            raise ScriptError("an event of type %d" % events[at])
        s.events.append([events[at], events[at + 1], word(at + 2)])
        at += 4
    if at + 1 != base:
        raise ScriptError("%d bytes between the events and the code" % (base - at - 1))
    r, ops, seen = Reader(events[base:], texts), [], []
    while r.at < len(r.code):
        ops.append(r.command(seen))
    if addresses is not None:
        addresses += [(base + at, n) for at, n in r.addresses]
    count = int.from_bytes(texts[:2], "little") // 2 if texts[:2] != b"\xff\xff" else 0
    if len(seen) != count:
        raise ScriptError("%d of %d texts are shown" % (len(seen), count))
    starts = {op.at for op in ops}
    names = {0: "main"}
    for kind, number, to in s.events:
        names.setdefault(to, "%s_%d" % (EVENTS[kind], number))
    for op in ops:
        if op.code == 5:
            names.setdefault(op.args[0], "part_%d" % (1 + sum(n.startswith("part_") for n in names.values())))
    for to in sorted({t for op in ops for t in targets(op)}):
        names.setdefault(to, "L%d" % (1 + sum(n.startswith("L") for n in names.values())))
    missing = set(names) - starts
    if missing:
        raise ScriptError("$%04X is no start of a command" % min(missing))
    for e in s.events:
        e[2] = names[e[2]]
    for i, op in enumerate(ops):
        if op.at in names:
            s.items.append(names[op.at])
        elif op.code == STORE and i and s.items[-1].store is None and s.items[-1].code != STORE and not s.items[-1].group:
            s.items[-1].store = op.args[0]
            continue
        if op.code in (4, 5):
            op.rows = [[names[row[0]]] for row in op.rows]
        elif op.code == 7:
            follows = ops[i + 1].at if i + 1 < len(ops) else None
            op.args[:2] = [None if t == follows else names[t] for t in op.args[:2]]
        s.items.append(op)
    # `if` without a label for what follows needs that label only when something else names it
    used = {t for op in s.items if isinstance(op, Op) for t in targets(op) if t} | {e[2] for e in s.events} | {"main"}
    s.items = [x for x in s.items if isinstance(x, Op) or x in used]
    return _renumber(s)


def _renumber(s):
    names, n = {}, 0
    for x in s.items:
        if isinstance(x, str) and re.fullmatch(r"L\d+", x):
            n += 1
            names[x] = "L%d" % n
    s.items = [names.get(x, x) if isinstance(x, str) else x for x in s.items]
    for op in s.items:
        if isinstance(op, Op):
            if op.code in (4, 5):
                op.rows = [[names.get(r[0], r[0])] for r in op.rows]
            elif op.code == 7:
                op.args[:2] = [names.get(t, t) for t in op.args[:2]]
    return s


# ------------------------------------------------------------------------------------------------ Script -> text

class Names:
    """Names of flags, chests, persons and variables of the scripts: the lines `flag 182 = name` of names.txt."""
    KINDS = ("flag", "chest", "change", "person")

    def __init__(self, text=""):
        self.name, self.number = {}, {}
        for i, line in enumerate(text.split("\n"), 1):
            line = line.split("#")[0].strip()
            if not line:
                continue
            m = re.fullmatch(r"(%s) (\d+) = ([A-Za-z_]\w*)" % "|".join(self.KINDS), line)
            if not m:
                raise ScriptError("%d: a line is like `flag 182 = name`; the kinds are %s" % (i, ", ".join(self.KINDS)))
            kind, n, name = m[1], int(m[2]), m[3]
            if (kind, n) in self.name or (kind, name) in self.number:
                raise ScriptError("%d: %s %d or the name %s stands there twice" % (i, kind, n, name))
            if n > RANGE[kind][-1][1]:
                raise ScriptError("%d: the numbers of a %s go up to %d" % (i, kind, RANGE[kind][-1][1]))
            if parse_var(name) is not None:
                raise ScriptError("%d: %s is a variable already" % (i, name))
            self.name[kind, n], self.number[kind, name] = name, n


def show_value(v, kind="n", names=None):
    if isinstance(v, Address):
        return "$%06X" % v
    if isinstance(v, Var):
        return str(v)
    if kind == "dir" and 0 <= v < 4:
        return DIRECTIONS[v]
    return names.name.get((kind, v), str(v)) if names else str(v)


def show_expression(x, level=0):
    if not isinstance(x, tuple):
        return show_value(x)
    sign, mine = OPERATORS[x[0]]
    s = "%s %s %s" % (show_expression(x[1], mine), sign, show_expression(x[2], mine + 1))
    return "(%s)" % s if mine < level else s


def show_condition(yes, no, parts):
    s = "if "
    for op, a, b, link in parts:
        s += str(a) + ("" if op == TRUE else " %s %s" % (COMPARE[op], show_value(b))) + (" %s " % link if link else "")
    return s + (" then " + yes if yes else "") + (" else " + no if no else "")


def show_op(op, names):
    """-> the lines of one command, without the indentation"""
    if op.code == 1:
        dest, how, x = op.args
        head = ["%s %s %s" % (dest, ASSIGN[how], show_expression(x))]
    elif op.code in (2, 3):
        head = ["%s%s" % (op.args[0], "++" if op.code == 2 else "--")]
    elif op.code == 7:
        head = [show_condition(*op.args)]
    else:
        c = COMMANDS[op.code]
        kinds = [t for _n, t in c.params]
        if is_text(c):
            head = [c.name] + ['    "%s"' % s for s in op.args]
        elif op.code in (4, 5):
            head = [c.name + " " + op.args[0]]
        else:
            rows = [", ".join(show_value(v, k, names) for v, k in zip(row, kinds)) for row in op.rows]
            head = [c.name + ":"] + ["    " + r for r in rows] if op.group else [(c.name + " " + rows[0]).rstrip()]
    if op.store is not None:
        head[0] += " -> %s" % op.store
    return head


def is_text(c):
    return bool(c.params) and c.params[0][0] == "text"


def show(s, names, notes=lambda _op: ""):
    out = ["on %s %d %s" % (EVENTS[k], n, to) for k, n, to in s.events]
    for x in s.items:
        if isinstance(x, str):
            out += ["", x + ":"]
            continue
        lines = show_op(x, names)
        if notes(x):
            lines[0] = "%-34s # %s" % (lines[0], notes(x))
        out += ["    " + line for line in lines]
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------------------------------------ text -> Script

VARIABLE = re.compile(r"(?:v(\d+)|([A-Za-z]\w*))(?:\.([bwl]))?")
TOKEN = re.compile(r"\s*(\$[0-9A-Fa-f]{6}\b|0x[0-9A-Fa-f]+|\d+|[A-Za-z_][\w.]*|==|!=|>=|<=|[-+*/|&()<>])")
LABEL = re.compile(r"[A-Za-z_]\w*")


def parse_var(s):
    m = VARIABLE.fullmatch(s)
    if m and m[1] and int(m[1]) + SIZES.index(m[3] or "b") < 256:
        return Var(False, int(m[1]), SIZES.index(m[3] or "b"))
    if m and m[2] in SYSTEM_NUMBER:
        n = SYSTEM_NUMBER[m[2]]
        return Var(True, n, SIZES.index(m[3]) if m[3] else SYSTEM[n][1])
    return None


def need_var(s):
    v = parse_var(s)
    if v is None:
        raise ScriptError("%s is no variable; there are v0 to v255 (.w for two bytes, .l for three, up to v254.w and v253.l) and the names in docs/script.md" % s)
    return v


def parse_number(s):
    if re.fullmatch(r"\$[0-9A-Fa-f]{6}", s):
        return Address(int(s[1:], 16))
    if re.fullmatch(r"-?(\d+|0x[0-9A-Fa-f]+)", s):
        n = int(s, 0) if "x" in s else int(s)
        if not -0x8000 <= n < 0x400000:
            raise ScriptError("%s is too large; an address of the ROM is written $42BEEF" % s)
        return n
    return None


def parse_value(s, name, kind, names):
    if kind == "dir" and s in DIRECTIONS:
        return DIRECTIONS.index(s)
    if (kind, s) in names.number:
        return names.number[kind, s]
    v = parse_number(s)
    if v is None:
        v = parse_var(s)
    if v is None:
        raise ScriptError("%s: %s is no number, no variable and no name of a %s" % (name, s or "nothing", kind if kind != "n" else "number"))
    if isinstance(v, Var):
        return v
    if (kind == "colours") != isinstance(v, Address):
        raise ScriptError("%s: %s" % (name, "an address of the ROM is needed, like $4214D0" if kind == "colours" else "no address can stand here"))
    if kind != "colours":
        check_range(kind, v, "%s: %s" % (name, s))
    return v


class Tokens:
    def __init__(self, s):
        self.all, at = [], 0
        while s[at:].strip():
            m = TOKEN.match(s, at)
            if not m:
                raise ScriptError("%s cannot be read" % s[at:].strip())
            self.all.append(m[1])
            at = m.end()

    def look(self):
        return self.all[0] if self.all else None

    def take(self):
        if not self.all:
            raise ScriptError("the line ends too early")
        return self.all.pop(0)

    def value(self):
        t = self.take()
        if t == "-":
            t += self.take()
        v = parse_number(t)
        return need_var(t) if v is None else v


def parse_expression(t, level=1):
    if t.look() == "(":
        t.take()
        a = parse_expression(t)
        if t.take() != ")":
            raise ScriptError("a ) is missing")
    else:
        a = t.value()
    while t.look() in OPERATOR and OPERATOR[t.look()][1] >= level:
        code, mine = OPERATOR[t.take()]
        a = (code, a, parse_expression(t, mine + 1))
    return a


def sized(x, dest):
    """Numbers of an expression have the size of the variable that gets the value."""
    if isinstance(x, tuple):
        return sized(x[1], dest) or sized(x[2], dest)
    if not isinstance(x, Var) and natural(x) > dest.size:
        raise ScriptError("%s does not fit into %s, which has %d byte%s" % (show_value(x), dest, dest.size + 1, "s" if dest.size else ""))
    return None


def parse_condition(s):
    t, parts, yes, no = Tokens(s), [], None, None
    while True:
        a = t.value()
        if not isinstance(a, Var):
            raise ScriptError("a condition begins with a variable")
        op, b = TRUE, None
        if t.look() in COMPARE:
            op, b = COMPARE.index(t.take()), t.value()
            if not isinstance(b, Var) and a.size == 1 and natural(b) > 1:
                raise ScriptError("%s has two bytes: numbers from -32768 to 32767" % a)
        link = t.take() if t.look() in ("and", "or") else None
        if link and parts and link != parts[-1][3]:          # C4:0837 never looks at what stands behind the change
            raise ScriptError("`and` and `or` cannot be mixed in one `if`: the game would never look at what stands behind the second; use another `if`")
        parts.append((op, a, b, link))
        if not link:
            break
    if t.look() == "then":
        t.take()
        yes = t.take()
    if t.look() == "else":
        t.take()
        no = t.take()
    if t.all or not (yes or no):
        raise ScriptError("behind the conditions stands `else LABEL`, `then LABEL` or both")
    return [yes, no, parts]


def parse_line(s, names, line):
    """One command without a `:`. Strings of a text come later."""
    s, arrow, store = s.partition("->")
    s, store = s.strip(), need_var(store.strip()) if arrow else None
    if store is not None and (not store.system or store.size != SYSTEM[store.number][1]):
        raise ScriptError("behind -> stands a system variable: r1, r2, r3 or r4")
    m = re.fullmatch(r"([\w.]+)\s*(\+\+|--)", s)
    if m:
        return Op(2 if m[2] == "++" else 3, [[need_var(m[1])]], line, store=store)
    m = re.fullmatch(r"([\w.]+)\s*([-+*/|&]?=)(?!=)\s*(.*)", s)
    if m:
        dest, t = need_var(m[1]), Tokens(m[3])
        x = parse_expression(t)
        if t.all:
            raise ScriptError("%s stands behind the expression" % t.all[0])
        sized(x, dest)
        return Op(1, [[dest, ASSIGN.index(m[2]), x]], line, store=store)
    name, _, rest = s.partition(" ")
    if name == "if":
        return Op(7, [parse_condition(rest)], line, store=store)
    if name not in BY_NAME or not re.fullmatch(r"\w+", name):
        raise ScriptError("there is no command %s" % name)
    c = BY_NAME[name]
    if is_text(c):
        if rest.strip():
            raise ScriptError("%s: the text stands in the next lines" % name)
        return Op(c.code, [[]], line, store=store)
    return Op(c.code, [parse_row(c, rest, names)], line, store=store)


def parse_row(c, s, names):
    given = [p.strip() for p in s.split(",")] if s.strip() else []
    if len(given) != len(c.params):
        raise ScriptError("%s has %d value%s (%s), not %d" % (c.name, len(c.params), "" if len(c.params) == 1 else "s",
                                                               ", ".join(n for n, _k in c.params) or "none", len(given)))
    out = []
    for (name, kind), v in zip(c.params, given):
        if kind == "to":
            if not LABEL.fullmatch(v):
                raise ScriptError("%s is no label" % v)
            out.append(v)
        elif kind == "cell":
            out.append(need_var(v))
            if not out[-1].system:
                raise ScriptError("%s is no system variable" % v)
        else:
            out.append(parse_value(v, name, "n" if kind == "byte" else kind, names))
            if kind == "byte" and natural(out[-1]) or kind == "byte" and isinstance(out[-1], Var):
                raise ScriptError("%s: a number from 0 to 255" % name)
    return out


def uncomment(line):
    quoted = False
    for i, c in enumerate(line):
        if c == '"':
            quoted = not quoted
        elif c == "#" and not quoted:
            return line[:i].rstrip()
    return line.rstrip()


def parse(text, names):
    s, labels = Script(), {}
    last = None                         # the command that the deeper lines belong to
    for i, raw in enumerate(text.split("\n"), 1):
        line = uncomment(raw)
        if not line.strip():
            continue
        try:
            body = line.strip()
            if body.startswith('"'):
                if last is None or not is_text(COMMANDS[last.code]):
                    raise ScriptError("a text without a command in front of it")
                if len(body) < 2 or not body.endswith('"') or '"' in body[1:-1]:
                    raise ScriptError("a text stands between two \"")
                T.pack([body[1:-1]], pack_name)
                last.args.append(body[1:-1])
                continue
            if last is not None and is_text(COMMANDS[last.code]) and not last.args:
                raise ScriptError("%s in line %d has no text" % (COMMANDS[last.code].name, last.line))
            if line[0] not in " \t":
                last = None
                m = re.fullmatch(r"on (person|zone) (\d+) (\w+)", body)
                if m:
                    if s.items or int(m[2]) > 255:
                        raise ScriptError("events stand in front of the script, with numbers from 0 to 255")
                    if any(e[0] == (PERSON if m[1] == "person" else ZONE) and e[1] == int(m[2]) for e in s.events):
                        raise ScriptError("on %s %s stands there twice; only the first would run" % (m[1], m[2]))
                    s.events.append((PERSON if m[1] == "person" else ZONE, int(m[2]), m[3], i))
                elif re.fullmatch(r"[A-Za-z_]\w*:", body):
                    if body[:-1] in labels:
                        raise ScriptError("the label %s stands in line %d as well" % (body[:-1], labels[body[:-1]]))
                    labels[body[:-1]] = i
                    s.items.append(body[:-1])
                else:
                    raise ScriptError("a line without space in front is `on person 5 LABEL`, `on zone 5 LABEL` or `LABEL:`")
            elif last is not None and last.group and re.match(r"[-\d$]", body):
                last.rows.append(parse_row(COMMANDS[last.code], body, names))
                if len(last.rows) > MOST_ROWS:
                    raise ScriptError("at most %d rows" % MOST_ROWS)
            else:
                if last is not None and last.group and not last.rows:
                    raise ScriptError("%s: in line %d has no rows" % (COMMANDS[last.code].name, last.line))
                m = re.fullmatch(r"(\w+):", body)
                if m:
                    c = BY_NAME.get(m[1])
                    if not c:
                        raise ScriptError("there is no command %s" % m[1])
                    if c.waits and c.code != 0x23 or c.form or "jumps" in c.flow or not c.params or is_text(c):
                        raise ScriptError("%s cannot have rows" % c.name)
                    last = Op(c.code, [], i, group=True)
                else:
                    last = parse_line(body, names, i)
                s.items.append(last)
        except (ScriptError, T.TalkError) as e:
            raise ScriptError("%d: %s" % (i, e)) from None
    if last is not None and (last.group and not last.rows or is_text(COMMANDS[last.code]) and not last.args):
        raise ScriptError("%d: nothing follows %s" % (last.line, COMMANDS[last.code].name))
    if not s.items or s.items[0] != "main":
        raise ScriptError("1: the first label is `main:`")
    for op in s.items:
        for to in targets(op) if isinstance(op, Op) else []:
            if to and to not in labels:
                raise ScriptError("%d: there is no label %s" % (op.line, to))
    for _k, _n, to, i in s.events:
        if to not in labels:
            raise ScriptError("%d: there is no label %s" % (i, to))
    s.events = [e[:3] for e in s.events]
    ends = [x for x in s.items if isinstance(x, Op)]
    if not ends or ends[-1].code not in (END, 4, 6) and not (ends[-1].code == 7 and ends[-1].args[0] and ends[-1].args[1]):
        raise ScriptError("%d: the last command is end, return or goto" % (ends[-1].line if ends else 1))
    return s


# ------------------------------------------------------------------------------------------------ Script -> bytes

def pack_var(v, how=0):
    return bytes([0x80 | 0x40 * v.system | how << 3 | v.size]) + T.pack_index(v.number)


def pack_name(s):
    v = parse_var(s)
    if v is None:
        raise T.TalkError("{number %s}: %s is no variable" % (s, s))
    return pack_var(v)


class Writer:
    def __init__(self):
        self.out, self.fixes, self.addresses, self.texts = bytearray(), [], [], []

    def value(self, v, size=0):
        """size: at least so many bytes less 1."""
        if isinstance(v, Var):
            self.out += pack_var(v)
            return
        size = max(size, natural(v))
        self.out.append(size)
        if isinstance(v, Address):
            self.addresses.append((len(self.out), int(v)))
        self.out += (v & 0xFFFFFF).to_bytes(3, "little")[:size + 1]

    def operands(self, row):
        i = 0
        while i < len(row):
            n = i
            while n < len(row) and not isinstance(row[n], Var) and natural(row[n]) == 0 and n - i < 16:
                n += 1
            if n - i > 1:
                self.out += bytes([0xF0 | n - i - 1, *row[i:n]])
                i = n
            else:
                self.value(row[i])
                i += 1

    def label(self, name, op):
        self.fixes.append((len(self.out), name, op.line))
        self.out += b"\0\0"

    def expression(self, x, size):
        if isinstance(x, tuple):
            self.expression(x[1], size)
            self.expression(x[2], size)
            self.out.append(x[0])
        else:
            self.value(x, size)

    def row(self, op, row):
        c = COMMANDS[op.code]
        kinds = [k for _n, k in c.params]
        if op.code == 1:
            self.out += pack_var(row[0], row[1])
            self.expression(row[2], row[0].size)
            self.out.append(END)
        elif op.code == 7:
            for to in row[:2]:
                self.label(to, op)
            for how, a, b, link in row[2]:
                self.out.append(how)
                self.value(a)
                if how != TRUE:
                    self.value(b, a.size)
                self.out.append({"or": 0, "and": 1, None: END}[link])
        elif op.code in (2, 3):
            self.out += pack_var(row[0])
        elif kinds == ["to"]:
            self.label(row[0], op)
        elif is_text(c):
            n = len(self.texts)
            if kinds == ["byte"] and n > 127:               # the number is doubled in 8 bits (C4:0EC2)
                raise ScriptError("%d: %s can only show one of the first 128 texts of a file" % (op.line, c.name))
            if kinds == ["byte"]:
                letters = len(re.sub(r"\{(number|name|item)[^}]*\}", "x", re.sub(r"\{(speed|colour) \d+\}", "", "".join(row))))
                if len(row) > 1 or letters > 15:
                    raise ScriptError("%d: %s shows one line of 15 letters; more are not drawn" % (op.line + 1, c.name))
            self.texts.append(T.pack(row, pack_name))
            self.out += bytes([n]) if kinds == ["byte"] else T.pack_index(n)
        elif kinds == ["cell"]:
            self.out.append(row[0].number)
        elif op.code == 0x13:
            self.value(row[0])
        else:
            n = len([k for k in kinds if k != "byte"])
            self.operands(row[:n])
            self.out += bytes(row[n:])


def assemble(s):
    w, places = Writer(), {}
    for x in s.items:
        if isinstance(x, str):
            places[x] = len(w.out)
            continue
        if x.group:
            w.out.append(0x80 | len(x.rows))
        w.out.append(x.code)
        for row in x.rows:
            w.row(x, row)
        if x.store is not None:
            w.out += bytes([STORE, x.store.number])
        if x.code == 7:                 # what follows, for `then` or `else` without a label
            for i in (-2, -1):
                at, to, line = w.fixes[i]
                if to is None:
                    w.fixes[i] = (at, len(w.out), line)
    for at, to, _line in w.fixes:
        w.out[at:at + 2] = (to if isinstance(to, int) else places[to]).to_bytes(3, "little")[:2]
    head = bytearray(4)
    for kind, number, to in s.events:
        head += bytes([kind, number]) + places[to].to_bytes(3, "little")[:2]
    head.append(END)
    head[0:2] = len(head).to_bytes(2, "little")
    table, texts = bytearray(), b"".join(w.texts)
    at = 2 * len(w.texts)
    for t in w.texts:
        table += at.to_bytes(3, "little")[:2]
        at += len(t)
    return bytes(head + w.out), bytes(table) + texts if w.texts else b"\xff\xff", [(at + len(head), a) for at, a in w.addresses]
