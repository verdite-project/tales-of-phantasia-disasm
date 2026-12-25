# The figures of a battle

Code: module `figure` (banks C0, C1, C3, C7, C9, CA). Files: `assets/figure/` with the poses, films, pictures and sprites as text, `assets/gfx/fighters/` with their tiles
([formats/figure.md](formats/figure.md)). Records: `ShownPicture` and `Fighter` in `db/modules/battle/structs.txt`, cells: `db/modules/figure/ram.txt`. The rules of a battle are in
[battle.md](battle.md), spells and missiles in [effect.md](effect.md).

```
python tools/game/figureview.py draw enemies/ghoul 'pose3_*' OUT.png     pictures from the files
python tools/game/figureview.py check                                    each tile that the files name lies in a sheet; which tiles no picture names
python tools/game/figureview.py battle 1 10D 139                         battles against these groups: files against OAM, VRAM and CGRAM of the running game
python tools/show.py Figure_BuildSprites
```

## The frame

A step of a battle is two pictures of the screen. `Battle_Run` (C1:0000) calls once in each step, in this order:

| Routine | What |
|---|---|
| C1:0E47, C1:0C73, C0:458E | the hero by the pad, timers, the other members |
| `Enemy_RunAll` C7:0000 | each enemy, by its kind |
| `Missile_RunAll` CA:13E0, `Effect_Run` C5:0000 | [effect.md](effect.md) |
| C1:AB69, C1:AB94 | sparks (`Sprite`) and the numbers over the figures (`Number`) |
| C1:AFA6, C1:05E0 | the quake and the flash of the whole picture |
| `Figure_BuildSprites` C1:F55B | sprites and tiles of everything that is shown |

While no picture is drawn, OAM comes from 7E:10AC and the tiles go from 7F:E000 to VRAM $6000. **No figure has tiles that stay in VRAM**: every tile is copied from the ROM in each step, from the
place that the list of sprites names. So a figure may use tiles of any sheet, and what counts is only how many tiles one step needs.

## Films

`Figure_PlayFilm` (C3:0000) reads a film: a count of frames (byte) and a picture (word), one step after the other.

| Count | Does | Read at |
|---|---|---|
| 1 to 254 | the picture for so many frames | C3:0015 |
| 0 | over: begins again, and the time goes back to 0 | C3:0020 |
| 255 | goes on at the frame that follows as a word | C3:0020 |

The word is the address of a picture in the bank of the film. 0 is no picture: an enemy keeps the one it had (C9:0010), a weapon goes (C3:00BE), a spark is not drawn. 1 takes the broom of the witch away (C3:2629). The time
stands in the record of who is shown (`Fighter.frame`, `Sprite.frame`, `Missile.shotFrame`); the routine that moves the figure counts it on, the film only sets it back.

A figure has a table of films, by the number of the pose. Which number stands for what is the choice of each routine; the header of each action names its pose. Most enemies go with 1, run with 2 and strike with 3.

## Pictures

| Byte | | Read at |
|---|---|---|
| 0, bits 0-2 | palette, unless the figure has one of its own (`ShownPicture.palette` 0-127) | C1:F5B4 |
| 0, bit 5 | no place: the two bytes for it are left out | C1:F5E3, C1:F861 |
| 0, bits 6, 7 | turned left to right, upside down | C1:F5A6 |
| 1, 2 | place from the figure, signed; turned with the figure | C1:F5ED, C1:F634 |
| then a word | the list of sprites, in the same bank | C1:F679 |
| then two words | box of the body, box of the weapon in bank C0 (`Figure_Boxes`, C0:B0FA), or 0; not read when the picture is drawn | C1:B556, C1:B791 |

A list of sprites has the number of sprites (bit 7: `fixed`), width and height in units of 4 pixels, which only count for a turned figure, and 8 bytes for each sprite (C1:F6C4):

| | |
|---|---|
| byte 0 | bit 0: 16 x 16 pixels, else 8 x 8; bits 6, 7: turned |
| 1-2, 3-4 | X, Y, signed words |
| 5-7 | the tile as a far address in the ROM; four tiles one behind the other for 16 x 16 |

A `fixed` list has 7 bytes for each: instead of the address a word with the number of a tile that lies in VRAM all the time (`Figure_AddFixedTile`, C1:F930). Shadows, marks and digits are of this kind.

## The list of what is shown

`Figure_Show` (C1:F3E4) gives a record in `shownPictures` (7E:65E1, 80 of $0F bytes) for a **tag**, a number that each thing keeps; `Figure_Hide` (C1:F4D6) takes it away. The list is kept
by **order**: the lowest is drawn first and lies in front.

| Order | What |
|---|---|
| $28 | missiles (C8:0D22) |
| $36, $40, $4A | weapon, body and shadow of the hero (C3:0127); $50, $54, $58 when dead or petrified |
| $38, $42, $4C | weapon or broom, body and shadow of the other members; $50, $54 when dead or petrified |
| $41, $78, $79 | the Pegasus; the pair of pictures of an art of the hero |
| $3A | an enemy that strikes (`marks` bit 0), C9:0000 |
| $44, $4C | an enemy, its shadow |
| $7F | missiles that lie behind everything (C8:0DBC) |

Priority and attributes come from `shownAttributes` ($05B9); `shownPriority` ($05BA) gives all that scroll another one, for spells that draw over or under the figures.
`palette` $FF leaves the choice to the picture. With `blinks` a figure has palette 1 in every second step, a petrified member has palette 3.

## From picture to sprite

`Figure_BuildSprites` goes through the list and then through the sprites of each picture:

1. Place: that of the figure, less `battleCameraX` and with the quake (`$C8`) when `scrolls` is set. From $FFC0 to $120 across and $FFB8 to $F0 down it is looked at, else left out.
2. Turned left to right: X is `4 x width - x - 4` for a small and `4 x width - x - 12` for a big sprite, and bit 6 is changed; upside down the same with the height and bit 7.
3. The tile is copied to 7F:E000. Big ones begin at the front, eight of 16 x 16 in two rows of 16 tiles; small ones begin at the end and go down. When the two meet there is no room.
4. A sprite that begins at line $8D or below is left out; a big one from line $89 on becomes its upper half with blank tiles below.
5. 127 sprites at most (C1:F7A0); the rest of OAM goes below the picture.
6. `Figure_DmaLengths` says how much of the big ones goes to VRAM; the small ones follow in a second transfer.

## Weapons in the hand

The members are drawn in up to three parts, each with a film for the pose: body, weapon and shadow (`Figure_PoseHero` C3:004D and the others). The hero has a table of films for each kind of weapon -
bare hands, swords, axes, halberds (`weaponKind`, 7E:6B0B) -, and a pose for which the kind has none takes the film for bare hands. The healer has her staff, the witch her broom, the archer the bow in tables of
their own; the summoner carries nothing that is drawn apart. Enemies have their weapons in their pictures.

## Palettes

Eight palettes of sprites. The members take the first five from `Map_ColoursDA` (DA:4920) at +3976, +4200, +4008, +4232 and +4168; the last three are those of the group of enemies, by three words of its
record (C8:01CC). The record of the kind says which of the three (`Fighter.palette`), so four kinds of ghouls share all pictures.

## How enemies move

`Enemy_Routines` (C7:0045) has a routine for each of the 176 kinds; kinds that look alike share one. Each reads the state of the enemy in the same order: burning and poison, the values that count now, a hit
(`Enemy_TakeHit`), the pauses of the battle, then the routine for `action` from a table of its own (`Ghoul_Actions` and so on). Two are different: the shape of Dhaos (kind $20) has only its actions, and nothing hits it; the land urchin (kind $B0)
has no actions, walks and strikes whom it touches. Action 0 stands and thinks; it works by `plan`: 0 none, 1 towards the member ahead, 2 away,
3 closer; those who fly go 1 forwards and 3 backwards, a few have a 4 of their own, and those who cast spells know only 0 and 1. The bodies of these routines both decide and animate and cannot be parted, so all of C7 stands in this
module; battle.md has what they decide.

Speeds are in 256ths of a pixel (`Enemy_MoveOnGround` C7:09A6). `knockX`, `pushX` and `fallSpeed` carry who was struck.

## Checked

`python tools/game/figureview.py battle GROUP...` follows `Figure_BuildSprites` from the files alone and compares each picture with the entries of OAM, the bytes of its tiles in VRAM and all its pixels. With 113 groups, which have
all kinds of enemies but 2 and 46 (no group has these), 1200 frames each, every 7th step:

| | |
|---|---|
| steps | 8,042 |
| pictures on the screen, exact | 78,364, 78,359 |
| different pictures, always exact | 834, 829 |
| pixels the same, not | 26,986,788, 428 |
| palettes of sprites as in the ROM, not | 61,799, 2,961: the pictures of spells change them |

The five that are not exact stand in one step of group 16C and are fault 3 below. `python tools/game/figureview.py spell SKILL...` does the same while a skill is used; for all 91 skills, 900 frames each, every second step:
149,511 pictures on the screen, all exact, 262 different ones.

`python tools/game/figureview.py check`: 1,964 pictures name 33,415 tiles. 32 of these lie beside the sheets: four behind the end of `fighters/FF_A031`, four in the last bytes of 5F, and the acid of the lizard flies, which is named with bank 00 and
lies at 40:F6E0.

A changed game: a film with two steps more, other sprites in a picture of the hero and of the boar, built with `build.py --mod`, moves 122 unchanged ranges in the banks C3 and C9; a battle against group 1 then shows 576 of 576 pictures as
in the changed files. With the unchanged files the tool stops, because the ROM has not what they say.

## What nothing uses

- `Figure_PoseUnused` (C9:BE13) with its table and 16 lists of sprites, `enemies/unused`: a figure that no kind has. No jump, no table and no far address leads to it.
- `Gnome_ChooseSpell` (C7:9DE7): the gnome could choose a spell by it, but nothing leads there.
- 229 lists of sprites, 9 pictures and 10 single bytes between the things that are used (`python tools/formats/figure/cli.py count`). They are in the files, named `unused_`, and make room when they are taken out.
- 462 tiles in eight sheets that no list of sprites names, among them all 26 of `fighters/DE_FCB4` (`figureview.py check`).

## Faults of the original

1. **16 bits instead of 8.** C1:F71C, C1:F943 and C1:FA27 read `$28` (big or not) together with `$29`. `$29` keeps what the routine before left there; when it is not 0, a small sprite takes the room of a big one, and stands 8 lines too high in a
   picture that is upside down.
2. **No room for a tile.** C1:FC9F leaves the place in the list at the address of the tile and not behind it, so the rest of the list is read three bytes too early: sprites in wrong places with noise. Group 74, step 350; group 0F,
   step 525; groups A2 and 36.
3. **Small tiles shifted.** When the big tiles reach the place where the small ones would go, C1:F806-F85E moves the target in VRAM up but not the source, and all small sprites show tiles two places off. Group 16C, step 91.
4. **Half of a sprite at the wrong edge.** A `fixed` sprite of 16 x 16 that is cut at line $90 becomes two small ones; C1:FA08 adds 8 to the lower byte of X only, so at the right edge the second one appears at the left. Groups 14B, AD, BF.
5. **C1:FB2C** sends the wrong two tiles for a big sprite that is upside down and cut below.
6. **C7:0000** ends with two PLP where one should be PLB; the data bank stays $7E. The next routine sets its own, so nothing is seen.
7. **Chance without a comparison.** Six routines take a random number, mask it and branch on carry. `Random_Next` keeps the flags, so the branch goes by a comparison made before, which always came out the same way:

   | Routine | Meant | What happens | Seen |
   |---|---|---|---|
   | `Corpse_Strike` C7:1F2E | kinds $56 and $5E give a further state by chance | never | 6 blows, none |
   | `Ninja_Vanish` C7:B064 | action 3 or 8 by half a chance | always 8 | 9 of 9 |
   | `OrcLot_Decide` C7:759E | with half of its HP or less action 6 by half a chance | always 5, so `OrcLot_Drain` C7:7737 never runs | 42 of 42 |
   | `Ares_BeginStrike` C7:6552 | with half of its HP or less the leap (action 9) by half a chance | always the leap, but for kind $17 | 109 of 109 |
   | `Azar_Decide` C7:886D | nearer than $30 pixels action 8 or 3 | always 8 | 2 of 2 |
   | `Bigfoot_Decide` CA:085C | nearer than $28 pixels, with half of its HP or less, action 6 or 3 | always 6 | read from the code |

   Seen: battles in the emulator, with the chance to strike set to 255 and the HP of the enemies kept at half.
8. **A distance that is always 0.** The walk of nine figures is to end by chance when the target is $50 or more pixels away, but takes the place of the target from itself (C7:310E for the wolf), so this end never comes: `Wolf_Walk`,
   `Boar_Walk`, `BoarChild_Walk`,
   `Ares_Walk`, `Dhaos_Walk`, `Lizardman_Walk`, `Ninja_Walk`, `Fenbeast_Walk`, `Bigfoot_Walk`. `HellMaster_Walk` has it right. In seven battles against wolves and boars it was reckoned 633 times and never came to $50.
9. **The scream of the mandrake takes TP twice.** C7:85EA lets `Enemy_TakeMemberTp` take them, shows the number, and then takes the same number once more itself. In the emulator (group 0CA) the number said 22, and 400 TP became 356.
10. One film of the first guest (`members/guest7`) ends in a picture whose list of sprites is missing; the program reads the next picture for it. It is a `bytes` in the file.
11. **The level that lets the weak flee.** `Enemy_FleeFromStrong` C7:2C58 is to compare the level of the enemy with that of the hero, but takes the level from the record of the enemy both times, with the byte behind it (the lower one of
    `attack`) in the second word. The levels play no part: the giant bats of kind $75 (attack 565) may always flee, those of the kinds $0D, $5A and $61 never. In the emulator the test held in 30 of 30 times for kind $75 and in 0 of 35 for the others.
12. **`OrcLot_Walk`** C7:74BF compares a random byte with $2000, where the others have $20: the orc stops at every 16th frame of the battle to think anew, not in one of eight. 19 of 19 in the emulator.
13. **The first look goes to the wrong side.** Twelve routines of action 0 (`Yuinal`, `Azar`, `Undine`, `Volt`, `Gnome`, `Cleric`, `Ifrit`, `Roameye`, `Sylph`, `Maxwell`, `Origin`, `Jamir`) call `Battle_FindMemberAhead` without setting `$0E`, the
    direction; the others set it from `facing`. The value left there decides. In group 039 it was 1 or 0 in 25 of 25 looks while the enemy looked to the left, so it looked to the right twice and found nobody. They act all the same, as nobody ahead does not stop them.
14. **Comparisons that cannot be true**: `cmp #$50` and `#$78` in `Fenbeast_Decide` (CA:01D8) and `cmp #$3C` in `HellMaster_Decide` (C7:C9E8) stand behind a branch that has taken those distances away already.
