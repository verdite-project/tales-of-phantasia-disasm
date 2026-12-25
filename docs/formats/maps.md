# The files of the maps

The codec `maps` (`tools/formats/maps/`) has the maps with their metatiles, tiles, colours and changes, and the world maps. What the things mean and which code reads them: [map.md](../map.md).

```
python tools/formats/maps/cli.py verify           both ways, and the comparison with the ROM
python tools/formats/maps/cli.py errors           edits that must be refused, and some that must build
python tools/formats/maps/cli.py stats            counts
python tools/formats/maps/cli.py sheets           the pictures for Tiled anew, after a change of tiles, metatiles or colours
python tools/formats/maps/cli.py render 002 060   pictures of maps in build/maps/pictures/
```

It takes 818 packed blocks (2,291,708 bytes) and the directory of the maps from the codec `packed` through the hook `packed_blocks`, and has five ranges of its own (`db/assets/maps.txt`): the lists of changes, the enemies and the metatiles of the worlds and
the two areas of colours. The records of the worlds are source.

| In `assets/maps/` | |
|---|---|
| `map/NNN.tmx` | a map: its cells, and its record as properties. 543 files; map 543 has the record of map 542 |
| `metatiles/front_NN.txt`, `ground_NN.txt`, `third_NN.txt` | 121 sets of metatiles |
| `tiles/low_NN.png`, `high_NN.png`, `third_NN.png`, `moving_NN.png` | 139 sets of tiles |
| `palettes/colours_42.txt`, `colours_da.txt` | the colours |
| `changes.txt` | lists of cells that change while the game goes on |
| `directory.txt` | the order of the records |
| `world/` | the four world maps |
| `look/` | tilesets and pictures for Tiled, made from the rest. Nothing reads them back |

A `.tmx`, `.txt` or `.png` file in `map`, `metatiles`, `tiles` or `palettes` whose name is none of these is refused: it would change nothing. A set cannot be added, only changed.

A thing that several maps use exists once, under its name. The names count the blocks of each kind in the order of the ROM.

## A map

The TMX file opens in the editor [Tiled](https://www.mapeditor.org/) (format 1.10, [sources](../sources.md)). Its layers from back to front as the game draws them:

| Layer | |
|---|---|
| `third` or `thirdOwn` | BG3; `thirdOwn` has a block for itself |
| `ground` | BG2 |
| `front` | BG1 |

Whether a tile is before or behind the persons and the other layer is said by its metatile, so the picture in Tiled shows the metatiles whole, without the priority.

- A cell is the number of the metatile + the first number of the tileset; the layer `front` needs tiles from `front_NNN`, and so on. Cells cannot be turned over.
- A layer of another size than the map has its width and height as properties; the cells beyond it stay empty.
- 544 maps have 492 layouts. The first map with a layout has the cells; another one has the property `cellsOf` with the number of that map, and no layer. `thirdCellsOf` is the same
  for the block of a third layer. The number of blocks is that of the ROM: a map can take the cells of another map, but a file with `cellsOf` cannot get cells of its own.
- The properties of the map are its record; [map.md](../map.md#the-record-of-a-map) has them all. A name of a set can be replaced by another name of the same kind. Numbers that lead nowhere in the program are refused: there are 50 scripts, 45 backgrounds of fights, 80 sets of groups of enemies, and a set of
  moving tiles must hold all its pictures. The flags that only say which parts are there follow from the parts.
- The ground layer has at most 4,096 cells.

## Metatiles

```
017: 114/2 115/2 130/2h 131/2!  33
```

The four tiles upper left, upper right, lower left, lower right: number / palette, then `h`, `v` for turned over and `!` for in front. In a set `ground_NN` the kind of the ground follows, with a list of the kinds at the top of the file. Kinds 21 to 30 are refused: the game has no routine for them and would jump into other data (`C6:CD5E`).

## Tiles

Indexed PNG files in the colours of a map that uses them. The index is the number of the colour in the game: 16 x palette + value, for the third layer 4 x palette + value. The tile itself has only the value. In the picture it has the palette that most metatiles
give it; the pixels of one tile must come from one row of the palette, and which one does not matter. Tiles that no metatile uses have palette 0. Index 255 fills the place behind the last tile. The width is free.

## Colours

`colours_42.txt` and `colours_da.txt` are lists of colours, eight in a line, 5 bits for each part (so `#F8` is the brightest). `[map_07]` or `[sprites_012]` says that a palette begins here: 112 colours for a map, 16 for persons. Palettes overlap, so the marks
cannot move, and a change of a colour changes all palettes around it. Fights, title and scenes have their colours here as well.

## Changes

```
change 3: 4
list 4 map=149
 front 28,20=0:0/2 28,22=152 27,21=158
 ground 10,12=33+1*4
```

The first lines say which list a number stands for. In a list `x,y=m` is one cell, `x,y=a+s*n` are n cells to the right with a, a + s ..., and `x,y=a:b:c/n` are cells side by side, the same in n rows; `_` leaves a cell as it is.
`like N by x,y` is list N, so many cells farther.

## The world maps

`world_1024.tmx` to `world_1027.tmx` have 256 x 256 squares. All four use `metatiles.txt`, `tiles.png` (256 colours, the index is the colour) and `water.png`, eight pictures of the tiles 240 to 255. `battles.txt` has for each 16 x 16 squares of the first three
worlds a number, and what it stands for: for each kind of ground the background of the fight and the enemies. The 20 lists have room for 70 kinds of ground together, and the original uses all of it: a new line needs another one to go.

## Changed maps in a game

```
cp -r assets my-assets
python tools/build.py --build-dir build/my-game --mod --assets my-assets
```

- The banks of the maps have no free space. A changed block is packed tighter than the original, then its neighbours; that gives 350 to 1,500 bytes in a bank. If a change needs more, the build stops and says how many bytes are missing. Drawing a whole set of tiles
  anew is usually too much.
- `packedtest.py mod`, a part of `make check`, changes three layouts, a set of tiles and a background, builds that game and reads it, without the emulator.
- In the emulator: map 2 with a changed ground and its tileset `low_33` with 24 changed tiles showed in all 53,760 pixels what `maprender.py` draws from the changed files, on the four maps that use them
  (`python tools/formats/maps/mapcompare.py compare OUT --assets my-assets/maps`). Map 8 with four other cells in `front` and `ground`: no different pixel, and the party stops in front of the cells of kind 32.
