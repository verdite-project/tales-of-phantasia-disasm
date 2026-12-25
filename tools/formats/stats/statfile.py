"""Records of numbers as TOML files that explain themselves (docs/formats/stats.md).

A file begins with the meaning of each field, a line each. A field that is 0 is left out; so is one that a record does
not have. What cannot be written into the ROM is an error with the name of the file, the record and the field.
"""
import tomllib


class StatError(ValueError):
    pass


class Field:
    """size: bytes. nibble: 0 the low, 1 the high four bits of the byte. signed: -128 to 127. hexa: written as 0x.. valid: [(low, high)] of
    the numbers that the game knows, when they are fewer than fit."""

    def __init__(self, name, at, size, text, nibble=None, signed=False, hexa=False, valid=()):
        self.valid = valid
        self.name, self.at, self.size, self.text, self.nibble, self.signed, self.hexa = name, at, size, text, nibble, signed, hexa

    def get(self, data, base):
        v = int.from_bytes(data[base + self.at:base + self.at + self.size], "little", signed=self.signed)
        return v if self.nibble is None else v >> 4 * self.nibble & 15

    def put(self, out, base, value, where):
        bits = 8 * self.size if self.nibble is None else 4
        low, high = (-(1 << bits - 1), (1 << bits - 1) - 1) if self.signed else (0, (1 << bits) - 1)
        check(value, low, high, "%s: %s" % (where, self.name))
        if self.valid and not any(a <= value <= b for a, b in self.valid):
            raise StatError("%s: %s must be %s, not %d" % (where, self.name, " or ".join("%d to %d" % v for v in self.valid), value))
        if self.nibble is None:
            out[base + self.at:base + self.at + self.size] = value.to_bytes(self.size, "little", signed=self.signed)
        else:
            out[base + self.at] |= value << 4 * self.nibble


def check(value, low, high, where):
    if type(value) is not int or not low <= value <= high:
        raise StatError("%s must be a whole number from %d to %d, not %r" % (where, low, high, value))
    return value


def numbers(values, low, high, where, most=None, least=0):
    if type(values) is not list or most is not None and not least <= len(values) <= most:
        raise StatError("%s must be a list of %d to %s numbers" % (where, least, most))
    return [check(v, low, high, where) for v in values]


def show(value, hexa=False):
    if isinstance(value, dict):
        return "{ " + ", ".join("%s = %s" % (k, show(v)) for k, v in value.items()) + " }"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        if value and isinstance(value[0], (list, dict)):
            return "[\n" + "".join("  %s,\n" % show(v) for v in value) + "]"
        return "[" + ", ".join(show(v, hexa) for v in value) + "]"
    return "0x%X" % value if hexa else str(value)


def legend(head, fields):
    """The comment at the top: `head`, then name and meaning of each field."""
    width = max(len(n) for n, _t in fields)
    return "".join("# %s\n" % l if l else "#\n" for l in head.strip().split("\n")) + "#\n" + "".join("#   %-*s  %s\n" % (width, n, t) for n, t in fields)


def records(kind, rows):
    """[[kind]] tables; a row is a dict; values may be (value, True) for hexadecimal."""
    out = []
    for row in rows:
        out.append("\n[[%s]]\n" % kind)
        for k, v in row.items():
            v, hexa = v if isinstance(v, tuple) else (v, False)
            out.append("%s = %s\n" % (k, show(v, hexa)))
    return "".join(out)


def read(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return tomllib.loads(f.read())
    except FileNotFoundError:
        raise StatError("%s is missing" % path) from None
    except UnicodeDecodeError as e:
        raise StatError("%s: byte %d is no UTF-8" % (path, e.start)) from None
    except tomllib.TOMLDecodeError as e:
        raise StatError("%s: %s" % (path, e)) from None


def rows(tree, path, kind, first, count, known):
    """The records of a file in the order of their numbers, all of them, with fields that exist."""
    found = {}
    for row in tree.get(kind, []):
        n = check(row.get("number"), first, first + count - 1, "%s: number of a [[%s]]" % (path, kind))
        if n in found:
            raise StatError("%s: [[%s]] %d stands there twice" % (path, kind, n))
        bad = sorted(set(row) - set(known) - {"number"})
        if bad:
            raise StatError("%s: [[%s]] %d has no field %s" % (path, kind, n, ", ".join(bad)))
        found[n] = row
    missing = [n for n in range(first, first + count) if n not in found]
    if missing:
        raise StatError("%s: [[%s]] %s is missing" % (path, kind, ", ".join(map(str, missing[:9]))))
    return [found[n] for n in range(first, first + count)]


def only(tree, path, kinds):
    bad = sorted(set(tree) - set(kinds))
    if bad:
        raise StatError("%s: %s is not known here" % (path, ", ".join(bad)))


def unpack(fields, data, base):
    """{name: value} of the fields that are not 0."""
    return {f.name: (v, True) if f.hexa else v for f in fields for v in [f.get(data, base)] if v}


def pack(fields, row, size, where):
    out = bytearray(size)
    for f in fields:
        f.put(out, 0, row.get(f.name, 0), where)
    return bytes(out)
