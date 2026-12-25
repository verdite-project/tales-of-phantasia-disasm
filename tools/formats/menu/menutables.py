"""The data of the menus: which ranges, and how each looks as text (docs/formats/menu.md).

A file has a few tables; `text(data)` makes it from {name: bytes}, `back(tree, path)` gives the bytes again. Every range keeps its size.
What cannot be written is an error with the names of the file and of the entry.
"""
import re
import tomllib


class MenuError(ValueError):
    pass


# file -> name of the table -> (address, size, label, what it is)
TEXTS = {
    "main": (0xC27719, 0x42, "Menu_MainTexts", "main page: money, time, the eight lines"),
    "member": (0xC2775B, 0x24, "Menu_MemberTexts", "window of a member, and the lower line"),
    "equip_places": (0xC2834B, 0x24, "Menu_EquipPlaceTexts", "names of the seven places"),
    "equip": (0xC2836F, 0x10, "Menu_EquipTexts", "head of the equipment"),
    "equip_hero": (0xC2837F, 0x1F, "Menu_EquipHeroTexts", "words before the values of the hero"),
    "equip_other": (0xC2839E, 0x15, "Menu_EquipOtherTexts", "words before the values of the others"),
    "status": (0xC28A31, 0x88, "Menu_StatusTexts", "status, all members"),
    "status_hero": (0xC28AB9, 0x15, "Menu_HeroTexts", "status, the hero only"),
    "order": (0xC295D1, 0x15, "Menu_OrderTexts", "window of the fifth member"),
    "swap": (0xC295E6, 0x15, "Menu_SwapTexts", "question who changes"),
    "settings": (0xC2981E, 0x74, "Menu_SettingTexts", "settings; the page scrolls, so rows go up to 63"),
    "slot": (0xC2A656, 0x1A, "Menu_SlotTexts", "a member in a slot; places count from that of the member"),
    "name": (0xC2AAD4, 0x10, "Menu_NameTexts", "name entry"),
    "shop": (0xC2B3D6, 0x10, "Shop_Texts", "shop"),
    "music": (0xC6F6EE, 0x3D, "Menu_MusicTexts", "page of the songs"),
}
WINDOWS = {
    "yes_no": (0xC268FE, 0x40, "Menu_YesNoWindow", "yes and no; only a routine that nothing calls reads it", 8),
    "ask": (0xC2693E, 0xD8, "Menu_AskWindow", "the question after a name is entered", 18),
    "save_ask": (0xC26A16, 0x90, "Menu_SaveAskWindow", "the question on the pages of the saves", 18),
    "colour_bars": (0xC298C3, 0x2C, "Menu_ColourBars", "frame of the numbers of the colours", 11),
}
SCROLL = {
    "main": (0xC2777F, 0x28, "Menu_MainScroll", "main page"),
    "items": (0xC27C76, 0x1C, "Menu_ItemsScroll", "page of the things"),
    "equip_unused": (0xC283B3, 0x1C, "Menu_EquipScroll", "not read"),
    "equip": (0xC283D6, 0x19, "Menu_EquipHeadScroll", "equipment"),
    "status": (0xC28ACE, 0x19, "Menu_StatusScroll", "status, lower part"),
    "status_there": (0xC28AE7, 0x22, "Menu_StatusThereScroll", "status of a member who is there"),
    "status_absent": (0xC28B09, 0x40, "Menu_StatusAbsentScroll", "status of a member who is not"),
    "order": (0xC295FB, 0x13, "Menu_OrderScroll", "order of the party"),
    "settings": (0xC29892, 0x31, "Menu_SettingScroll", "settings: height and value of each row, moved by the page's own scrolling"),
    "strategy": (0xC29F56, 0x28, "Menu_StrategyGradient", "strategy"),
    "save": (0xC2A012, 0x16, "Menu_SaveScroll", "saves"),
    "name": (0xC2AAEB, 0x0A, "Menu_NameScroll", "name entry"),
    "skills_head": (0xC2AEBB, 0x10, "Menu_SkillsHeadScroll", "arts"),
    "skills": (0xC2AECB, 0x1C, "Menu_SkillsScroll", "spells"),
}
LAYERS = {
    "items": (0xC27C3E, 0x0A, "Menu_ItemsLayers", "page of the things"),
    "use": (0xC27C48, 0x0A, "Menu_UseLayers", "the window that asks for a member"),
    "battle_rate": (0xC27C52, 0x07, "Menu_BattleRateLayers", "the window of how often battles come"),
    "name_window": (0xC27C59, 0x0D, "Menu_NameWindowLayers", "the window with the name of a thing"),
}
MAIN = {
    "equip": (0xC283CF, 0x07, "Menu_EquipLayers", "equipment"),
    "name": (0xC2AAE4, 0x07, "Menu_NameLayers", "name entry"),
    "skills": (0xC2AEA6, 0x07, "Menu_SkillsLayers", "arts"),
    "spells": (0xC2AEAD, 0x07, "Menu_SpellsLayers", "spells"),
    "cast": (0xC2AEB4, 0x07, "Menu_CastLayers", "the window that asks for a member to cast on"),
    "shop_list": (0xC2B3E6, 0x07, "Shop_ListLayers", "shop, the list open"),
    "shop_head": (0xC2B3ED, 0x03, "Shop_HeadLayers", "shop, the cursor at the head"),
}
# name -> address, size, label, meaning, numbers of an entry, bytes of a number
PLACES = {
    "main_cursor": (0xC27709, 0x10, "Menu_MainPlaces", "cursor for the eight lines of the main page: x, y", 2, 1),
    "items_blanks": (0xC27C66, 0x10, "Menu_ItemsBlanks", "offsets in the tile map of colours to clear on the page of the things", 1, 2),
    "status_arts": (0xC28A29, 0x08, "Menu_ArtPlaces", "status, names of the arts on the four buttons: offset in the tile map", 1, 2),
    "skills_arts": (0xC2B18A, 0x08, "Menu_ArtNamePlaces", "the same on the page of the arts", 1, 2),
    "music_signs": (0xC2C87F, 0x1E, "Menu_ButtonPlaces", "signs of the buttons on the page of the songs: picture, x, y", 3, 1),
    "save_frame": (0xC2DADF, 0x28, "Menu_SaveFramePlaces", "sprites of the frame on the pages of the saves: x, y", 2, 1),
    "name_lines": (0xC2DC70, 0x0C, "Menu_NameLinePlaces", "lines under the letters of the name: x, y", 2, 1),
    "shop_frame": (0xC2E6C0, 0x30, "Shop_FramePlaces", "sprites between the parts of the shop: x, y", 2, 1),
    "unused": (0xC2D8EA, 0x14, "Menu_UnusedPlaces", "not read", 2, 1),
}
LISTS = {
    "art_flags": (0xC26AA6, 0x25, "Menu_ArtFlags", "for each of the 37 arts of the hero: 1 can be put on the buttons for near, 2 far, 3 both; 4 is made of two others", 1),
    "spell_flags": (0xC26ACB, 0x41, "Menu_SpellFlags", "for each skill from 30 on: 1 can be cast in the menu", 1),
    "spell_pages": (0xC26B0C, 0x0E, "Menu_SpellFirst", "two numbers for each of the seven kinds of members: number of the first spell, rows of the list", 1),
    "sort_tiles": (0xC2C876, 0x09, "Menu_SortTiles", "tile of each of the nine signs at the head of the things", 1),
    "letter_order": (0xC2E8BE, 0xF3, "Menu_LetterOrder", "place of each letter of the small font when things are sorted by name", 1),
    "thing_colours": (0xC2E9B1, 0x13F, "Menu_ThingColours", "palette of the picture of each of the 319 things", 1),
    "story_colours": (0xC2EAF0, 0x15, "Menu_StoryColours", "the same for the 21 things of the story", 1),
    "letter_rows": (0xC2B8DF, 0x5C, "Menu_LetterRows", "table of the name entry: two texts of five letters a row", 2),
}
TOWNS = {"prices": (0xC23625, 0x23A, "Shop_TownPrices", "prices of the ten goods 303 to 312, a row for each of 19 towns")}
MAPS = ("front", "back", "windows")         # 7E:3180, 7E:4180, 7E:5180: a place in a list counts from the first


def ranges():
    return {"%s_%s" % (kind, name): row for kind, table in (("texts", TEXTS), ("windows", WINDOWS), ("scroll", SCROLL), ("layers", LAYERS), ("main", MAIN),
                                                            ("places", PLACES), ("lists", LISTS), ("towns", TOWNS)) for name, row in table.items()}


def number(v, low, high, where):
    if type(v) is not int or not low <= v <= high:
        raise MenuError("%s must be a whole number from %d to %d, not %r" % (where, low, high, v))
    return v


def head(lines):
    return "".join("# %s\n" % l if l else "#\n" for l in lines.strip().split("\n"))


def tables(tree, path, known):
    if set(tree) != set(known):
        raise MenuError("%s: tables %s" % (path, ", ".join(sorted("%s %s" % (n, "is missing" if n in known else "is not known") for n in set(tree) ^ set(known)))))


def fill(data, size, byte, where):
    if len(data) > size:
        raise MenuError("%s is too long: %d bytes and only %d are there" % (where, len(data), size))
    return bytes(data) + bytes([byte]) * (size - len(data))


def rows(tree, name, path, keys):
    out = tree[name].get("rows") if type(tree[name]) is dict else None
    if type(out) is not list or set(tree[name]) != {"rows"}:
        raise MenuError("%s: [%s] needs rows = [ ... ] and nothing else" % (path, name))
    for i, r in enumerate(out):
        where = "%s: [%s] row %d" % (path, name, i + 1)
        if keys and (type(r) is not dict or set(r) != set(keys)):
            raise MenuError("%s needs %s" % (where, ", ".join(keys)))
        yield where, r


# ---- lists of texts

def texts_out(data):
    out = [head("""
Words of the pages: which text stands where in which palette.
palette  0 to 7. text  number of the text (assets/text). map  the layer: front, back or windows. x, y  in tiles of 8, y from 32 on
is the lower half of a map of 64 rows. A list may be shorter than it is, but not longer.""")]
    for name, row in TEXTS.items():
        d, at = data["texts_" + name], 0
        out.append("\n# %s\n[%s]\nrows = [\n" % (row[3], name))
        while d[at] < 0x80:
            text, place = int.from_bytes(d[at + 1:at + 3], "little"), int.from_bytes(d[at + 3:at + 5], "little")
            out.append('  { palette = %d, text = 0x%04X, map = "%s", x = %d, y = %d },\n' % (d[at], text, MAPS[place >> 12], place >> 1 & 31, place >> 6 & 63))
            at += 5
        out.append("]\n")
    return "".join(out)


def texts_in(tree, path):
    tables(tree, path, TEXTS)
    out = {}
    for name, row in TEXTS.items():
        d = bytearray()
        for where, r in rows(tree, name, path, ("palette", "text", "map", "x", "y")):
            if r["map"] not in MAPS:
                raise MenuError("%s: map must be one of %s" % (where, ", ".join(MAPS)))
            place = MAPS.index(r["map"]) << 12 | number(r["y"], 0, 63, where + ": y") << 6 | number(r["x"], 0, 31, where + ": x") << 1
            d += bytes([number(r["palette"], 0, 7, where + ": palette")]) + number(r["text"], 0, 0xFFFF, where + ": text").to_bytes(2, "little") + place.to_bytes(2, "little")
        out["texts_" + name] = fill(d + b"\xff", row[1], 0xFF, "%s: [%s]" % (path, name))
    return out


# ---- windows

def windows_out(data):
    out = [head("""
Frames of windows as tile words, a row of the screen each: tile + 1024 * palette + 8192 for the front + 16384 mirrored + 32768 upside
down. The tiles: assets/gfx/menu.""")]
    for name, row in WINDOWS.items():
        d, w = data["windows_" + name], row[4]
        out.append("\n# %s\n[%s]\nrows = [\n" % (row[3], name))
        for at in range(0, len(d), 2 * w):
            out.append('  "%s",\n' % " ".join("%04X" % int.from_bytes(d[k:k + 2], "little") for k in range(at, at + 2 * w, 2)))
        out.append("]\n")
    return "".join(out)


def windows_in(tree, path):
    tables(tree, path, WINDOWS)
    out = {}
    for name, row in WINDOWS.items():
        d = bytearray()
        for where, r in rows(tree, name, path, None):
            if type(r) is not str or not re.fullmatch("[0-9A-Fa-f]{4}( [0-9A-Fa-f]{4}){%d}" % (row[4] - 1), r):
                raise MenuError("%s must be %d words of four hexadecimal digits" % (where, row[4]))
            for w in r.split():
                d += int(w, 16).to_bytes(2, "little")
        if len(d) != row[1]:
            raise MenuError("%s: [%s] needs %d rows" % (path, name, row[1] // 2 // row[4]))
        out["windows_" + name] = bytes(d)
    return out


# ---- HDMA tables

def lines_file(kind, table, keys, size, text, show, make):
    def out(data):
        s = [head(text)]
        for name, row in table.items():
            d, at = data[kind + "_" + name], 0
            s.append("\n# %s\n[%s]\nrows = [\n" % (row[3], name))
            while d[at]:
                s.append("  { lines = %d, %s },\n" % (d[at], show(d[at + 1:at + 1 + size])))
                at += 1 + size
            s.append("]\n")
        return "".join(s)

    def back(tree, path):
        tables(tree, path, table)
        r = {}
        for name, row in table.items():
            d = bytearray()
            for where, x in rows(tree, name, path, keys):
                d += bytes([number(x["lines"], 1, 127, where + ": lines")]) + make(x, where)
            r[kind + "_" + name] = fill(d + b"\0", row[1], 0, "%s: [%s]" % (path, name))
        return r
    return out, back


# ---- places, lists, prices

def places_out(data):
    out = [head("Where things stand on the pages. x and y in pixels.")]
    for name, (_a, _n, _l, text, per, size) in PLACES.items():
        d = data["places_" + name]
        v = [int.from_bytes(d[k:k + size], "little") for k in range(0, len(d), size)]
        out.append("\n# %s\n[%s]\nrows = [\n%s]\n" % (text, name, "".join("  [%s],\n" % ", ".join(map(str, v[k:k + per])) for k in range(0, len(v), per))))
    return "".join(out)


def places_in(tree, path):
    tables(tree, path, PLACES)
    out = {}
    for name, (_a, n, _l, _t, per, size) in PLACES.items():
        d = bytearray()
        for where, r in rows(tree, name, path, None):
            if type(r) is not list or len(r) != per:
                raise MenuError("%s must have %d numbers" % (where, per))
            for v in r:
                d += number(v, 0, 256 ** size - 1, where).to_bytes(size, "little")
        if len(d) != n:
            raise MenuError("%s: [%s] needs %d rows" % (path, name, n // per // size))
        out["places_" + name] = bytes(d)
    return out


def lists_out(data):
    out = [head("Lists of numbers of the menus. Each keeps its length.")]
    for name, (_a, _n, _l, text, size) in LISTS.items():
        d = data["lists_" + name]
        v = [int.from_bytes(d[k:k + size], "little") for k in range(0, len(d), size)]
        w = 2 if name in ("spell_pages", "letter_rows") else 16
        out.append("\n# %s\n%s = [\n%s]\n" % (text, name, "".join("  %s,\n" % ", ".join(("0x%04X" if size == 2 else "%d") % x for x in v[k:k + w]) for k in range(0, len(v), w))))
    return "".join(out)


def flat(tree, table, kind, path):
    tables(tree, path, table)
    out = {}
    for name, row in table.items():
        size, v = row[4] if len(row) > 4 else 1, tree[name]
        where = "%s: %s" % (path, name)
        if type(v) is not list or len(v) != row[1] // size:
            raise MenuError("%s must have %d numbers" % (where, row[1] // size))
        out[kind + "_" + name] = b"".join(number(x, 0, 256 ** size - 1, where).to_bytes(size, "little") for x in v)
    return out


def towns_out(data):
    d = data["towns_prices"]
    v = [int.from_bytes(d[k:k + 3], "little") for k in range(0, len(d), 3)]
    return head("""
Prices of the goods to trade with, things 303 to 312: a column each, and a row for each of the 19 numbers of a town. These things have
no price in assets/stats/things.toml.""") + "\nprices = [\n%s]\n" % "".join("  [%s],\n" % ", ".join("%6d" % x for x in v[k:k + 10]) for k in range(0, len(v), 10))


def towns_in(tree, path):
    tables(tree, path, TOWNS)
    v = tree["prices"]
    if type(v) is not list or len(v) != 19 or any(type(r) is not list or len(r) != 10 for r in v):
        raise MenuError("%s: prices must be 19 rows of 10 numbers" % path)
    return {"towns_prices": b"".join(number(x, 0, 0xFFFFFF, "%s: row %d" % (path, i + 1)).to_bytes(3, "little") for i, r in enumerate(v) for x in r)}


def signed(d):
    return "scroll = %d" % int.from_bytes(d, "little", signed=True)


def both(d):
    return "main = 0x%02X, sub = 0x%02X" % (d[0], d[1])


SCROLL_OUT, SCROLL_IN = lines_file("scroll", SCROLL, ("lines", "scroll"), 2, """
Vertical scrolling of the layer with the letters: for so many lines of the screen this value. The letters are 8 dots high and the rows
of the menu 12 apart, which is made here. A table may be shorter than it is, but not longer; lines 1 to 127.""", signed, lambda x, w: number(x["scroll"], -32768, 32767, w + ": scroll").to_bytes(2, "little", signed=True))
LAYERS_OUT, LAYERS_IN = lines_file("layers", LAYERS, ("lines", "main", "sub"), 2, """
Which layers are shown for so many lines of the screen, as the hardware takes them for TM and TS: 1, 2 and 4 for the three layers, 16 for
the sprites. A table may be shorter than it is, but not longer; lines 1 to 127.""", both, lambda x, w: bytes([number(x["main"], 0, 31, w + ": main"), number(x["sub"], 0, 31, w + ": sub")]))
MAIN_OUT, MAIN_IN = lines_file("main", MAIN, ("lines", "main"), 1, """
The same for the pages that set only TM.""", lambda d: "main = 0x%02X" % d[0], lambda x, w: bytes([number(x["main"], 0, 31, w + ": main")]))
FILES = {
    "texts.toml": (texts_out, texts_in),
    "windows.toml": (windows_out, windows_in),
    "scroll.toml": (SCROLL_OUT, SCROLL_IN),
    "layers.toml": (LAYERS_OUT, LAYERS_IN),
    "layers_main.toml": (MAIN_OUT, MAIN_IN),
    "places.toml": (places_out, places_in),
    "lists.toml": (lists_out, lambda tree, path: flat(tree, LISTS, "lists", path)),
    "towns.toml": (towns_out, towns_in),
}


def read(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return tomllib.loads(f.read())
    except FileNotFoundError:
        raise MenuError("%s is missing" % path) from None
    except UnicodeDecodeError as e:
        raise MenuError("%s: byte %d is no UTF-8" % (path, e.start)) from None
    except tomllib.TOMLDecodeError as e:
        raise MenuError("%s: %s" % (path, e)) from None
