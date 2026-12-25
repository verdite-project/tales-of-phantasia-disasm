# Pictures that are not of the maps

The codec `gfx` (`tools/formats/gfx/`) has backgrounds of fights, title, portraits, scenes, menus, the font, and the tiles of persons, fighters and effects as PNG, and tile maps as text. The tiles of the maps are in [maps.md](maps.md).

```
python tools/formats/gfx/cli.py verify       both ways, the comparison with the ROM, and edits that must be refused
python tools/formats/gfx/cli.py list         every file with its source, form and palette, and the packed blocks that no codec has as files of its own
```

282 files: 167 packed blocks (1,343,424 bytes unpacked), through the hook `packed_blocks`, and 115 ranges of tiles that lie in the ROM as they are (1,669,088 bytes, `db/assets/gfx.txt`).

| In `assets/gfx/` | |
|---|---|
| `fights/` | backgrounds of the fights, `far_` and `near_`, with the signs and letters of the fights |
| `effects/` | pictures of the effects, most of them with 4 colours |
| `title/`, `opening/` | title and opening |
| `common/`, `menu/` | what all maps and menus need |
| `portraits/` | faces, and the signs of the zodiac |
| `scenes/`, `flight/` | pictures of scenes on maps, and in flight over the world |
| `maps/` | tile maps: a tile for each place, as `number/palette`, `h`, `v`, `!` |
| `actors/` | sprites of persons and things on maps |
| `fighters/` | sprites of the fights: tiles in the order in which their pictures were cut up |
| `font.png` | 1,632 letters of 16 x 16 pixels |

`tools/formats/gfx/sheets.txt` has a line for each file: where it comes from, form, width, how the tiles lie, palette, and the code that loads it.

## The pixels

The index in a PNG **is the value of the pixel in the game**, whatever the palette shows; only the index is read back. A picture may be changed in any program that keeps an indexed palette. Index 255 fills the place behind the last tile. Size and number of the tiles stay
as they are: the loaders copy a fixed number. A `.png` or `.txt` file with a name that `sheets.txt` does not have is refused.

A changed block of 16 x 16 pixels in `portraits/person_1.png` stood at the same place in the portrait on the status page of the menu, in the emulator.

The palette is:

- that of the code that loads the picture, where one stands in the ROM beside it (column `palette` of `sheets.txt`),
- else **grey**, value 0 black and the highest one white. This holds for pictures whose colours only the running game chooses: effects, all sprites of the fights, most persons.

## Not among the pictures

- The pictures of fighters are cut into tiles, and the sheets show them as they lie in the ROM; the lists that put them together are in `assets/figure/` ([figure.md](figure.md)). Those of the persons on maps are in `assets/actor/` ([actor.md](actor.md)).
- Packed blocks that hold no plain tiles, or whose form is not known: `0000`, `0306` and others; `cli.py list` names them all. Known among them are the kinds of ground of the maps' metatiles (in `assets/maps/metatiles`), the matrix tables of the world maps
  (`0185`, `0191`), an attribute for each tile of the near backgrounds of fights (`0304`, `0305`, `C3:B838`), the program of the sound CPU (`0215`), scripts and samples.
- Between the ranges: `D9:E8B0-FFAF` is a table for mode 7 (`Effect_Mode7Scales`), `E0:6A62-7001` cosine and sine of 360 degrees, 256 for 1; `E0:FE3C` and `FF:9E0F` on are read by scenes in bank C0 (`C0:AD75`, `C0:9C97`). Rests that nothing names: `EF:2E78-3077`, `4B:A429` on, and the leftover `4B:C000-FFFF`.

A change of a packed picture has to fit into its bank ([packing.md](packing.md)); plain tiles keep their size.
