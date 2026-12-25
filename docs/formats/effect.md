# The pictures of the spells out of tiles

The codec `effect` (`tools/formats/effect/`) has the pictures that the spells put into the map of layer 3 (C5:6A38-86CD, C5:F11A-FFF3) as text: `assets/effect/pictures.txt`. The tiles are in `assets/gfx/effects/`, and
[effect.md](../effect.md) says which spell uses what.

```
python tools/formats/effect/cli.py verify       both ways, the comparison with the ROM, 15 wrong edits that must be refused and 3 right ones
python tools/game/figureview.py spell A         the spell $A in the running game: its pictures against the map in VRAM
```

A tile is written `number/palette`, then `h` and `v` for a turned one and `!` for one with priority, as in the maps of the codec `gfx`.

| In the file | In the ROM |
|---|---|
| `picture NAME W,H`, then H lines of W tiles | width, height (bytes), W x H words. `Effect_PutBlock` C5:13F2 |
| `packed NAME W,H from TILE lines NAME` | width, height, the word of the first tile, the address of the lines (word). `Effect_PutPackedBlock` C5:146F |
| `bytes NAME W,H from TILE lines NAME` | the same. `Effect_PutByteBlock` C5:1552, and turned `Effect_PutByteBlockMirrored` C5:15E9 |
| `lines NAME`, for `packed`: `run N` or `run1 N` | $FF or 1, N: the numbers go on from first tile + N |
| `tiles N N ...` | 0, then a byte for each tile, added to the first tile |
| `lines NAME bytes`: `run N F F ...` | N, then a byte for each tile: its number is first tile + N + its place in the line, and F (`.` for 0, else `$40`) goes into the upper byte of the word |
| `flags NAME W,H` | only the bytes F: the blade of ThunderBlade, C5:A0B1 |

`NAME+3` for lines means from the fourth line on. Several pictures share the lines `Steps` (C5:82D6), which only count up by 16: for these the sheet holds the picture as it is seen, 16 tiles wide.

What an edit may do: other tiles, palettes and turns; another size and another first tile for `packed` and `bytes`, when their lines fit it. `picture` and `flags` keep their size, and lists of lines their length, because the
pictures lie one behind the other and the names of all are fixed (`tools/formats/effect/list.txt`). Everything else is refused with file and line.

Not in the file: C5:69E9-6A37, five short tables for HDMA and the waves of the mist (`Effect_ShowLines` and the ones behind it), which are data of the program; and the twelve bytes C5:FFF4-FFFF, which no operand, table or constant names.
