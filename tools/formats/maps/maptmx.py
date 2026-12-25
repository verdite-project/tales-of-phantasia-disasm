"""A map as a TMX file, the form of the map editor Tiled (docs/formats/maps.md).

Layers front (BG1), ground (BG2, on which the party walks), third (BG3), all in metatiles; and thirdOwn, a third layer in a block of its own. A cell is the number of the
metatile + the first number of its tileset. A layer that is smaller than the map has its size as properties, and the cells beyond are empty. The properties of the map are its
record (maprecord.py). Several maps have the same layers; the first of them has them in its file, the others name it: cellsOf, thirdCellsOf."""
import base64
import gzip
import os
import re
import xml.etree.ElementTree as ET
import zlib
from xml.sax.saxutils import quoteattr

import packing_forms as F
from mapbase import At, MapError, number, write

LAYERS, OWN = ("front", "ground", "third"), "thirdOwn"
SETS = {"front": 1, "ground": 257, "third": 513}
MOST_CELLS, MOST_BYTES = 4096, 0x8200   # cells of the layer ground: 7E:9E4B to AE4A; all layers of a layout: 7F:0000 to 81FF
WIDEST, HIGHEST = 255, 255


class Layer:
    def __init__(self, width, height, cells):
        self.width, self.height, self.cells = width, height, bytes(cells)


class Layout:
    """The layers of one packed block. side: 2 or 4 when it is cut into squares, else 0."""

    def __init__(self, side, layers):
        self.side, self.layers = side, layers

    @staticmethod
    def decode(b):
        side, layers, used = F.read_layers(b)
        if used != len(b) or not layers:
            raise MapError("a layout of an unknown form")
        return Layout(side, [Layer(*x) for x in layers])

    def encode(self):
        if sum(x.width * x.height + 8 for x in self.layers) > MOST_BYTES:
            raise MapError("all layers together have more than %d cells" % MOST_BYTES)
        try:
            return F.write_layers(self.side, [(x.width, x.height, x.cells) for x in self.layers])
        except F.PackError as e:
            raise MapError(str(e)) from None


class Map:
    """values: the properties. layout: Layout or None when another file has it; own: the block with a third layer, or None."""

    def __init__(self, values, layout=None, own=None):
        self.values, self.layout, self.own = values, layout, own


def _layer(n, name, layer, width, height, extra):
    first = SETS["third" if name == OWN else name]
    out = [' <layer id="%d" name="%s" width="%d" height="%d"%s>' % (n, name, width, height, extra)]
    if (layer.width, layer.height) != (width, height):
        out += ["  <properties>", '   <property name="height" type="int" value="%d"/>' % layer.height, '   <property name="width" type="int" value="%d"/>' % layer.width, "  </properties>"]
    rows = []
    for y in range(height):
        row = layer.cells[y * layer.width:(y + 1) * layer.width] if y < layer.height else b""
        rows.append(",".join([str(c + first) for c in row] + ["0"] * (width - len(row))))
    out.append('  <data encoding="csv">\n%s\n</data>\n </layer>' % ",\n".join(rows))
    return out


def show(m, sheets, picture=None):
    """sheets: {"front": name of the TSX file in look/, ...}. picture: (name, width, height) of a picture in look/ for a map whose cells are elsewhere."""
    layers = list(zip(LAYERS, m.layout.layers)) if m.layout else []
    if m.own:
        layers.append((OWN, m.own.layers[0]))
    if m.layout and len(m.layout.layers) > len(LAYERS) or m.own and (len(m.own.layers) != 1 or m.own.side):
        raise MapError("layers that this form cannot hold")
    width = max([x.width for _n, x in layers] or [picture[1] // 16])
    height = max([x.height for _n, x in layers] or [picture[2] // 16])
    values = dict(m.values)
    if m.layout and m.layout.side:
        values["squares"] = str(m.layout.side)
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<map version="1.10" orientation="orthogonal" renderorder="right-down" width="%d" height="%d" tilewidth="16" tileheight="16" infinite="0" nextlayerid="%d" nextobjectid="1">' % (
               width, height, len(layers) + 2),
           " <properties>"]
    out += ['  <property name="%s" value=%s/>' % (n, quoteattr(v)) for n, v in values.items()]
    out.append(" </properties>")
    out += [' <tileset firstgid="%d" source="../look/%s.tsx"/>' % (SETS[n], sheets[n]) for n in LAYERS if n in sheets]
    n = 0
    if picture:
        n += 1
        out += [' <imagelayer id="%d" name="picture">' % n, '  <image source="../look/%s.png" width="%d" height="%d"/>' % picture, " </imagelayer>"]
    added = "thirdAdded" in values.get("flags", "").split()
    behind = [x for x in layers if x[0].startswith("third")]
    for name, layer in ([] if added else behind) + [x for x in layers if x[0] in ("ground",)] + [x for x in layers if x[0] == "front"] + (behind if added else []):
        n += 1
        out += _layer(n, name, layer, width, height, ' opacity="0.5"' if added and name.startswith("third") else "")
    out.append("</map>")
    return "\n".join(out) + "\n"


def properties(node):
    out = {}
    for p in node.findall("properties/property"):
        if p.get("name") in out:
            raise MapError("property %s is there twice" % p.get("name"))
        out[p.get("name")] = p.get("value") if p.get("value") is not None else (p.text or "")
    return out


def _numbers(node, label, count):
    data = node.find("data")
    if data is None or data.find("chunk") is not None:
        raise MapError("layer %s has no list of cells" % label)
    how, pressed, text = data.get("encoding"), data.get("compression") or "", data.text or ""
    try:
        if how == "csv" and not pressed:
            values = [int(v) for v in re.sub(r"\s", "", text).split(",")]
        elif how == "base64" and pressed in ("", "zlib", "gzip"):
            raw = base64.b64decode(text)
            raw = zlib.decompress(raw) if pressed == "zlib" else gzip.decompress(raw) if pressed == "gzip" else raw
            values = [int.from_bytes(raw[i:i + 4], "little") for i in range(0, len(raw), 4)]
        else:
            raise MapError("layer %s: store the cells as CSV or Base64 (not %s %s)" % (label, how, pressed))
    except (ValueError, OSError, EOFError, zlib.error):
        raise MapError("layer %s: the list of cells is damaged" % label) from None
    if len(values) != count:
        raise MapError("layer %s has %d cells, not %d" % (label, len(values), count))
    return values


def _cells(node, label, first, width, height):
    values = properties(node)
    unknown = set(values) - {"width", "height"}
    if unknown:
        raise MapError("layer %s: there is no property %s" % (label, ", ".join(sorted(unknown))))
    given = [number(node.get(k) or "", 10000, "%s of layer %s" % (k, label), 1) for k in ("width", "height")]
    if given != [width, height]:
        raise MapError("layer %s is %d x %d, the map %d x %d" % (label, *given, width, height))
    wide, high = (number(values.get(k, str(v)), v, "property %s of layer %s" % (k, label), 1) for k, v in (("width", width), ("height", height)))
    cells, out = _numbers(node, label, width * height), bytearray()
    for y in range(height):
        for x in range(width):
            v = cells[y * width + x]
            where = "layer %s, column %d, row %d" % (label, x, y)
            if x >= wide or y >= high:
                if v:
                    raise MapError("%s: the layer is only %d x %d" % (where, wide, high))
                continue
            if v >> 28:
                raise MapError("%s: a metatile cannot be turned over" % where)
            if v and not first <= v < first + 256:
                raise MapError("%s: %d is no metatile of this layer (%d to %d, or 0 for the first)" % (where, v, first, first + 255))
            out.append(v - first if v else 0)
    return Layer(wide, high, out)


def parse(text):
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise MapError("no TMX file: %s" % e) from None
    if root.tag != "map" or root.get("infinite", "0") != "0" or root.get("orientation") != "orthogonal":
        raise MapError("no map of fixed size with square tiles")
    width, height = (number(root.get(k) or "", 255, k, 1) for k in ("width", "height"))
    firsts = dict(SETS)
    for t in root.findall("tileset"):
        name = re.match(r"[a-z]*", os.path.basename((t.get("source") or t.get("name") or "").replace("\\", "/")))[0]
        if name in firsts:
            firsts[name] = number(t.get("firstgid") or "", 1 << 20, "firstgid of tileset %s" % name, 1)
    values, found = properties(root), {}
    for node in root.iter("layer"):
        label = node.get("name")
        if label not in LAYERS + (OWN,):
            raise MapError("there is no layer %s; the names are %s" % (label, ", ".join(LAYERS + (OWN,))))
        if label in found:
            raise MapError("layer %s is there twice" % label)
        found[label] = _cells(node, label, firsts["third" if label == OWN else label], width, height)
    side = number(values.pop("squares", "0"), 4, "property squares")
    if side not in (0, 2, 4):
        raise MapError("property squares: 2 or 4")
    own = found.pop(OWN, None)
    if found and not {"front", "ground"} <= set(found):
        raise MapError("the layers front and ground must both be there")
    if side and not found:
        raise MapError("property squares belongs to the file that has the cells")
    if found and found["ground"].width * found["ground"].height > MOST_CELLS:
        raise MapError("layer ground is %d x %d; it can have %d cells" % (found["ground"].width, found["ground"].height, MOST_CELLS))
    return Map(values, Layout(side, [found[n] for n in LAYERS if n in found]) if found else None, Layout(0, [own]) if own else None)


def save(path, *args):
    write(path, show(*args))


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        raise MapError("%s is missing" % path) from None
    with At(path):
        return parse(text.encode("utf-8"))
