# Maps

How a map is stored, loaded, drawn and walked on, and the world maps. The code is in the modules `map` (parts of `C4`, `C6:6E4A-DDF4`) and `worldmap` (`CA:74BA-A671`,
`CB:0000`), the unpackers are in `packing` ([packing.md](formats/packing.md)). The files that the maps become: [formats/maps.md](formats/maps.md). The scripts and the behaviour of the persons are not here.

```
python tools/formats/maps/cli.py stats          the counts of this page
python tools/formats/map_directory.py           the parts of the directory
python tools/show.py Map_Load                   a routine, by name or address, with its header
```

There are 544 maps, 0 to 543, and four world maps, 1024 to 1027. `mapNumber` (`7E:1380`) has the number.

## The picture

Mode 1 with three layers of metatiles, each 16 x 16 pixels.

| Layer | | Tile map in VRAM | Tiles |
|---|---|---|---|
| front, BG1 | what stands before and behind the persons, by the priority bit of its tiles | `$5000` | `$0000` and `$2000`, 4 bpp |
| ground, BG2 | what the party walks on; it alone has kinds of ground and zones | `$5400` | the same memory, but its numbers count from `$1000` on (`BG12NBA` = `$10`) |
| third, BG3 | far view, clouds, light, water; or for texts only | `$5800` | `$4000`, 2 bpp |

The game shows columns 8 to 247; the windows cut off the rest. A tile map holds 16 x 16 cells, 32 x 32 tiles, and is a ring: `Map_ScrollLayers` (`C6:9D67`) writes a row or a column whenever a layer has gone 16 pixels, and
`Map_CopyFrame` (`C6:A98E`) copies it in the next blank. A tile map is written anew by `Map_DrawLayers` (`C6:86D3`) after loading and after a change of the map.

**What moves.** The player stands still in the middle and the layers go; near an edge of the map it is the other way round (`Map_MovePlayer`, `C6:9ACD`). Each layer has a speed for x and y: at 512 it goes as far as the player,
at 256 half as far. A layer can also have a motion of its own, added in every frame.

## The record of a map

`EF:3800` is a packed directory: a word for each map leads to its record; 543 records, two maps have the same one. `Map_LoadRecord` copies it to `mapRecord` (`7E:6180`). Three routines read it: `Map_Load`
(`C6:7089`, a new map), `Map_Reload` (`C6:7AFF`, after a fight), `Map_Swap` (`C6:7FF6`, in the middle of a script). The column "Read" names the place in `Map_Load`; "Property" is the name in the TMX file.

| Bytes | Property | What it is | Read |
|---|---|---|---|
| 2 | `script` | number of the script, to `Map_LoadScript` | `C6:714A` |
| 3 | (with the metatiles) | block of 256 bytes: the kind of ground of each metatile of the ground layer, to `7F:8200` | `C6:7A77` |
| 7 x 3 | `spriteColours` | addresses of 16 colours each for the sprite palettes 0 to 6; 0 leaves the palette as it is. Palette 7 is the same on all maps | `C6:7A97` |
| 3 | `tilesLow` | block of tiles, 16,384 bytes to VRAM `$0000` | `C6:7176` |
| 3 | `tilesHigh` | block of tiles, 16,384 or 20,480 bytes to VRAM `$2000`; `$FFFFFF`: those in memory stay (map 0 only) | `C6:71C4` |
| 3 | the cells | block of the front and the ground layer, to `7F:0000` | `C6:7208` |
| 3, 3 | `metatilesFront`, `metatilesGround` | blocks of four tile words for each metatile, to `7F:8300` and `7F:8B00` | `C6:721A`, `C6:7237` |
| 3 | `colours` | address of 112 colours, for 16 to 127 | `C6:7255` |
| 1, 1 | `doorNarrow`, `doorWide` | pictures of the opening door, one and two cells wide: `C4:3E52` makes it a thing of kind 8 | `C6:7291` |
| 4 | `speedFront` | speed of the front layer in x and y | `C6:72A7` |
| 4 | `speedGround` | the same of the ground layer, 512 on every map | `C6:72B5` |
| 2 | `flags` | `mapFlags`, below | `C6:72C3` |
| 2 | `colourMath`, `flags` | `mapColourMath`, below | `C6:72CA` |
| 1 | `mirrorDistance` | how far below a person its picture in a floor that is a mirror stands, in steps of 2 pixels (`C2:0588`) | `C6:72D3` |
| 1 | `battleGround` | background of a fight that begins here | `C6:72DA` |
| 1 | `battleSteps` | steps to the next fight: this number, + 0 to 31 by chance (0 to 63 from 44 on), + an eighth of the average luck of the party (`Encounter_AverageLuck`, `C6:942D`), - 16, or 1 when that is below 0 (`Encounter_DrawSteps`, `C6:ACAD`); 0: no fights by chance | `C6:72E6` |
| 2 | `enemies` | number of the list of enemies (`C6:94A6`) | `C6:72EF` |
| 2 | `enemiesLater` | only with bit 13 of the second flags: the list that counts while `7E:14A5` is `$0402` | `C6:7316` |
| 4 x 3 or 10 | `moving1` to `moving4` | only with `movingTiles`: sets of moving tiles, below | `C6:73DA` |
| 4 | `driftFront` | only with bits 1 or 2: own motion in x and y, in 1/256 pixels for each frame | `C6:7462` |
| 4 | `driftGround` | only with bits 3 or 4, so on no map; it would be loaded, but nothing adds it to the ground layer | `C6:747C` |
| 4 | `driftThird` | only with bits 5 or 6 | `C6:7496` |
| 2 | `thirdTo` | only with a third layer, as all below: where in VRAM its 8,192 bytes of tiles go | `C6:74D9` |
| 2 | `thirdFrom` | only with bit 12 of the second flags: first byte of the block that is copied | `C6:74F0` |
| 3 | `thirdLayout` | only with bit 8 of the second flags: a block with the cells of the third layer; else they stand behind the ground layer in the first block | `C6:7513` |
| 3, 3 | `tilesThird`, `metatilesThird` | block of tiles, 2 bpp, and of metatiles, to `7F:9300` | `C6:7532`, `C6:7598` |
| 4 | `speedThird` | speed of the third layer | `C6:75C5` |

**A layer** in memory is eight bytes, of which byte 1 is the width and byte 3 the height in cells, and a byte for each cell, row by row. The front layer comes first, the ground follows, then the third.

### `mapFlags` (`7E:139B`)

| Bit | Name in the file | |
|---|---|---|
| 0 | (has a third layer) | the parts from `thirdTo` on are there |
| 1, 2 | `frontDriftsFree`, `frontDrifts` | either: the front layer has a motion of its own (`C6:9D6D`); bit 1: it does not go with the player (`C6:9B2D`) |
| 3, 4 | `groundDriftsFree`, `groundDrifts` | the same for the ground: set on no map, and only the loaders look at them |
| 5, 6 | `thirdDriftsFree`, `thirdDrifts` | the same for the third layer (`C6:9D9D`; bit 5: `C6:9B64`) |
| 7, 9 | `frontRepeats`, `thirdRepeats` | outside of the layer it begins again at the other side (`C6:8B36`, `C6:A293`); without the bit metatile 0 is shown |
| 8 | `steps` | every 16 frames of walking a small thing appears at the player's feet (`C6:8CD2`) |
| 10 | `thirdAdded` | the third layer is the sub screen and is added to the others or taken from them (`C6:7791`) |
| 11 | `coveredByThird` | a person is covered where the third layer is not empty (`Map_CheckCovered`, `C6:DD7C`) |
| 12 | `spritesInFront` | persons begin on priority 3 instead of 2 (`C6:771E`, `C2:05B4`) |
| 13 | `flag13` | set on no map, no reader |
| 14 | `movingTiles` | the four sets are there, and `Map_MoveTiles` works |
| 15 | `covered` | every person is covered |

Scripts and their effects set and clear bits of it while the map runs.

### `mapColourMath` (`7E:139D`)

The low byte goes to `CGADSUB` when the third layer is added.

| Bit | Name | |
|---|---|---|
| 8, 12, 13 | | the parts `thirdLayout`, `thirdFrom`, `enemiesLater` are there |
| 9 | `lights` | the map is dark, and three things that the party can use make it lighter, one colour each (`C6:E97E`, `C6:EA31`, `C6:EA5B`: `7E:14B1`) |
| 10 | `unread10` | set on 250 maps; no code reads it: all instructions that name `7E:139D` or `7E:139E` were looked through (`python tools/show.py 7E:139D`) |
| 11 | `mirrorsAbove` | a person before a mirror wall gets priority 3 when less than two cells of mirror are above it, else 2, and the picture stands 32 pixels lower than without the bit (`C6:CF9D`) |
| 14, 15 | `unread14`, `unread15` | set on no map |

### Metatiles, tiles, colours

- A metatile has four tile words in the order upper left, upper right, lower left, lower right, as the console has them: tile, palette, priority, turned over.
- The colours 0 to 15 are the same on all maps: 1 to 7 from `DA:4940`, 8 to 15 constants of `Map_LoadCommon` (`C6:6E4B`), for the texts. The palettes of the third layer have four colours, so its tiles use the colours 0 to 31.
- **Moving tiles.** A set is a packed block of pictures, the place in VRAM, the bytes of a picture, the number of pictures, how many turns one stands, and a pause of the first one (`$FF`: at random). `Map_MoveTiles` (`C6:A6C8`) looks at one of the four sets in
  each frame, so a turn is four frames.
- Blocks that the next map uses too are not loaded again (`lowTiles`, `highTiles`, `thirdTiles`).

## The ground

`Map_Load` writes a byte for each cell to `groundKinds` (`7E:9E4B`): the kind of its metatile. Bit 7 says that the cell is a zone, whose number stands in `groundZones` (`7E:AE4B`). So a map has at most 4,096 cells.
In each frame of a step `Ground_ActOnPlayer` (`C6:CC4F`) and for other persons `Ground_ActOnObject` (`C6:CCFD`) call the routine of the kind through `Ground_Actions` (`C6:CD85`), for 0 to 20.

| Kind | | Kind | |
|---|---|---|---|
| 0, 1 | nothing | 12, 13 | from here on the person is on the lower, the upper level |
| 2 | hurts: 1/64 of the life every 16 frames, never the last point | 14, 15 | closed for those on the lower, the upper level |
| 3 | the floor is a mirror | 16, 17 | a small sprite covers the feet, for example grass |
| 4 | the wall is a mirror | 18 | hurts, with a sound |
| 5, 7 | slope up to the right, 1:2; 5 is slower | 19 | half the speed |
| 6, 8 | slope down to the right, 1:2; 6 is slower | 20 | keeps footprints |
| 9, 10 | slopes 1:1 up and down to the right, slower | 31 | only the party walks here |
| 11 | steep stairs, slower | 32, 33 | closed; 33 a counter, across which one speaks |

34 is closed for those on the ground only; no map has it. A thing 32 pixels or more above the ground is not asked.

**Zones** are no part of the record. The map's script makes them, a cell or a rectangle at a time (commands $21 and $22, `C4:0D76`, `C4:0DE2`), and takes them away ($36, $37, `C4:1EB2`, `C4:1EEE`). The number says what starts:

| Number | |
|---|---|
| below 96 | the button, in the cell before the player (`Zone_RunByButton`, `C6:DBFE`) |
| 96 to 127 | a thing on the map that is moved into it (`Zone_RunByObject`, `C6:DCCB`) |
| 128 and more | the player steps in (`C6:CC4F`); it runs again only after leaving |

`Zone_RunNumber` (`C6:DD1F`) looks for the number in the list at the start of the map's script, four bytes for each start: kind (2 is a zone), number, place of the commands. **Exits** are zones as well: their script has the command that changes
the map (`C4:0F4B`), with the map and the cell; so there is no table of exits.

## What changes on a map

`Map_Changes` (`CB:0068`) has 310 numbers for 203 lists of cells that get another metatile: opened chests, bridges, broken walls. A script runs one by its number (command $23, `C4:154F`).

| Numbers | |
|---|---|
| 0-127 | last: a bit in `keptChanges` (`7E:1503`), done again at every loading (`Map_ApplyKeptChanges`, `C6:7947`) |
| 128-255 | undo the number 128 lower |
| 256-309 | hold until the party leaves; a bit in `temporaryChanges` (`7E:1597`), so that they are there after a fight |

Commands $1F and $20 (`C4:1A8F`, `C4:1B07`) set single cells and rectangles without a list.

## Faults of the game

- `Map_FillCells` (`C4:1B07`) for the ground layer looks up the kind of the metatile, but writes the number of the rectangle's first column into `groundKinds`, and always into the first cell. The picture changes, the ground does not.
- `Map_Swap` (`C6:7FF6`) does not know bit 12 of `mapColourMath`. A map with `thirdFrom` that a script goes to in this way is read two bytes off.
- `Zone_RunNumber` (`C6:DD1F`) should keep a script from beginning twice: the numbers of the zones that run stand in a list of one byte each (`eventStack`), but the search takes
  steps of 2. While one runs it misses the end of the list and then finds the number in the map's own list of starts, so no zone begins while another one runs.
- A record without a block of low tiles clears `highTiles`, not `lowTiles` (`C6:717C`, `C6:80C0`). Every map has the block.
- Ground 19, half the speed, halves only the low byte of each step when the person stands on a row of cells (`C6:CF11`): a step of whole pixels stays.
- `World_Swap` takes the size of `worldCells` for the height of the map (`CA:7FFA`): with the party in rows 0 to 24 of a world map the first of the 64 rows comes from behind the
  table, and the others begin at row 0.

## The world maps

`World_Records` (`CB:0000`), 24 bytes for each of the four:

| Offset | |
|---|---|
| 0 | number of the script |
| 2 | block of 256 tiles for mode 7, 256 colours |
| 5 | 256 metatiles, four tiles each (`EF:1800`, not packed), to `7E:AE4B` |
| 8 | colours 16 to 143 |
| 11 | the packed rows, 256 of 256 squares ([packing.md](formats/packing.md)) |
| 14 | block of eight pictures of the tiles 240 to 255, the water: one every eight frames |
| 17 | block of the kinds of ground, to `7F:8200` |
| 20, 22 | width and height in squares |

All four have the same tiles, metatiles, water and kinds. The squares differ, and the colours; the third and the fourth have the same.

**The picture.** Mode 7 has room for 64 x 64 squares of 16 pixels. `World_LoadParts` (`CA:74E5`) unpacks 64 rows around the party to `worldCells` (`7F:8300`), and `World_DrawRowAbove` and its neighbours (`CA:95F9`-`987B`) bring the next row or column. The matrix changes from
line to line by HDMA. Above the horizon the picture is mode 1 with a sky of two layers.

| `worldView` | | Tables built by |
|---|---|---|
| 0 | on foot, seen from above, a little tilted | `World_BuildWalkTables` (`CA:958C`) |
| 1 | in flight, turned by `viewAngle`, from `viewHeight` | `World_BuildFlightTables` (`CA:9265`) |
| 2 | a far view that the game never shows: the program writes 0 and 1, the scripts 1 | `World_BuildFarTables` (`CA:9418`) |

The scales come from a block of columns (`EC:D000`, for the far view `EE:2123`), 65 for the cosine and as many for the sine, 256 bytes each. Far lines fade into the colours of the haze: `World_MakeFade` (`CA:7C04`) makes 16 copies of the colours,
and near square (64, 240) the whole land takes them. A take-off (`CA:88DE`) and a landing (`CA:8A1C`) go from one view to the other. Scripts can move, raise, turn and scale the view (`CA:A226`-`A5CA`).

**The flight** begins with `confirmButton` when bit 2 of `keyItems + 2` is set (`CA:8456`). In the emulator, from the world map on foot with that bit set by hand: the view rises by 3 in each frame up to `flightHeight` ($FF at first), then `worldView` is 1 and the
compass is there; left and right turn; `targetButton` with left or right moves without a turn; `confirmButton` adds 8 to `flightSpeed` in each frame up to 255, and `viewHeight` is `flightHeight` - `flightSpeed` / 16; up and down change `flightHeight` by 2 between $8E and $101; `cancelButton` does nothing above
closed ground, and above open ground turns the view north, goes down by 3 in each frame to $70 and ends on foot. The world goes round: behind row 0 comes row 255. With `worldView` set to 2 before the map is loaded, the far view shows the ground flatter, and above the horizon tiles that make no picture.

**The ground.** Kinds from 32 on are closed for the party; the others choose the enemies. The party's step is half a square; at a corner it slides by. The zones of a world map are rectangles, `worldZones` (`7E:9E4B`), five bytes each; the same script commands make them.

**Fights.** `World_BattleSquares` (`CB:20B5`): a number for each 16 x 16 squares of the first three worlds; 21 words lead to lists of five bytes: kind of ground, background, enemies (word), and a byte that nothing reads. The steps to the next
fight are taken from the high byte of the word of the enemies (`CA:8867`), 56 after loading.

**The small map** (`SmallMap_Run`, `CA:9C64`) shows a part of the world with 25 sprites of 16 x 16 pixels and moves by one pixel for two squares; in flight a compass turns in the upper left corner.

## Maps from the files and in the running game

`tools/formats/maps/maprender.py` draws a screen from the files alone. `mapcompare.py play` lets the game go to each map in the emulator and takes a picture without sprites; `compare` counts the pixels that differ, of 53,760.

```
python tools/formats/maps/mapcompare.py play OUT --state STATE.mss --jobs LIST.jsonl
python tools/formats/maps/mapcompare.py compare OUT
```

| Maps | |
|---|---|
| 346 | no pixel differs |
| 12 | none, when the colours are taken from the game: a script has changed them |
| 178 | a script had something on the screen: a window, a text, a fade, a moved view |
| 7 | something else that the program does, see below |
| 1 | 108: the game shows it black |

One of the twelve is 047, whose tiles move at the same time: scene 13 (`Scene_Colours3`, script 10) sets the colours 16 to 111.

The cause of each of the seven was found in the running game, and drawn with it the picture has no different pixel any more:

| Map | What the game does | Drawn again |
|---|---|---|
| 070 | scene 27 (`StoneSeal_Run`, script 13) lets the colours 29 to 31 change places every 32 frames, in a fade, and the colours 60 to 62 of the sign fade up and down | with these six colours as they were in that frame |
| 257 | scene 67 (`Scene_StopColourMath`, script 34) switches the colour math off, so the third layer is not seen | without the third layer |
| 267, 342 | the window with the name of the place closes in the frame of the picture; while it is there HDMA writes the layers that are shown, so the persons stand in the picture too | 190 frames later |
| 270 | `change_map 270` in script 36: list 165 of `changes.txt`, eight cells of the ground | with the list |
| 405 | `change_map 277` in script 37: list 172, nine cells of the front layer, the seal | with the list |
| 436 | `change_map 273` in script 40: list 168, two cells of the ground | with the list |

The world maps on foot (`maprender.world_screen`, with the PPU's way to cut off numbers) came out the same in all 39 pictures of 39 places on the four worlds, haze included; 32 of the places, on three worlds, are in the job lists. Left out are the party and the small map, sprites that cannot be switched off there;
51,560 pixels are compared. The flight is not drawn from the files.

`play` takes the jobs of `tools/emu/joblists/maps_*.jsonl` when `--jobs` is left out, and one of the start states of [emulator-runs.md](emulator-runs.md), `party.mss`; the way to the maps is the action `warp` of `tools/game/emu.py`.
