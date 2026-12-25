# Persons and things of the maps

The codec `actor` (`tools/formats/actor/`) has the pictures, animations, sprites and numbers of what moves on maps: 61 ranges, 23,716 bytes in `C2:1106-15E8`, bank `C6` and
`CA:A693-F24E`. The tiles are the PNG sheets of `gfx` ([gfx.md](gfx.md)); here stands only where in a sheet a pose is. What the game does with all this: [../actor.md](../actor.md).

```
python tools/formats/actor/cli.py verify        both ways, and the comparison with the ROM
python tools/formats/actor/actortest.py errors  files made wrong on purpose: each must be refused with file and line
python tools/formats/actor/actortest.py mod     changed files, built into a ROM, and the ROM read again
python tools/game/actorview.py draw 0           all poses of picture 0 as a PNG
```

| In `assets/actor/` | | In the ROM |
|---|---|---|
| `pictures.txt` | 255 pictures with 2,891 poses | `Picture_Records`, `CA:A693` |
| `animations.txt` | 31 animations | `Animations`, `Animation_Steps`, `C2:1106` |
| `sprites.txt` | 44 lists of sprites that behaviours draw themselves | bank `C6` |
| `numbers.txt` | 13 lists: frames of a step, heights, scales, ways, finds | bank `C6` |

A line is a row, words are separated by spaces, `#` begins a comment. Each file explains its columns in its head.

## pictures.txt

```
picture 0: palette 7  size 1 2  shadow 1  depth 39
  actors/41_9804 96,0        1 2  -    # 0
```

| | |
|---|---|
| `palette` | palette of the sprites, 0 to 7 |
| `size` | width and height in sprites of 16 x 16 pixels |
| `shadow` | width of the shadow in sprites, 0 for none |
| `depth` | added to the place in the order of the sprites; 37 for most persons, 39 for the heroes |
| a pose | sheet and upper left corner in pixels, width and height in sprites, `h`, `v`, `hv` or `-` for turned over |

- `0 0` as size of a pose is one sprite of 8 x 8 pixels.
- Poses 0 to 15 of a person that walks: up, right, down, left, four steps each. Behaviours and scripts name the others by number.
- A picture may have more or fewer poses, and poses may share tiles. `CA:F24F-FFFF` is free, 3,505 bytes; a pose takes 6 bytes.
- `+16` behind a corner: the pose begins 16 bytes behind the start of a tile. That is so for the 106 poses of `actors/42_7100`, whose tiles begin at `42:70F0`.
- `$BBAAAA` instead of a sheet: the tiles are in none. Eleven poses: `41:FFDF`, `42:70F0`, `4B:A4CE`, `4B:A4EE`, `4B:A540`, and address 0 in pose 21 of pictures 1 and 3, whose game data name no tiles.
- Pictures 131, 147, 158, 159 and 172 take their tiles from sheets of the fighters.
- In the ROM: a word for each of 256 pictures, 0 for none (254); a head of 6 bytes (palette, width of the shadow less 1, width, height, 1 with a shadow, depth); then 6 bytes
  for each pose: address of its first piece (3), turned over (bit 5 h, bit 6 v), width, height.

## animations.txt

`pose frames` shows a pose for so many frames after the first; `on N` goes on with line N, and takes a frame; `end D` turns the person to `up`, `right`, `down` or `left` and lets it walk again, `end stay` keeps
the pose. While the person is outside the picture (x not from -32 to 255 or y not from -48 to 239) its animation waits, `C6:C663`. The script command `animate person, n` starts one. All 31 together have 1,188 bytes and bank `C2` has no room behind them: a longer animation needs a shorter one elsewhere.

## sprites.txt and numbers.txt

A list whose name has `depth` behind it says its length itself and may get more lines; the others have as many as the code reads. A tile is `$0A0/6/2hv`: number, palette, priority, turned over.

`Person_StepFrames` is the only place where the walk of a person has its rhythm: line `speed / 64`. Speeds that no person uses have 0 there. The speed itself is an argument of the scripts
(`create_person`, `walk_to`, cell 25 of `set_person`).
