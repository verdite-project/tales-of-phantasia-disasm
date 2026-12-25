"""The text files of the asset trees: UTF-8, with or without a byte order mark, with either kind of line end."""
import os


def read(path, error):
    """The text of a file. What cannot be read is an `error` (the exception class of the codec) that names the file."""
    data = read_bytes(path, error)
    try:
        return data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeDecodeError as e:
        raise error("%s, line %d: this is no UTF-8 text; save the file as UTF-8" % (path, data.count(b"\n", 0, e.start) + 1)) from None


def read_bytes(path, error):
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        raise error("%s is missing" % path) from None
    except OSError as e:
        raise error("%s cannot be read: %s" % (path, e.strerror)) from None


def only(folder, names, ending, error, what):
    """A file whose name no part of the game has would silently change nothing: refuse it. names: those that may be there; ending: the files looked at, `.png`."""
    names = set(names)
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
        if f.endswith(ending) and f not in names:
            raise error("%s: the game has no %s of this name; remove the file or rename it" % (os.path.join(folder, f), what))
