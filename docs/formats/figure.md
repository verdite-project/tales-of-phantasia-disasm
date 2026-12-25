# The figures of the battles

The codec `figure` (`tools/formats/figure/`) has the poses, films, pictures and sprites of members, enemies, missiles and sparks, and the boxes for hits, as text in `assets/figure/`. The tiles are in `assets/gfx/fighters/`. What the
program does with them: [figure.md](../figure.md).

```
python tools/formats/figure/cli.py verify            both ways, the comparison with the ROM, 20 wrong edits that must be refused and 4 right ones
python tools/formats/figure/cli.py count             how many things of each kind
python tools/game/figureview.py draw members/hero 'pose3_*' OUT.png          look at pictures, with --tree DIR those of changed files
python tools/game/figureview.py check                each tile that is named lies in a sheet
```

| File | |
|---|---|
| `members/*.txt` | hero, healer, witch, archer, summoner, four guests, the Pegasus |
| `enemies/*.txt` | one for each figure; kinds that look alike share it (C8:023B) |
| `missiles.txt`, `sparks.txt` | by `shotFilm` and by the kind of the spark, less 1 |
| `boxes.txt` | boxes for hits, C0:B0FA |

166 ranges, 124,942 bytes (`cli.py verify`): 734 films, 1,955 pictures, 1,773 lists of sprites, 98 tables, 390 boxes (`cli.py count`).

## The words

A file has the parts of `tools/formats/figure/list.txt` as `[name]`, in this order; each begins at a place that the program names, so none can be left out. `#` begins a remark. Numbers are decimal, or hexadecimal behind `$`.

```
table poses                       films, by the number of the pose; none for no film
  0 pose0
  1 none

film pose0                        frames and picture, one step after the other
  8 pose0_1
  8 pose0_2
  4 nothing                       no picture
  1 hide                          the word 1
  again                           the end: from the start; or: from 16, goes on at that frame; or: goes on, with what lies behind it in the ROM

picture pose0_1 at -4,0 sprites pose0_1 palette 5 flip h boxes body18 strike203

sprites pose0_1 size 7,7          width and height in units of 4 pixels, which count when the figure is turned
  16    0    0 DB_B44A/0          size, X, Y, first tile: sheet and number of the tile
  8    16    8 DB_B44A/22 hv
sprites shadow0_1 size 7,2 fixed  tiles that lie in VRAM all the time, by their number
  16    0    0 $01C4
```

- `at` may be left out, and then the picture has no two bytes for it. `boxes` has the box of the body and that of the weapon, `none` for no box; without the word the picture has no room for them, and the program must not ask.
- A tile is `SHEET/NUMBER`: the file `assets/gfx/fighters/SHEET.png` and the tile counted in 8 x 8 as the sheet has them. A sprite of 16 x 16 takes four tiles one behind the other: upper left, upper right, lower left, lower right.
- A name of another file is written `file:name`. All that a film or picture names must lie in the same bank (C3 members, C9 enemies, C8 missiles and sparks), since the addresses have 16 bits.
- `bytes` keeps what is no such thing. Names with `unused_` belong to what nothing leads to; it may be taken out. The banks C3 and C9 are full: a longer film or picture there needs that room, else the build says how many bytes are missing.
- Boxes: `body` left, top, right, bottom from the place of the figure; `strike` first the width with which it is turned, then the same four.

## Changes

Any list may become longer or shorter; the pointers are made anew, and what stands behind it in the bank moves (`build.py --mod`). **The banks C3 and C9 are full**: what is added there must be taken away elsewhere in the bank, and the
`unused_` things are
the first choice: `enemies/unused` has 1,512 bytes in C9, the hero's three `unused_picture` in C3 have 110. The build says how many bytes are missing.

New tiles: change the PNG of a sheet; it keeps its size. The tiles that no list names (`figureview.py check`, 462) are free for new ones.

A step of a battle has room for 256 tiles of all figures together, less what 16 x 16 pixels need in steps of four; more than that are left out, and the fault 2 of [figure.md](../figure.md) shows itself.
