# The effects of a battle

Code: module `effect` (C5, C6:0000-00DB, C8:061A-8093, CA:13E0-737C and the table D9:E8B0). Records: `Sprite`, `Missile` and `Number` in `db/modules/battle/structs.txt`, cells: `db/modules/effect/ram.txt`. How any of it becomes sprites:
[figure.md](figure.md). What a spell does to HP: [battle.md](battle.md).

```
python tools/game/effectlist.py                  the table of the pictures below
python tools/game/figureview.py spell A 11       battles with these skills: sprites and pictures out of tiles, files against the running game
python tools/game/figureview.py draw sparks 'spark5_*' OUT.png
python tools/show.py Eruption_ShowPillars
```

There are four kinds:

| Kind | Where | Run by | Drawn from |
|---|---|---|---|
| spark (`Sprite`) | 7E:BFA0, 64 of $20 bytes | C1:AB69 | `figure/sparks.txt`, by its kind (`Spark_Show` C8:061A) |
| number (`Number`) | 7E:2F00, 8 of $50 bytes | C1:AB94 | digits in VRAM, put together at 7E:2F00 |
| missile (`Missile`) | 7E:C7A0, 64 of $30 bytes | `Missile_RunAll` CA:13E0, a routine for each of 115 kinds (CA:1424) | `figure/missiles.txt`, by `shotFilm` (`Missile_Pose` C8:0CFA) |
| picture of a spell | cells $06EA to $0726, one at a time | `Effect_Run` C5:0000, a routine for each of 58 (C5:0026) | layer 3, colours, windows, and missiles and sparks of its own |

## What starts what

| Event | Effect | At |
|---|---|---|
| a blow lands | spark 2; critical by chance: spark 5 and a flash of 8 steps (`whiteFlashFrames`); counted as critical by who strikes: spark 4 | C1:3C5E, C7:0751 |
| a blow is evaded or turned away | spark 31 | C1:3D26, C7:081D |
| a blow at a member | also the quake: 2 pixels, every step, for 8 steps | C7:0773 |
| damage or healing | `Battle_AddNumber`; the digits jump up one after the other | C7:07C7 |
| pushed over the ground, a charge | dust, spark 1 | C1:DBA7 |
| somebody dies | spark 3; big enemies spark 22, bosses spark 23 | C1:C51D, C1:C53B, C1:C559 |
| healing of one | lights that rise, sparks 14 to 16 | C1:C5F6 |
| a spell is done | `Battle_BeginSpell` C1:EA49, by its number through the table C1:EA71: a picture, or missiles only | |
| an art of the hero | its action (C1:2E46); what flies are missiles (`Missile_RunSwordWave` and others). Two start a picture: the hurled weapon (spell $49) and SummonShot ($4A) | C1:8E17, CA (kind $28) |

The quake: `quakeFrames`, `quakeHeight`, `quakeWait`, `quakePeriod` ($064A-$064D), run by C1:AFA6, which moves the picture up and down by `$C8`. The flash: `flashFrames`, `flashColour`, `flashKeepsMath`, `flashChange` ($066C-$066F),
run by C1:05E0; $08C6 not 0
forbids both kinds of flashes.

## A picture of a spell

`Effect_Begin` (C5:13A5) looks for the target, sets bit 7 of `battlePause`, so that everybody but missiles of the kinds $51 and up stands still, and writes the number to `battleEffect`. From then on `Effect_Run` calls the routine of the
picture once a step, and that one goes through a table of steps by `effectStep`; each step counts `effectFrame` and says itself when the next one begins. `Effect_End` (C5:6056) gives registers, colours and camera back.

Common helpers: `Effect_BrownFighters` C5:20EB (the fighters turn brown: palette 4 when a member has cast it, 5 to 7 when an enemy has), `Effect_FadeBack` C5:3518, `Effect_CameraToTarget` C5:692D, `Effect_StrikeEnemies` C5:1E21,
`Effect_StrikeMembers` C5:1ED1, `Effect_StrikeScreen` C5:69C3.

**Layer 3.** The tiles come as a packed block, by the number of the spell (C1:EB3E; 29 sheets in `assets/gfx/effects/`), into 7F:8000 and from there to VRAM $4C00; the map is written at 7E:5180 and sent to VRAM $5C00 when bit 5 of `$B7` is set.
158 pictures out of tiles are files ([formats/effect.md](formats/effect.md)); rain, wind and waves are counted out by the program.

**Windows.** Ellipses, polygons and beams are HDMA tables for WH0 to WH3, made at 7E:8C4B and 7E:904B and copied to 7E:8E4B and 7E:924B between two pictures (C1:0467), so that HDMA never reads a half finished table.

**Colour math.** CGWSEL $02 or $20 with CGADSUB: layer 3 on the sub screen (TS by HDMA for lines 16 to 143, `Effect_ShowLines`) is added to the battle, or the window takes COLDATA.

**Mode 7** is used by two, `Distortion` and `MeteorSwarm`: BGMODE by HDMA is mode 7 in lines 1 to 143 and mode 1 for the window below. Distortion reads the tiles of the backgrounds from VRAM into 7F, builds the figure of the target as
tiles of the plane
(`Distortion_DrawTarget` C5:0328), and turns and shrinks it with a table for M7A from `Effect_Mode7Scales` (D9:E8B0, 23 angles of 128 lines); at the end the backgrounds are sent back.

HDMA channel 5 belongs to the gradient of the background (CGADD and CGDATA, table 7E:6180), 6 to the place of layer 3, 7 to TM; spells use 2 to 4.

| | Picture | Spell | HDMA to | |
|---|---|---|---|---|
| 1 | `Distortion` | $11 | BGMODE, M7A, M7B, WH0, WH1, TS | mode 7 |
| 2 | `Eruption` | $05 | WH0, WH1 | |
| 3 | `Storm` | $06 | TS | |
| 4 | `IceTornado` | $07 | TS | |
| 5 | `StoneWall` | $08 | - | |
| 6 | `DeepMist` | $20 | WH0, WH1, COLDATA | |
| 7 | `AcidRain` | $25 | TS | |
| 8 | `RaiseDead` | $30 | TS | |
| 9 | `Barrier` | $29 | - | |
| 10 | `Resurrection` | $2F | WH0, WH1, WH2, WH3 | |
| 11 | `FireStorm` | $0F | TS | |
| 12 | `TractorBeam` | $09 | WH0, WH1 | |
| 13 | `Extension` | $18 | TS | |
| 14 | `GroundWave` | $49 | TS | |
| 15 | `Indignation` | $13 | WH0, WH1, TS | |
| 16 | `Charm` | $4A | TS | |
| 17 | `Undine` | $38 | TS | |
| 18 | `Volt` | $3F | WH0, WH1, TS | |
| 19 | `Gnome` | $39 | - | |
| 20 | `Ifrit` | $3A | - | |
| 21 | `ManticoreBeam` | $4B | TS | |
| 22 | `Explode` | $12 | TS | |
| 23 | `Nurse` | $2B | WH0, WH1 | |
| 24 | `HellMasterSpell` | $4C | WH0, WH1, TS | |
| 25 | `Luna` | $3C | WH0, WH1, WH2, WH3 | |
| 26 | `Chameleon` | $42 | - | |
| 27 | `IceWall` | $0C | TS | |
| 28 | `PicoPicoHammer` | $2E | - | |
| 29 | `ThunderBlade` | $0B | WH0, WH1, WH2, WH3, TS | |
| 30 | `FireWall` | $0A | TS | |
| 31 | `TidalWave` | $14 | TS | |
| 32 | `Delay` | $2D | TS | |
| 33 | `Haste` | $2C | TS | |
| 34 | `DeathCloud` | $15 | WH0, WH1 | |
| 35 | `FlareTornado` | $0D | TS | |
| 36 | `GodBreath` | $10 | TS | |
| 37 | `MeteorSwarm` | $16 | BGMODE, WH0, WH1 | mode 7 |
| 38 | `Valkyrie` | $27 | - | |
| 39 | `Sylph` | $37 | - | |
| 40 | `GremlinLair` | $41 | WH0, WH1 | |
| 41 | `Aska` | $3E | WH0, WH1, WH2, WH3 | |
| 42 | `Shadow` | $3D | WH0, WH1, COLDATA | |
| 43 | `Maxwell` | $3B | - | |
| 44 | `OriginBeam` | $4D | TS | |
| 45 | `Origin` | $40 | TS | |
| 46 | `Ray` | $0E | WH0, WH1, WH2, WH3 | |
| 47 | `BlackHole` | $17 | WH0, WH1 | |
| 48 | `Recover` | $28 | WH0, WH1, WH2, WH3 | |
| 49 | `Dispel` | $2A | WH0, WH1, WH2, WH3 | |
| 50 | `MoneyBeams` | $4E | WH0, WH1, WH2, WH3 | |
| 51 | `DhaosBeam` | $4F | TS | |
| 52 | `DhaosBurst` | $50 | TS | |
| 53 | `DhaosDaze` | $51 | WH0, WH1, WH2, WH3 | |
| 54 | `DhaosDim` | $52 | - | |
| 55 | `DhaosUndim` | $53 | - | |
| 56 | `DhaosRays` | $54 | WH0, WH1, WH2, WH3 | |
| 57 | `DhaosPoison` | $55 | WH0, WH1, WH2, WH3 | |
| 58 | `Collapse` | $56 | WH0, WH1, WH2, WH3 | |

`python tools/game/effectlist.py`: spells with a picture 58, without 28: $01 $02 $03 $04 $19 $1A $1B $1C $1D $1E $1F $21 $22 $23 $24 $26 $31 $32 $33 $34 $35 $36 $43 $44 $45 $46 $47 $48.

Of the 28 without a picture 16 make missiles: $01 kinds $02 and $03, $02 $04, $03 $06, $04 $07, $1F $09, $21 $0A, $22 $0B, $23 $3B and $3C, $24 $13, $26 $19 and $1A, $43 to $48 kinds 8, $0C, $10, $11, $14 and $58. The rest ($19 to
$1E, $31 to $36) go to an
RTS (C1:EB1D): no spell has these numbers.

`Collapse` is begun by `Battle_Run` when `$0753` is set, after the last battle.

## Checked

`python tools/game/figureview.py spell SKILL...` with all 91 skills, 900 frames each, every second step:

| | |
|---|---|
| steps, pictures of sprites on the screen, exact | 16,990, 149,511, 149,511 |
| different pictures of missiles, of sparks | 127, 63 |
| pictures out of tiles (turned ones counted apart) seen whole, only in part | 94, 7 |

The seven are cut by the edge of the picture or lie below the next one, as the pillars of Eruption do. The other pictures out of tiles belong to spells of enemies, which these runs do not begin, or to the never drawn ones below.

A changed file: one tile of `FireWall1` with another palette and turned, built with `--mod`; the running game shows it in 19 of 19 looks, and none of the 19 is as in the unchanged file.

## What nothing uses

- C5:FFF4-FFFF, twelve bytes behind the last picture; the picture `Unused1` (C5:82D0), which no table and no operand names.
- `Indignation`: each frame of the bolt names two more pictures of the light for odd frames (C5:5003), but `effectFrame` goes on by two, so they never come: `Indignation17` to `31`, the odd ones. None of them was seen in the runs above.
- `StoneWall_Masks`: ten masks, of which the wall uses four, each second one.
- C5:119A and C5:11DD, CA:18F4, CA:3287: routines that nothing calls. C5:D118 is fault 7.

## Faults of the original

1. **`Explode_Fade`, C5:8A24-8A4C**: the frame divided by 4 chooses the tiles, up to 7, but `Explode_TileSources` has six words for it. From frame 24 on it reads the next table, and $E00 bytes from 7F:0010 and then 7F:0017 go to VRAM
   as tiles. Seen in the emulator with skill $11 (sources 7F:0010 in frame 24, 7F:0017 in frame 28); the colours have
   lost 24 of 32 by then, so little of it can be seen.
2. **CA:4CA6** compares without a branch: the clod that Gnome throws always becomes the rock, and CA:4CB0-4CC1 is never reached.
3. **CA:2F1C-2F40** reckons how far the stone of the grimlocks may fly, $30, $60 for kind $7B and $90 for kind $67, and CA:2F4F then compares with $30 for all of them.
4. **CA:710D-711F** is never reached.
5. **C5:D5B1** writes to 00:8E4B, which is ROM, and does nothing: the table it means (C5:D5BF) is at 7E:8E4B.
6. **C5:00C1 `Distortion_Trap`** is an endless loop. No step leads there.
7. **C5:D0FC, the beam of Origin**: the branch for frames 0 to 3 goes back to C5:D0F2 instead of on to C5:D118 (`Origin_DrawBeamStart`). The start of the beam to the right is not drawn. Y, column and row are those left from before; with skill $3F the row was 1,668, which `Effect_PutByteBlock` takes for outside of the picture, so nothing was written instead.
   A beam to the left begins as it should.
8. **C5:A58D `FireWall_SwapColours`**: the loop runs on into `FireWall_TurnLoop`, so only the first group of colours is swapped and the other two are turned.
9. **C5:5303 `Indignation_ShowBurst`**: when all 64 missiles are in use it leaves with `plp : rts` (C5:5327, C5:535C), though it is called with `jsl` and has nothing on the stack for them. Seen with skill $12, `battleMode` 1 for this step and all 64 records filled by a script: the game ends in the BRK at 00:F001; with free records it goes on. In play it needs 64 missiles at once.
10. **C5:2D47 in `Effect_StateAtEnemies`, C5:2DD4 in `Effect_StateAtMembers`**: X lies on the stack, and when no missile is free the branch goes past the `plx`: `plb`, `plp` and `rtl` then take the wrong bytes. Seen with skill $2D and all 64 records filled: the battle makes no more step, the program runs astray.
11. **CA:58E2 `Missile_RunAntidote`** never sets its kind to 0. Seen with skill $22: its missile was still in its record 2,100 frames after the cast. Its target, poisoned again by a script, was cured in the next frame; the others stayed poisoned. So who was cured once cannot be poisoned any more in this battle, and each cast takes one of the 64 records for good.

The two arts without a name that write over the enemies are no fault of an effect: battle.md, "Two arts that do not exist".
