# The engine

What runs from power-on, what gives control to what, what one frame does and in which order, and the services that everything uses. What lies where in the ROM: [survey.md](survey.md).

```
python tools/show.py Game_Run                 a routine with its header and those who call it
python tools/emu/frame.py map                 one frame of a mode as it runs: calls, interrupts, DMA, HDMA, each with the line of the picture
python tools/emu/frame.py world|menu|battle|scene [--frames 2] [--at 500]
python tools/emu/frame.py pad                 in which frames a held button counts
```

Modules: `system` (this page), `scene` ([scene.md](scene.md)), `map` and `worldmap` ([map.md](map.md)), `script` ([script.md](script.md)), `battle` ([battle.md](battle.md)), `menu`, `save`, `title` ([menu.md](menu.md)),
`sound` ([formats/sound.md](formats/sound.md)), `packing` ([formats/packing.md](formats/packing.md)).

- [Power-on](#power-on)
- [What gives control to what](#what-gives-control-to-what)
- [Interrupts](#interrupts)
- [A frame on a map](#a-frame-on-a-map), [on the world map and in the menu](#on-the-world-map-and-in-the-menu), [in a battle](#in-a-battle)
- [What goes to the video memory](#what-goes-to-the-video-memory), [HDMA](#hdma)
- [Objects and sprites](#objects-and-sprites)
- [Pad, fades, wind](#pad-fades-wind)
- [Numbers](#numbers), [shapes in the windows](#shapes-in-the-windows)
- [Registers](#registers), [work RAM](#work-ram), [video memory](#video-memory), [save RAM](#save-ram)
- [One value changed](#one-value-changed)
- [What nothing reads](#what-nothing-reads), [Faults of the original](#faults-of-the-original)

## Power-on

`Vector_Reset` (`40:F01A`; the vectors point to bank `$00`, where the last 32 KB of bank `$40` are seen):

1. native mode, stack at `$01FF`, every register of the picture and of the CPU to its start value, fast ROM, `VTIME` = `$0106`; then `Title_Boot` (`C0:BF73`), far away in fast ROM;
2. `Sound_UploadDriver` (`40:F0F0`) loads the program of the sound processor, two songs are asked for;
3. `Title_Restart` (`C0:BFDE`) is the loop that never ends. It clears the memory (`Title_ClearMemory`), fills the random numbers, sets the default settings (`Title_SetDefaults`), then:
   scenes before the title (`Game_Run` with `$00` = 2), the title (`Title_Run`), and what was chosen there.

COP and BRK stop the game: `Vector_Cop` (`40:F002`) switches the picture on and stays in `Vector_Hang`. No code found has either instruction.

## What gives control to what

There is no table of modes. Two loops share the game, and the lower one is called by the upper one.

| Part | Loop | Comes from | Goes to |
|---|---|---|---|
| title | `Title_Run` `C0:79DC` | `Title_Restart` | back with 0 new game, 1 load, 2 sound test, 3 nothing pressed for 7,200 frames |
| the game | `Game_Run` `C7:F724` | `Title_Restart`, with `$00` = 0 new game (it begins with the name entry), 1 load (it begins with that page of the menu), 2 the scenes before the title | back when bit 3 of `sceneFlags` is set (loading or the name entry cancelled, the end of the story) or, in the scenes before the title, a button is pressed |
| - map | in `Game_Run`, `C7:F779` | neither of the two bits below | |
| - menu | in `Game_Run`, `C7:F7C6` | bit 3 of `windowFlags` | the bit falls in `Menu_Close` |
| - world map | in `Game_Run`, `C7:F7EE` | bit 5 of `scriptFlags` | the bit falls when the party goes into a place |
| battle | `Battle_Run` `C1:0000` | `Battle_Play` `C3:ABE2`, from an encounter or a script (`C6:AD15`), from scene 53 (`Title_RunShow`) and from the opening of a new game (`Title_RunOpening`) | returns; `battleResult` 0 won, 1 lost, 2 fled |
| flight over the land | `Title_Fly` `C0:8AEB` | scene 127 (`Title_RunFlight`) and, with the names, the opening of a new game (`Title_FlyNames`), so inside of `Game_Run` | returns; its last picture stands while the next map is loaded |
| sound test | `SoundTest_Run` `C0:C4FF` | `Title_Restart` | returns |
| scene in code | none of its own | the script command `$0F` | see below |

- **A battle stands inside a frame.** The object of the player, the zone or the script calls it, and hundreds of frames later the same turn of `Game_Run` goes on. The video memory and much of the work RAM are used up then: `C6:AD15` loads the map again (`Map_Reload`, `World_LoadParts` for a world map) and calls
  what a scene has left with `Blank_Ask` (`C4:3DBA`) for this purpose. The menu keeps what it uses of the video memory and puts it back.
- **When all have fallen** the persons of the map come and stand round the player, and `C6:97A1` waits for a button. With a saved game it calls `Game_Start` with `$00` = 1, still inside `Game_Run`: the page for loading opens. Without one it jumps to `Title_Restart`, which takes the stack back.
- **A scene** is a routine that makes objects (records in `mapObjects`) and returns. Its objects then run in every frame with all the others. The script goes on at once and waits, if it wants to, for a variable that the object sets.
  Nothing has to know that a scene runs. [scene.md](scene.md) has all 142.
- **A window of text** is no mode either: bits 0 and 1 of `windowFlags`, drawn by the script while the map goes on.
- `Game_Start` (`C7:FC4A`) sets up what `Game_Run` needs, by the same `$00`.

## Interrupts

**The IRQ is the clock, not the NMI.** `NMITIMEN` is `$21` (line counter and pad) while the game runs; `$A1`, with the NMI, only in the flight over the land and in scene 23; `$01` (pad alone) or 0 while something is loaded: at the start, before and after a battle. `Irq_Run` (`C0:0166`) saves the registers, sets D and DB to 0 and jumps by `irqMode` (`$B0`):

| `irqMode` | Routine | When | Does |
|---|---|---|---|
| 0 | `Irq_Return` | `Title_Restart`, behind `Game_Run` | nothing; then the sound stands still |
| 1 | `Irq_RunBattle` `C0:01A1` | battle, twice a frame | line `$D0`: picture off, the other set of HDMA tables; line `$0F`: picture on with `battleBrightness`, clock, sound |
| 2 | `Irq_RunSoundTest` `C0:0287` | sound test | two clocks, sound |
| 3 | `Irq_RunMap` `C0:02D8` | maps, menu, world map, line 0 | clock, sound |
| 4 | `Irq_DriftClouds` `C0:02EB` | the next map is being loaded behind the last picture of the flight | 16 large sprites drift; every eighth frame a step of the colours, clock and sound |
| 5 | `Irq_TurnRiver` `C0:03B2` | the end of scene 23 | 64 sprites with the next picture of the water every eighth frame, clock, sound |

"Clock" is `framesPassed` (`$C1`) one up and the time played (`Clock_Count`, hours stop at 254); "sound" is `Sound_Update` and `Sound_UpdateScript`. A loop that is too slow for one frame loses pictures but no beat of the music, because the sound has its turn here.

**The NMI** (`Nmi_Run`, `C0:0000`) works by `nmiMode` (`$E6`): 0 nothing, 1 sprites and ten bytes of colours, 2 sprites, 3 sprites and a fixed colour that goes through the rainbow. Scene 28 sets 2, scene 23 sets `$FF` (nothing) and then 3. `$FF` in `irqMode` (scene 58) does nothing either.
All others look at bit 7 of `HVBJOY`: `Game_WaitBlank` (`C7:F84D`), `Video_WaitBlank` (`C9:D952`), `Video_WaitFrame` (`C9:D967`).

## A frame on a map

`Game_Run` from `C7:F73A` on. The lines are those of a quiet frame (`python tools/emu/frame.py map`).

| Line | Call | |
|---|---|---|
| 237 | | `frameCounter` one up; end? menu? world map? |
| 237 | `Fade_Run` `C7:FA01` | one step of a fade |
| 237 | `Pad_Read` `C7:F85A` | waits until the console has read the pad |
| 238 | `Map_MoveTiles` | the next picture of moving tiles |
| 239 | `Objects_Run` `C1:FD44` | every record of `mapObjects`: player, persons, scenes, script of a person. If one of them has opened the menu, the turn ends here |
| 0 | IRQ | clock, sound |
| 28 | `Sprites_BuildList` `C2:0187` | the sprites asked for, by depth, to `spriteList` |
| 51 | `Wind_Turn` `C7:FC00`, `Ambience_Update` | flags and noises |
| 52 | `Script_Run` | the event of the map goes on; writes texts and windows |
| 53 | `Map_PrepareCopies` `C6:A864` | what is to be copied, and how many bytes of pictures still fit |
| 54 | `Game_WaitBlank` | |
| 225 | `Map_CopyFrame` `C6:A98E` | picture off, HDMA, copies, scroll registers; picture on at line 236 |

If two frames have passed, or the blank has begun already, `windowTwice` becomes `$FF`: windows then open twice as fast. `Game_WaitBlank` waits for the *beginning* of a blank, so a turn that is late by one line costs a whole frame.

## On the world map and in the menu

World map: `Fade_Run`, `Pad_Read`, `Objects_RunWorld` (`C1:FD96`), `Script_Run`, `Sprites_AddWorld`, `World_PrepareCopies` (`CA:987C`), `Game_WaitBlank`, `World_CopyFrame` (`CA:9909`). There is no `Map_MoveTiles`, `Wind_Turn` or `Ambience_Update`, and `framesPassed` is not taken back to 0.

Menu: `Fade_Run`, `Pad_Read`, **`Fade_Run` again**, `Menu_Run` (`C2:BA8D`), `Sprites_BuildList`, `Menu_PrepareCopies` (`C2:6B71`), `Game_WaitBlank`, `Menu_VerticalBlank` (`C2:6BDE`). So every fade in the menu goes twice as fast.

## In a battle

One step of the battle takes two pictures. The picture has 193 lines, 15 to 207: the rest is time for copies.

| Picture | Line | |
|---|---|---|
| 1 | 208 | IRQ: picture off. End, victory, escape (`Battle_RunVictory`, ...), windows and numbers |
| | 213 | shift of the background, then `C1:F55B`: sprites and tiles of all figures are copied from the ROM to `spritePictures` (7F:E000), 64 bytes at a time |
| 2 | 15 | IRQ: picture on, clock, sound |
| | 175 | done; `Video_WaitFrame` |
| | 208 | IRQ: picture off. The tiles go to VRAM `$6000` (here 4,992 bytes), HDMA on, sprites to OAM, colours and pieces of the background |
| | 246 | waits until `framesPassed` is 2, takes it back, reads the pad into `$8C` (`C1:04AF-04DD`); `C1:05E0`, the flash of the picture |
| | 247 | the hero, timers, members, enemies (`C7:0000`), missiles (`CA:13E0`), the picture of a spell (`C5:0000`) |

What else goes in the blank of a battle, its backgrounds and its HDMA channels: [backdrop.md](backdrop.md). The figures are not kept in the video memory: all that is seen is sent anew every second frame. A step that needs more than two pictures takes them, and the battle goes slower; nothing is left out.

## What goes to the video memory

There is no queue of addresses. Each kind of copy has a bit and fixed cells for its source and place; `Map_CopyFrame` and its two sisters test the bits one after the other, all through DMA channel 0, and clear them at the end.

| Bit of `vramCopies` (`$91`) | Map | World map |
|---|---|---|
| `$01`, `$02` | a row, a column of the front layer (128 bytes, 2 x 64) | two pieces of a row, two of a column |
| `$04`, `$08` | the same of the ground layer | 1,024 bytes of water; 512 bytes in two pieces to `$6A80`, `$6B80` |
| `$10`, `$20` | the same of the third layer | |
| `$40` | part of a window: `windowSource`, `windowPlace`, `windowBytes` | |
| `$80` | texts, 160 bytes: `textSources`, `textPlaces` | |

| Bit of `frameCopies` (`$DA`) | |
|---|---|
| `$01` | moving tiles: `movingSource`, `movingPlace`, `movingBytes` (map only) |
| `$02` | all 512 bytes of `shownColours` to CGRAM |
| `$04` | four rows of text of 64 bytes |

Then always: `spriteCopyBytes` of sprite tiles from 7F:E000 to `$6000`, 544 bytes of `spriteList` to OAM (`Sprites_Send`, `C2:1076`), the scroll registers with the shakes, `mainScreen` and the like. In the menu the bits of `vramCopies` mean something else ([menu.md](menu.md)).

**To colour something** write to 7F:CB00 (`shownColours`) and set bit 1 of `frameCopies`. 7F:CD00 (`fullColours`) is where the fades go back to; a change that is to stay goes to both.

## HDMA

`hdmaChannels` (`$92`) goes to `HDMAEN` in the same blank and is cleared, so who wants a channel asks in every frame. The tables' addresses stand in `hdmaTables` (7E:141B); mode, register and bank of a channel are set once by the one that uses it.
Two flags say which channels get their address from there; they fall in the same blank.

| Cell | On a map | On the world map |
|---|---|---|
| `hdmaTables` + 0 | channel 2, bit 7 of `scriptFlags` | channel 1, bit 4 of `modeFlags` |
| + 2 | channel 3, bit 4 of `modeFlags` | channel 2, the same |
| + 4 | channel 4, the same | channel 3 |
| + 6 | channel 5 | channel 4 |
| + 8 | channel 6 | channel 5 |
| + 10 | channel 7, bit 7 of `scriptFlags` | channel 6, bit 7 of `scriptFlags` |
| + 12 | channel 1, the same | channel 7, bit 4 of `modeFlags` |

- The world map uses the channels 1 to 4 for the matrix of mode 7 and the change to mode 1 above the horizon, 5 for the haze, 6 for the colour math.
- Scenes on maps make two tables in turn (`windowTables`, 7E:924B, and `$800` behind it, by bit 0 of `frameCounter`): one is shown while the other is written.
- In a battle channel 2 and 3 have two tables each (`battleTable2`, `battleTable3`); the IRQ at line `$D0` changes them when `battleTablesOn` says so.

## Objects and sprites

`mapObjects` (7E:2000) holds 48 records of `$50` bytes, the struct `MapObject`: `kind`, place, direction, picture. `Objects_Run` calls the routine of each kind from `Object_Routines` (`C1:FE12`, 151 kinds, three bytes each); `Objects_RunWorld` does the same with the
first 18 records. A routine must give X back as it was. The first record is the camera and what the buttons do (or `menuObject` in the menu), the fifth, at 7E:2140, the player. `Object_Find` (`C1:FDE8`) looks for a free one and answers with the carry: **set means that there is none**, and many scenes do not look. A record ends itself by `kind` = 0.

A routine that wants to be seen asks, it does not write to the sprite list: `Object_Draw` (`C2:03B4`) for a picture of a person or thing, `Sprite_Ask` (`C2:1019`) for one small sprite. `Sprites_BuildList` sorts by depth, 128 levels (`spriteLevels`), and writes the 544 bytes. The tiles of large pictures are
copied from the ROM to 7F:E000 in each frame, so a picture has no fixed place in the video memory. What does not fit in this frame (`spriteCopyLimit`) is sent in the next one.

## Pad, fades, wind

- `pad1Held`, `pad1Pressed`, `pad1Fresh` (`$A6`, `$A2`, `$A4`): down, new in this frame, new or repeated. A held button is repeated from the 20th frame on, every second frame; X and B at once ([fault](#faults-of-the-original)). Only the first pad is read. A battle reads the
  pad for itself, and uses these cells for the pictures of the figures.
- `fadeKind` (7E:1417): 1 lighter, 2 darker, 3 from white, 4 to white, 5 full brightness at once. `fadePause` is the number of frames between two steps, 0 is two steps in a frame.
- `Wind_Turn`: `windDirection` (0 to 7) and `windForce` (0 to 3) change by chance; flags and weather cocks follow.

## Numbers

| Routine | |
|---|---|
| `Random_Next` `C3:E793` | 16 bits: 55 numbers (`randomNumbers`), mixed anew when all are used, each less the one 24 places before. `Random_Fill` fills them from one start value, and the same start gives the same chance. It is filled at the title (`randomSeed` + `$9631`) and when a game is loaded (`randomSeed` + `$3711`) |
| `Math_Multiply`, `Math_Divide`, `Math_DivideLong`, `Math_MultiplyByte`, ... | `C3:E4EC` on; in and out in `$00-$07` or `$20-$25`. The multiplier of the console is used, division goes bit by bit |
| `Math_Angle` `C3:E3DB` | direction from one point to another in steps of 10 degrees: 0 right, 9 down, 18 left, 27 up |
| `Math_CosineSine`, `Math_CosineSineFine` | of 10 or 2.5 degrees, 256 = 1 |
| `Math_TurnTo` `C3:E4AA` | turns a direction by one step to a point |
| `Sine_Table` `C7:FD5E` | sine of 128 steps for a circle, 256 = 1, a word each; the cosine is the entry 32 steps on (+ 64 bytes) |

Most have two entries: `jsr` within the bank (`...Near`) and `jsl` for the others.

## Shapes in the windows

Circles, beams and stars of light are window 1, one pair of edges for each line. Three steps: clear the edges (`Shape_Clear`), draw into them (`Shape_Ellipse`, `Shape_Polygon`, `Shape_Rectangle`), make an HDMA table (`Shape_MakeTable`). The program has all this twice: `Shape_...` (`C0:A309`) for the
128 lines of a battle, `Window_...` (`C8:EFEA`) for the 224 lines of a map.

## Registers

- **D is 0** everywhere but in the reset and in a few loops that write many registers. Cells `$00` to `$33` are free for each routine; `$88-$8A` is the address for jumps through a table.
- **DB** is `$7E` or `$00`. Both see 7E:0000-1FFF, where all shared cells lie, so most routines work with either. `$00` is needed for registers with short addresses, `$7E` for the tables from 7E:2000 on, `$7F` in the unpacker and where tiles are made. Scripts, objects and scenes run with `$7E`
  and reach registers by long addresses; the copies in the blank with `$00`.
- **Index registers have 16 bits**, A has 8 or 16; who needs which stands in each header. Most routines save the flags with `php`.
- **Arguments** go through `$00` to `$33`, A, X, Y; X is mostly the record. Success is told by the carry.

## Work RAM

The RAM files of the modules (`db/modules/*/ram.txt`) name the cells. `in=` there means that a cell has this meaning only in these routines.

| Range | |
|---|---|
| `$00-$33` | work cells |
| `$34-$67`, `$86-$87`, 7E:0100-010E | sound |
| `$83-$85`, 7E:103E-10AB | chance |
| `$90-$92`, `$DA` | what the next blank copies |
| `$93-$9F` | masks of the buttons, as chosen in the settings |
| `$A2-$A7` | pad; in battles tiles of the figures |
| `$B0-$CA` | interrupts, battle |
| `$D5-$DD`, `$E2-$E6` | stacks of the scripts, time played, `nmiMode` |
| 7E:010F-01FF | stack, down from `$01FF` |
| 7E:0200-0FFF | settings and battle |
| 7E:10AC-12CB | sprite list |
| 7E:12CC-15A3 | map, world map, scripts, menu: the state of the game. `Game_Start` clears it from 7E:12EE on |
| 7E:2000-2EFF, 2F00-31FF | objects; small sprites. In a battle missiles and numbers |
| 7E:3180-617F | tile maps of the three layers; edges of the windows in scenes |
| 7E:6180-657F | record of the map |
| 7E:65E1-6A90 | pictures shown in a battle |
| **7E:6A91-7090** | **the six members** (struct `Fighter`), behind them their arts and spells |
| 7E:8169-8968 | the eight enemies; the colours of scenes and of the title |
| **7E:8969-8BE8** | **the bag**, 320 kinds and 320 numbers |
| 7E:8C4B-9C4A | HDMA tables |
| 7E:9C4B-9D4A | levels of the sprites; while the objects run, which of them stand in the way |
| **7E:9D4B-9E4A** | **variables of the scripts**, the first 96 saved |
| 7E:9E4B-AE4A, AE4B-BE4A | kinds of the ground, zones |
| 7E:BFA0-FF00 | the script of the map; the menu keeps video memory here (to 7E:F79F), a battle its sprites, missiles and the colours of the background (to 7E:D57F). It is unpacked again afterwards |
| 7F:0000-7FFF | the three layers of the map, a byte for each cell ([map.md](map.md)); where blocks are unpacked for loading |
| 7F:8200-9AFF, 9B00-CAFF | metatiles, moving tiles; on the world map its cells; in a battle the kinds of enemies (7F:8000-A93F) and groups (7F:C000-EBE5) |
| 7F:CB00, CD00 | colours that are shown, colours that are meant |
| 7F:CF00 | the object of each person |
| 7F:D100-DFFF (to EF7F for a song) | one block that is being unpacked |
| 7F:E000-FFFF | tiles of the sprites of this frame |

What is printed fat goes into a saved game; the whole list is in [menu.md](menu.md).

## Video memory

Addresses in words. `frame.py` prints the first line of each mode.

| | Mode | Layers: map, tiles | Sprites |
|---|---|---|---|
| map | 1 | BG1 `$5000`, `$0000`; BG2 `$5400`, `$1000`; BG3 `$5800`, `$4000` | `$6000` |
| world map | 7; 1 above the horizon | mode 7 `$0000-$3FFF`; BG1 `$5C00`, `$4000`; BG2 `$4C00`, `$4000`; BG3 `$5400`, `$5000` | `$6000` |
| menu | 0 | BG1 `$5000`, BG2 `$5400`, BG3 `$5800`, all with the letters at `$7000`; BG4 `$4400`, `$4000` | `$6000` |
| battle | 1 | BG1 `$5400`, `$0000`; BG2 `$5400`, `$2000`; BG3 `$5C00`, `$4000` | `$6000` |

Sprites on maps: `$6000` the pictures of this frame, `$6600-$6BFF` where scenes load theirs, `$6C00-$72FF` and `$7A00-$7FFF` two common blocks (`Map_LoadCommonGraphics`), `$7300` on the letters.
The menu keeps `$4400-$5FFF` and `$6400-$6BFF` and puts them back.

## Save RAM

8 KB at B0:6000, three slots. No part of this module touches it; the fields and the check sums are in [menu.md](menu.md), tools in [emulator-runs.md](emulator-runs.md).

## One value changed

`Pad_Read` compares the counter of each button with `$14`. Said before the run: with `$28` at `C7:F999` Down is repeated from the 40th frame on and nothing else changes; with `$A3` at `C7:F9E5` (test `pad1Pressed`, as at the other buttons) B waits for its 20th frame, and X, left as it is, repeats at once.

```
python tools/emu/frame.py pad
python tools/emu/frame.py pad --poke C7:F999=28,C7:F9E5=A3
```

| Button | Original: frames in which it counts | Changed |
|---|---|---|
| Down | 0, 21, 23, 25, ... | 0, 41, 43, 45, ... |
| Left, R, Y | 0, 20, 22, 24, ... | the same |
| B | 0, 2, 4, 6, ... | 0, 20, 22, 24, ... |
| X | 0, 1, 2, ... 21, then every second (X opens the menu: while that is loaded no turn runs, and the cell stays as it was) | the same |

20 or 21 depends on whether the press falls on an even frame.

## What nothing reads

`python tools/unrefcheck.py` looks for a jump, a table or a far address to each label of the database; the lines of `db/unreferenced.txt` are those without one. These are of the engine and of the scenes:

| Place | | |
|---|---|---|
| `Unused_IrqBottom` | `C0:0269` | an older lower half of the battle interrupt |
| `Unused_MultiplySigned`, `Unused_JoinWindows`, `Unused_SetPoint`, `Unused_WaveEdges` | `C0:A404`, `A4A4`, `AD1E`, `AD3C` | the last bends a shape by a wave |
| `Unused_SpriteTakeFar`, `Unused_SpriteWords` | `C2:1041`, `10FC` | |
| `Unused_MultiplyPpu`, `Unused_SquareRoot`, `Unused_RandomSimple` | `C3:E54C`, `E670`, `E6F7` | a root by taking off odd numbers; another source of chance, `seed * 5 + $3711` |
| `Unused_Circle` | `C3:E84B` | tangent, cosine, sine of 0 to 80 degrees |
| `Sine_Table64` | `C7:FEDE` | a circle of 64 steps |
| `Unused_WindowSetPoint` | `C8:F88E` | |
| `Unused_LoadBlock211`, `FireFlickers_Unused` | `C4:81BC`, `F7FC` | |
| `Vector_Cop` | `40:F002` | only by a fault |
| scenes 25, 29, 30, 63 | [scene.md](scene.md) | in the table, but no script begins them |
| `C0:F000-FFFF` | | the copy of the last bytes of bank `$40` |

**A battle can play itself**: `battlePlaysItself` (7E:08A7) makes `Battle_Run` press buttons by chance and win after 3,600 steps; nothing sets it ([backdrop.md](backdrop.md#what-nothing-uses)). No menu for tests is among them. The sound test is reached from the title; the viewers `Title_WindowTest` and `Title_ChooseGroup` are not ([menu.md](menu.md)).

## Faults of the original

Those of the scenes are in [scene.md](scene.md#faults-of-the-original).

| Where | What happens | How to see it |
|---|---|---|
| `Pad_Read` `C7:F919`, `C7:F9E2` | For X and B `pad1Fresh` is tested where the others test `pad1Pressed`: they repeat at once instead of after 20 frames | `frame.py pad`, above |
| a picture of a spell, `C5:C184` | Nine arrows on an arc at the angles 80, 88, ... 144 of 144: the last one reads four bytes behind `Math_CircleFine`, which ends at `C3:EB78`. Eight arrows are to be seen, the ninth starts far outside | skill 36 of the job list `skills`: with the target at 248, 64 the first eight start 80 pixels round it, the ninth at 739, -7425 |
| `Shape_CutStart` `C0:A8E4`, `Window_CutStart` `C8:F44A` | A level side that leaves the picture to the left or right is not cut in x: in its line only the low byte of the outer end counts. An upright side that leaves it above or below is not cut in y: it is drawn in front of the table or behind it | both routines called in the emulator with shapes of our own: the triangle (-50, 50), (100, 50), (100, 80) has 206 for 100 as right edge of line 50; the rectangle 100 to 140 from y -30 on writes 30 bytes in front of the table, down to y 260 it writes 133 behind that of `Shape_Polygon` |
| `randomSeed` `$83` | Nothing counts it: it is what the work RAM holds at power-on, and `Title_Restart` keeps it. After each loading the chain of chance begins at the same place | in the emulator, with empty RAM, `Random_Fill` gets `$9631` at each start; the cell is 0 after 5,000 frames |
| `Shape_Polygon` `C0:A75B`, `Window_Polygon` `C8:F2C1` | X and Y come back exchanged | the same calls |
| `Math_TurnTo` `C3:E4AE` | Counting up goes from 34 to 0: direction 35 is left out | called again and again: 31, 32, 33, 34, 0, 1; downwards 1, 0, 35, 34 |
| `Math_Angle` `C3:E3DB` | The difference in y is taken one too small (`sbc` behind a `cmp` that clears the carry) | called: a point straight to the right gives 35, not 0, one straight to the left 19, not 18; 3 to the right and 3 down gives 3; the same point gives 27 |
| `Math_Multiply` `C3:E4EC`, `Shape_Multiply` `C0:A309` | A carry between the two middle products is lost: the product is `$1000000` too small for large factors | called: `$FFFF * $FFFF` gives `$FEFE0001`. No call of the game lost one in the jobs of 151 scenes, 91 skills, 21 battles, 24 maps and the menu |
| `Object_DrawWide` `C2:0C69`, `Object_DrawStretched` `C2:0E7F` | When 128 small sprites are reached in the mirror picture of a wide object, or in the middle of a column of a stretched one, a word stays on the stack | called with a list that is nearly full: the first stops the game; the second goes on in the code at `C2` + the address of the record + 1, which stops it for 27 of 44 records. In play the most were 58 of 128 (scenes 76 and 86; on maps 44) |
| `Fade_Run` `C7:FA01` | The last of the 32 steps of the fades from white and to white is made in `shownColours`, but its bit of `frameCopies` is not set | in the emulator, map 0032, `fade 3, 1`: 50 of 256 colours stay one step short of white; from white 49 stay one step too bright |
| `Figure_HideAll` `C1:F54E` | It clears 512 bytes at 7E:0E5C; the table there has 482: the first 15 `randomNumbers` become 0 at each battle | seen in the emulator in the frame in which a battle begins; the next mixing of the numbers fills them again |
| `Irq_DriftClouds` `C0:02EB` | Clock and sound have their turn only in every eighth frame | the time played falls behind before the title; nobody sees it, the game starts it at 0 |
