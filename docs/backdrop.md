# The stage of a battle: how it begins, its background, what is sent when

Code: module `backdrop` (`C3:ABE2-E3A6`, the camera and the bands `C1:0707-0A45`, the scroll registers `C1:AEFF`); the loop itself is `Battle_Run` (`C1:0000`, module `battle`). The rules are in [battle.md](battle.md), the figures in [figure.md](figure.md), the frame of a battle and its interrupts in
[engine.md](engine.md#in-a-battle).

```
python tools/emu/frame.py battle                       one step of a battle, line by line
python tools/show.py Battle_SetUp
python tools/game/backdrops.py check                   the table below is as in the ROM
```

## From the map into the battle and back

`Battle_Play` (`C3:ABE2`) is called for an encounter or by a script (`C6:AD15`), by the title for its show and by the first battle of the game. Before it stand `battleGroup`, `battleBackground`, `battleMode`. In a job for the emulator the action `{"battle": "A", "ground": "2"}` does it (first lines of `tools/game/emu.py`).

1. `Battle_SetUp`: the song (30 groups have their own, `Battle_SongGroups`; all others $23), then with the picture off letters, signs, colours, windows, HDMA tables, the background, and the IRQ at line 208.
2. `Battle_Run` until the end.
3. `Battle_FadeOut`: one level darker in each frame. Colour math and HDMA are off again. Who has called loads the map again.

## The picture

Mode 1. Layers 1 and 2 share **one** tile map of 64 x 32 at `$5400`: layer 1 shows its upper 16 rows, layer 2 the lower 16. Layer 3 has the windows (map `$5C00`, letters from `$4000` on). The tiles of layer 1 begin at `$0010`, those of layer 2 at `$2120`; the colours `$30` to `$7F` are free for the background.

- **Speed.** A layer goes `layer1Speed` / 32 pixels for each pixel of the camera (`battleCameraX`, at most 8 pixels in a step). With `bandsOn` layer 1 is cut into bands (`bands`: lines and speed, `bandShifts`: a shift for each): the ground runs faster the nearer it is, by HDMA channel 1.
- **Column by column.** Where the table below says so, the video memory has only 33 columns of a picture that is wider. The rest waits in 7F:0000, 512 bytes for a column of 16 tiles. When the camera moves on, `Battle_Run` copies the next column over the one that has left
  (`layersWithColumns`, `columnCopies`). A spell that needs 7F:0000 calls `Backdrop_Restore` afterwards.
- **Heat.** `backdropHeat` lets the bands of the desert tremble, 36 steps, from a table at `FF:7E5D`.
- **Riding.** On `$23` the hero sits on a winged horse (`heroRides`), and on `$01` and `$02` leaves drift through the picture at times.

A new background: a routine in the table `Backdrop_Routines`, which needs the two pictures, `Text_SetColours`, one routine of the group `Backdrop_Map...` for each half of the map, and the cells from `layer1Speed` to `columnCopies`; the smallest one to copy is `Backdrop_Deck`.
A new set of colours for an old one is 20 bytes: `Backdrop_GrassYellow`. Two more tables go by the same number: `Backdrop_RestoreRoutines` and `Backdrop_StartRoutines`.

## The backgrounds

"Blocks" are packed blocks in the order in which they are loaded: pictures, and for some a byte for each tile with its colours. "By columns" names the layer that gets its tiles column by column. Pictures as files: `assets/gfx/fights/`.

<!-- backgrounds: written by tools/game/backdrops.py -->

| | Routine | What | Blocks | Colours | Speed of the layers 1, 2 | By columns |
|---|---|---|---|---|---|---|
| $00 | `Backdrop_Castle` `BE6D` | The ruins of a castle in front of a pale sky. | 0062, 0014 | `DA:4D68` | 32, 16 | 2 |
| $01 | `Backdrop_ForestBlue` `C087` | The forest in blue green. | 0021, 0006, 0043 | `DA:4DA8` | 26, 16 | 1 |
| $02 | `Backdrop_ForestAutumn` `C09B` | The forest in brown. | 0021, 0006, 0043 | `DA:4E08` | 26, 16 | 1 |
| $03 | `Backdrop_ForestSnow` `C0AF` | The forest under snow. | 0021, 0006, 0043 | `DA:4E68` | 26, 16 | 1 |
| $04 | `Backdrop_Forest` `C0C3` | A forest with red flowers; the four forests only differ in their colours. | 0021, 0006, 0043 | `DA:4EC8` | 26, 16 | 1 |
| $05 | `Backdrop_Cliff` `C259` | A rock and clouds in the evening. | 0030, 0009 | `DA:4F28`, `DA:4F88` | 26, 16 | 1 |
| $06 | `Backdrop_Hills` `C3EB` | Hills and clouds. | 0023, 0002, 0003 | `DA:4FA8`, `DA:4F48` | 32, 16 | 2 |
| $07 | `Backdrop_Desert` `C5FC` | Sand with pillars of stone. The far part trembles in the heat (backdropHeat). | 0042, 0007, 0011 | `DA:4FE8` | 28, 16 | 1 |
| $08 | `Backdrop_Cave` `C8F2` | A cave of dripstone. | 0029, 0031 | `DA:5048` | 26, 16 | none |
| $09 | `Backdrop_Birches` `CA65` | Birches in the snow. | 0032, 0012, 0005 | `DA:56E8` | 26, 16 | none |
| $0A | `Backdrop_Hall` `CC61` | A dark hall with carved pillars and lamps. | 0035, 1185 | `DA:5068` | 26, 16 | 1 |
| $0B | `Backdrop_Hall11` `CC4D` | The hall in green. | 0035, 1185 | `DA:5088` | 26, 16 | 1 |
| $0C | `Backdrop_Hall12` `CC39` | The hall in red. | 0035, 1185 | `DA:5688` | 26, 16 | 1 |
| $0D | `Backdrop_Hall13` `CC25` | The hall in violet. | 0035, 1185 | `DA:50A8` | 26, 16 | 1 |
| $0E | `Backdrop_Hall14` `CC11` | The hall in yellow. | 0035, 1185 | `DA:56A8` | 26, 16 | 1 |
| $0F | `Backdrop_Hall15` `CBFD` | The hall in purple. | 0035, 1185 | `DA:56C8` | 26, 16 | 1 |
| $10 | `Backdrop_Stairs` `CDDB` | Stairs of stone. | 0044, 0008 | `DA:50C8` | 26, 16 | 1 |
| $11 | `Backdrop_Deck` `CF55` | The deck of a ship. | 0049, 1184 | `DA:50E8` | 32, 16 | 1 |
| $12 | `Backdrop_Grass` `D02D` | A meadow, line by line faster towards the front. | 0041, 0013, 0016 | `DA:5128` | 38, 16 | none |
| $13 | `Backdrop_GrassYellow` `D041` | The meadow, yellow. | 0041, 0013, 0016 | `DA:5168` | 38, 16 | none |
| $14 | `Backdrop_GrassDark` `D055` | The meadow, dark. | 0041, 0013, 0016 | `DA:51A8` | 38, 16 | none |
| $15 | `Backdrop_GrassSnow` `D091` | The meadow in the snow. | 0041, 0013, 0016 | `DA:51E8` | 38, 16 | none |
| $16 | `Backdrop_GrassPale` `D07D` | The meadow, pale red. | 0041, 0013, 0016 | `DA:5228` | 38, 16 | none |
| $17 | `Backdrop_GrassNight` `D069` | The meadow at night. | 0041, 0013, 0016 | `DA:5268` | 38, 16 | none |
| $18 | `Backdrop_Rocks` `D25C` | Grey rocks. | 0028, 0037 | `DA:52A8` | 26, 10 | none |
| $19 | `Backdrop_Cave25` `C8DE` | The cave, colours 2. | 0029, 0031 | `DA:52E8` | 26, 16 | none |
| $1A | `Backdrop_Cave26` `C8CA` | The cave, colours 3. | 0029, 0031 | `DA:5308` | 26, 16 | none |
| $1B | `Backdrop_Cave27` `C8B6` | The cave, colours 4. | 0029, 0031 | `DA:5328` | 26, 16 | none |
| $1C | `Backdrop_Cave28` `C8A2` | The cave, colours 5. | 0029, 0031 | `DA:5348` | 26, 16 | none |
| $1D | `Backdrop_Cave29` `C88E` | The cave, colours 6. | 0029, 0031 | `DA:5368` | 26, 16 | none |
| $1E | `Backdrop_Cave30` `C87A` | The cave, colours 7. | 0029, 0031 | `DA:5388` | 26, 16 | none |
| $1F | `Backdrop_Cave31` `C865` | The cave, colours 8. | 0029, 0031 | `DA:53A8` | 26, 16 | none |
| $20 | `Backdrop_Cave32` `C850` | The cave, colours 9. | 0029, 0031 | `DA:53C8` | 26, 16 | none |
| $21 | `Backdrop_Cave33` `C83B` | The cave, colours 10. | 0029, 0031 | `DA:53E8` | 26, 16 | none |
| $22 | `Backdrop_Cave34` `C826` | The cave, colours 11 of 11. | 0029, 0031 | `DA:5408` | 26, 16 | none |
| $23 | `Backdrop_Sky` `D5C0` | Above the clouds; the hero rides a winged horse (heroRides). | 0075, 0045 | `DA:5428` | 44, 16 | none |
| $24 | `Backdrop_Tapestry` `D4C7` | A hall with a tapestry and a beam of light. | 0033, 0001, 0304 | `DA:5468` | 32, 8 | 1 |
| $25 | `Backdrop_Tapestry2` `D4B3` | The tapestry, less light. | 0033, 0001, 0304 | `DA:54C8` | 32, 8 | 1 |
| $26 | `Backdrop_Tapestry3` `D49F` | The tapestry, darker. | 0033, 0001, 0304 | `DA:5528` | 32, 8 | 1 |
| $27 | `Backdrop_Tapestry4` `D48B` | The tapestry, darkest. | 0033, 0001, 0304 | `DA:5588` | 32, 8 | 1 |
| $28 | `Backdrop_Beach` `D898` | Sand and the sea. | 0036, 0025 | `DA:5748` | 16, 8 | 1 |
| $29 | `Backdrop_Wall` `DA1F` | A wall of bricks with a flag; it is one layer, the other one stays empty. | 0018, 0017 | `DA:5788` | 16, 0 | none |
| $2A | `Backdrop_Study` `DC15` | A room with books and a window. | 0053, 0004, 0026 | `DA:57C8` | 24, 8 | 1 |
| $2B | `Backdrop_Fortress` `DDB5` | A tower and a wall of wood. | 0019, 0055 | `DA:5868` | 16, 16 | none |
| $2C | `Backdrop_Space` `D74E` | Violet space, for group $152 alone (Battle_SetUp). | 0020, 0305, 0024, 0073 | `DA:55E8`, `DA:5648` | 32, 8 | 1 |

<!-- end of backgrounds -->

## What is sent in the blank

`Battle_Run` sends the tiles of the figures and OAM in each step; everything else has a bit:

| Bit of `battleCopies` (`$B7`) | |
|---|---|
| `$01` | the map of the windows, 2,048 bytes (`BattleText_SendMap`) |
| `$02` | large letters, `largeTextBytes` (`LargeText_Send`) |
| `$04` | the rows of the third layer (`BattleText_ShowRows`) |
| `$08`, `$10` | two rows of the map of the windows in each step, going down (`$08`) or up (`$10`): a window opens and closes |
| `$20`, `$40` | the upper 1,280 bytes of that map; the lower 768, to `$5E40` |
| `$80` | four rows out of 7E:5200, moved by 7E:066A |

| Bit of `battleCopies2` (`$B8`) | |
|---|---|
| `$01` | the colours behind the windows, 7E:F780 to 7E:6180, by `mvn` and not to the video memory |
| `$02`, `$04` | tables for the HDMA channels 2 and 3 |
| `$08` | the colours `$30` to `$7F` out of `backdropColoursNow` |
| `$10` | tiles of a spell, `effectTileBytes` from `effectTileSource` to `$4C00` |

HDMA channels: 1 the bands of layer 1, 2 and 3 free for spells, 5 the colour 0 behind the windows (`WindowColours_Make`), 6 the place of the third layer (`battleRows`), 7 which layers are seen in which lines (`layerBandsShown`: no window at the top, one row, two rows).
The rows of a list in a window stand 12 lines apart, though the map has 8 or 16: channel 6 moves each row to its place, and that is also how a list scrolls (`listScroll`).

## What nothing uses

- **A battle that plays itself.** With `battlePlaysItself` (7E:08A7) not 0, `Battle_Run` presses buttons by chance (`C1:0508`), and after 3,600 steps the enemies count as gone. The title clears the cell (`C0:8A05`, `C0:8A91`), `C1:04F1` reads it, nothing sets it: a search for its address in all operands finds these three.
  Played: 1 written there in a battle against group 0, with `ownPlaySteps` 3,540: the enemy is alive at step 3,595 and `enemiesLeft` is 0 at step 3,600.
- `Unused_MapLowSwapped` (`C3:B61A`): a way to lay the tiles that no background uses.
- The heads of the five tables `BattleText_Rows...`, 75 bytes: the code writes the same values itself. `Backdrop_StartRoutines` has three entries more than there are backgrounds.

## Faults of the original

- `Battle_SetUp` puts the third table of `layerBands` one byte too early, over the end of the second (`C3:B0FA`): with a window of one row the sprites are not switched off below line 208. No effect, the picture is off from there on.
- The mountains behind the tapestry (`$24` to `$27`) are one screen wide, and `Backdrop_MapLowMirrored` (`C3:B5A6`) makes the second screen by turning the first. It takes `$2D` where the last tile is `$31`, so the outline of the mountains breaks at the edge of the two screens,
  and from column 14 of the second screen on the tiles are those of two rows below. Seen with group 0A in front of `$24`: the break stands in the picture; the wrong rows do not, because layer 2 moves at most 64 pixels and only 8 columns of the second screen are ever shown.
- `Backdrop_Grass` writes 19 into `bandCount` and copies 17 bands, `Backdrop_Fortress` 26 and 18; the others are what the last battle left. No effect: the bands that are copied fill the 128 lines of the picture, the rest is behind the windows.
- `LargeText_Send` has eight copies of the same routine for eight lengths (`C3:BA40-BAFD`); they differ in a number that nothing reads.
