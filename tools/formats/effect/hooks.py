"""What the generic tools ask the codec of the spells' pictures (toolkit/snesdis/codec/registry.py)."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
whole = False
_trees = {}


def _codec():
    if "module" not in _trees:
        spec = importlib.util.spec_from_file_location("effect_cli", os.path.join(HERE, "cli.py"))
        _trees["module"] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_trees["module"])
    return _trees["module"]


def pointer_fields(rom):
    import tempfile
    c = _codec()
    with tempfile.TemporaryDirectory() as folder:
        c.extract(rom, folder)
        tree = c.Tree(folder)
    return [(start + at, target, "effect", form) for start, fields in tree.fields.items() for at, target, form in fields]


def edited_fields(address, _data, tree):
    folder = os.path.join(tree, "effect")
    if folder not in _trees:
        _trees[folder] = _codec().Tree(folder)
    return _trees[folder].fields.get(address)
