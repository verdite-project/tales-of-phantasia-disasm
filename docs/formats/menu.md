# Menus

`tools/formats/menu/` turns the data of the menus into eight text files in `assets/menu/` and back: 62 ranges, 3,189 bytes. What the pages do with them:
[../menu.md](../menu.md). The addresses, sizes and labels stand in `tools/formats/menu/menutables.py` and in `db/assets/menu.txt`, which `cli.py manifest` writes from it.

```
python tools/formats/menu/cli.py extract     # assets/menu/ from the ROM
python tools/formats/menu/cli.py verify      # out and back in a fresh directory, compared with the ROM
python tools/formats/menu/menutest.py errors # what cannot be written is refused
python tools/formats/menu/menutest.py mod    # a changed file of each kind is in the new ROM
python tools/build.py --mod                  # a game with the changed files
```

| File | Bytes in the ROM | What it holds |
|---|---|---|
| `texts.toml` | five a text, `$FF` behind the last: palette, number of the text, place | words of 15 lists. The place is a word: bits 12-13 the map (0 `7E:3180` front, 1 `7E:4180` back, 2 `7E:5180` windows), bits 6-11 the row, bits 1-5 the column |
| `windows.toml` | tile words, row by row | frames that are copied into a tile map as they are |
| `scroll.toml` | three a line, 0 behind the last: lines of the screen, value | vertical scrolling of a layer in the course of the screen, by HDMA |
| `layers.toml` | three a line, 0 behind the last: lines, TM, TS | which layers the screen shows where |
| `layers_main.toml` | two a line, 0 behind the last: lines, TM | the same for pages that set only TM |
| `places.toml` | bytes, or words where the header says so | cursors, sprites of frames, offsets in tile maps |
| `lists.toml` | bytes, words for `letter_rows` | what may be put on buttons or cast, order of the letters, palettes of the pictures of things |
| `towns.toml` | three a price | goods to trade with: ten prices for each of 19 towns |

Every range keeps its size, because the code has the numbers of rows and the ends of the lists as constants. A list of texts, a scrolling and a table of layers end with a sign, so
they may be shorter; the rest is filled with that sign and nothing reads it. For more text on a page, move the list: the label in `db/assets/menu.txt` is the only name for it.

- **Rows of 12 dots.** The letters are 8 dots high and stand in a normal tile map; `scroll.toml` moves the layer a few dots after each row. A text in a row that no line of the
  table shows is there and cannot be seen.
- **The settings** have the heights in `scroll.toml`, but the page scrolls and reckons its values anew for each frame (C2:98EF).
- **Not read**: `scroll.toml` `equip_unused` (C2:83B3) and `places.toml` `unused` (C2:D8EA). Nothing in the ROM has their address or one a few bytes in front of it.
- **Elsewhere**: the words themselves are in `assets/text`, the pictures and the font in `assets/gfx` ([gfx.md](gfx.md)). Tables of routines (keys, steps, use of things) are
  code and stay in the database.
