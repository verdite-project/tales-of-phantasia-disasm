# What moves on a map

Persons, things, the player, windows that move, light and smoke: all are **objects**, 48 records of 80 bytes at `7E:2000`. The code is in the module `actor` (bank `C6`), the loop over the objects
and the drawing at `C1:FD44` and `C2:0000-1106`. The files that this page speaks of: [formats/actor.md](formats/actor.md). The maps themselves: [map.md](map.md); the commands that make and move objects:
[formats/script-commands.md](formats/script-commands.md).

```
python tools/show.py Person_Run                 a routine, by name or address, with its header
python tools/game/actorview.py maps             sprites, tiles and OAM of 64 maps, from the files, against the running game
python tools/game/actorview.py walk             where player and persons go, against the running game
```

## One frame

`C7:F724` does on a map, in this order:

1. count `frameCounter`, read the buttons; the menu if bit 3 of `windowFlags` is set
2. `Map_MoveTiles`
3. **the loop** `C1:FD44`: the records from first to last; a record whose kind is not 0 gets the routine of its kind from `Object_Routines` (`C1:FE12`). Each routine moves its object **and** puts its sprites into the list
4. `C2:0187`: the list becomes the table for OAM
5. wind, noises of the map, then `Script_Run`: what a script changes in a record shows in the next frame
6. wait for the blank; tiles of the sprites, OAM and scroll go to the PPU

On a world map only the first 18 records are run, and the scripts come before the sprites. `Object_Find` (`C1:FDE8`) gives the first free record from `7E:21E0` on. Those before are fixed:

| Record | |
|---|---|
| `7E:2000` | the camera and what the buttons do (`Player_Control`) |
| `7E:20A0` | window, or the hand of a choice |
| `7E:2140` | the player |
| `7E:2190` | a change of the map; the party after a defeat |

The order counts: `Player_Control` runs first, so all others see the new camera; and a person sees those of earlier records where they are now, those of later ones where they were.

## The record

`struct MapObject` in `db/modules/map/structs.txt`. A person uses `$1D-$47` as in the table, a thing for what its behaviour needs.

| Byte | Name | What it is | Written by | Read by |
|---|---|---|---|---|
| 00 | `kind` | number of the routine, 0 free | who makes it | the loop; `Person_ListSolid`: `$0C` to `$12` stand in the way |
| 01-03 | `xFraction`, `xPos` | place in the ground layer, upper left corner of 16 x 16 pixels, in 1/256 pixels | steps, behaviours, `Map_MovePlayer` | all |
| 04-06 | `yFraction`, `yPos` | | | |
| 07 | `height` | pixels above the ground; other than 0 it is in nobody's way | behaviours, floating | drawing, ground |
| 08 | `picture` | row of `Picture_Records` | who makes it, cell 8 of `set_person` | `Object_Draw` |
| 09-0B | `palette`, `shadowWidth`, `depth` | from the head of the picture | `Object_CreatePerson` and the like | `Object_Draw` |
| 0C | `pose` | row in the picture | `Person_Run`, behaviours | `Object_Draw` |
| 0D | `drawFlags` | 0-1 priority over the layers, 2 outside of the screen, 3 covered, 4 shadow, 5 stands still, 6 was pushed, 7 steps aside | `Map_CheckCovered`, steps | drawing, steps |
| 0E | `stepFlags` | 0 made a step in this frame, 1 goes to a place, 2 has a mirror picture, 3 and 4 (player) stands in the middle along x, y, 6 (player) half speed, 7 drawn with `scale` | steps, ground | drawing, steps |
| 0F | `moveFlags` | 0 upper level, 1 does not move, 2 hidden, 3 every other frame, 4 goes through walls, 5 pose set from outside, 6 floats, 7 an animation runs | ground `$0C`, `$0D`, scripts | drawing, steps |
| 10 | `coverFlags` | 0 never covered, 1 no walls, 2 looks at the other foot, 3 lets those with steps 3 through, 4 always covered, 5 keeps the priority in all rows | scripts, behaviours | `Map_CheckCovered`, `Person_CheckGround`, drawing |
| 11 | `number` | what scripts call it; `$FF` none, `$FE` a chest | `create_...` | `Zone_RunByNumber` |
| 12, 13 | `pictureWidth`, `pictureHeight` | in pixels | from the head of the picture | `C6:DF79`, but nothing uses it |
| 14 | `direction` | 0 up, 1 right, 2 down, 3 left | steps, scripts | all |
| 15 | `scale` | 256 is the true height, 512 half of it | behaviours | `Object_DrawStretched` |
| 17 | `steps` | how it goes, below | scripts, some behaviours | `Person_Run` |
| 18 | `behaviour` | below | `create_object` | `Person_RunBehaviour`, `Thing_Run...` |
| 19 | `speed` | 1/256 pixels for each frame | scripts | steps |
| 1B, 1C | `copyPlace`, `copyPose` | where its tiles are in the copy, and of which pose | drawing | drawing |
| 1D, 1F | `walkStep`, `stepWait` | step of the walk 0 to 3, and how long it stays | `Person_Run`, `Player_Run` | the same |
| 21 | `stepState` | walks about: cells of 8 pixels left; goes to a place: way of going round | steps | steps |
| 23 | `follows` | number of the one whose place it takes | scripts | steps 3 |
| 35 | `asideDirection` | where it was pushed to | `Player_Control`, steps 2 | `Person_StepAside` |
| 36 | `moving` | 1 it goes, 3 it wants to go and waits | steps | script command `is_moving` |
| 39, 3B | `targetX`, `targetY` | where it goes | scripts, steps 3 | steps 2 |
| 3D | `lastGround` | kind of ground under it | `Ground_ActOnObject` | steps, slopes |
| 3F-47 | `slopeX` ... `slopeEnd` | the slope that it stands on | ground 5 to 10 | the same |
| 48-4A | `animation`, `animationStep`, `animationWait` | `$FF`: its pose is set by others | `animate`, `set_person 72` | `Person_Run` |
| 4B | `turn` | added to the direction for the pose | scripts, a behaviour | `Person_Run` |
| 4C | `floatTime` | frames that it still floats | scripts | `Player_Run` |
| 4E | `mirrorPicture` | picture of its image in a mirror wall, if it has another | scripts | `Ground_MirrorBehind` |

## Kinds

| Kind | Routine | |
|---|---|---|
| 02 | `World_RunParty` | the party on a world map |
| 03 | `Player_Control` | camera and buttons |
| 04-06, 09, 0B | | windows and texts, the menu, the hand of a choice |
| 07 | `MapExit_Run` | a change of the map |
| 08 | `C4:3F3A` | an open door |
| 0C | `Player_Run` | the player |
| 0D | `Person_Run` | a person: steps, ground, animation, picture |
| 0E | `Person_RunBehaviour` | the same with a behaviour, without animations |
| 0F | `Thing_Run` | a behaviour and a picture |
| 10 | `Thing_RunHidden` | a behaviour that draws by itself |
| 11 | `Thing_RunMoving` | steps and a behaviour, no picture |
| 12-16, 20-22 | `WorldParty_Run` and others | world maps |
| 19 | | colours that fade |
| 1B | `SavePoint_RunSpark` | |
| 28, 29 | `PoisonMosaic_Run`, `FallenParty_Run` | the shake of the poisoned, the end after a defeat |
| 3A, 3F, 50 | `Ground_RunFlash`, `ZigzagSpark_Run`, `Ground_RunFootprint` | |
| 45, 46 | `FlyingMember_Run`, `FlyingHero_Run` | flight in scenes |
| 4C, 4D | `RingShot_Run`, `RingShot_RunTrail` | what ring 319 shoots |
| 8C, 91 | `RockPiece_Run`, `FoundThing_Run` | |

The others belong to scenes that are written in code (`C4`).

## How a person goes

`Person_Run` takes the steps by `steps`:

| | | |
|---|---|---|
| 0 | stands | |
| 1 | `Person_StepWander` | up to 63 steps of 8 pixels in one direction, both by chance; at a wall or a person it waits, and chooses anew in the next frame whose number divides by 32 |
| 2 | `Person_StepToTarget` | to `targetX`, `targetY`: first along x, then y; closed on that way it takes the other, closed on both it turns right and goes round, until the way is free (states 0 to 3) |
| 3 | `Person_StepFollow` | the same, the target is another person in each frame |
| 4, 5 | `WhiteBird_StepFly`, `CallingBird_StepFly` | fly off and come back |
| 6, 7 | `Duck_StepDive`, `Person_StepHop` | |

- A direction can change only where x (for left and right) or y divides by 8. All tests are made there, for the next 8 pixels.
- **Persons in the way** (`Person_FindInWay`): all of kind `$0C` to `$12` on the ground, as squares of 16 pixels, 8 pixels ahead. The list is made once in a frame. Two that stand on the same place do not stop each other.
- **Ground** (`Person_CheckGround`): the cell ahead, and the one beside it if the person stands between two. Closed are the kinds from `$1F`, for steps 2 and 3 from `$20`; `$0E` on the lower level and `$0F` on the upper one.
- **Pushed aside**: the player who meets a person with steps 1 or 3, and a person with steps 2 who meets one with steps 1, set bit 6 of its `drawFlags`. It goes away to the side (his direction with bit 0 changed: up gives right, right up, down left, left down), a pixel in each frame, as long as it is pushed.
- The step of the walk stays `Person_StepFrames[speed / 64 - 1]` frames, and one more.

**The player** (`Player_Control`, `Map_MovePlayer`, `Player_Run`). A held direction gives a step of 8 pixels, 2 in each frame, 4 with ring 314 and the button for no, or with `fastWalk`; 1 on slow ground. Up comes before down, left, right: there are no steps
across, except one: between two cells of which only one is closed the player slides past the corner. Closed are the kinds from `$20`; `$22` is free while he floats. At the end of a step come food, finds, and the count to
the next fight. His own rhythm is 6 frames for each step of the walk, 3 when he is fast, whatever the way.

**Talking** (`Person_FindToTalk`): within 16 pixels in the direction of the player, 40 over a counter (ground `$21`).

**Ground that acts** (`Ground_Actions`, module `map`): 2 and `$12` hurt, 3 and 4 mirrors, 5 to `$0A` slopes, `$0B` stairs, `$0C`, `$0D` to the lower and upper level, `$10`, `$11` cover the feet, `$13` a ladder: half the speed, poses of climbing, `$14` footprints.

## How a picture comes about

1. **Pose.** An animation says it; else floating, `$10 + 2 * direction`; else `(direction + turn) * 4 + walkStep`.
2. **Covered.** `Map_CheckCovered` (`C6:DD7C`) sets bit 3 of `drawFlags`: on a map with bit 15 of `mapFlags` always, with bit 11 where the third layer has a tile, with bit 4 of `coverFlags` always; never with bit 0 of it or 32 and more pixels above the ground. Set: the sprite keeps palette 4 to 7, which take part in the colour math with the third layer. Not set: the palette is 4 less, and it stays as it is.
3. **Sprites.** `Object_Draw` (`C2:03B4`) takes the pose from `Picture_Records` and goes one of four ways: 8 x 8, 16 x 16, a column, a rectangle; `C2:0DD2` for bit 7 of `stepFlags`. The place is that of the lowest row; a wide picture is centred.
   Each sprite is 6 bytes at `7E:2F00`: x, y, tile word, depth, and flags (bit 6: belongs to the one before). A sprite that is above or below the screen is left out, its tiles are not.
4. **Priority.** Bits 0 and 1 of `drawFlags`, 2 for most. Of a wide picture all rows but the lower two get 3, unless bit 5 of `coverFlags` is set: a tall thing is before the front layer with its head and behind it with its feet.
5. **Order.** `(y + 16) / 4 + depth`, 128 levels, the highest first in OAM; depth is that of the picture and a quarter of the height, up to 63. So who stands lower on the screen is in front.
6. **Tiles.** Each piece of 16 x 16 pixels is copied by DMA to `7F:E000`, 128 bytes, laid out as two rows of a sheet, and goes from there to VRAM `$6000` in the blank. A piece whose place and pose are those of the last frame (`copyPlace`, `copyPose`) lies there already. There is room for 47 pieces, and what comes
   later is not drawn. Pieces of 8 x 8 share one place by four.
7. **Shadow.** Bit 4 of `drawFlags`: tile `$E4`, or a row of tiles for wide ones (`C2:1100`), at the height of the ground, depth 8 less.
8. **Mirror.** Bit 2 of `stepFlags`: the same tiles once more, upside down, `2 * (mirrorDistance + height) + 6` pixels lower, depth 32 less.

Things made of several sprites with fixed tiles (`sprites.txt`) come from `Sprites_DrawList` (`C6:5ECC`) and `Sprites_DrawBytes` (`C6:515E`); their tiles are in packed blocks that their behaviour loads to VRAM `$6600` or `$6800`.

## Behaviours

`Behaviours` (`C6:6165`) has two routines for each number, one for every frame and one for the start. `create_object` gives the number and six words, which the start finds at `$24` to `$2F`. The last column counts the objects in all scripts. None: no script
makes it; `$05`, `$06`, `$1B` are made by other behaviours.

| No. | Routine | What it is; `$24` on: what `create_object` gives | Objects in scripts |
|---|---|---|---|
| 00 | `Behaviour_DoNothing` | nothing | none |
| 01 | `WhiteBird_Run` | a white bird that walks about. $24 = frames until it flies off, 0 for never | 10 |
| 02 | `CallingBird_Run` | a bird that calls. $24 = frames until it flies off, 0 for never | 21 |
| 03 | `WindCock_Run` | a weathercock with a propeller | 4 |
| 04 | `Duck_Run` | a duck. With $24 not 0 it swims: hidden under a ripple until it dives | 25 |
| 05 | `RippleRing_Run` | ripples that spread, 14 poses. $24 = how often pose 7 is reached before it goes on to 8 (each time but the last 5, 6 and 7 come again), $FF for ever; $26 = priority | none |
| 06 | `Ripple_Run` | a ripple, poses 14 to 21, once. $24 = priority, $26 = frames for each pose | none |
| 07 | `Drop_Run` | a drop that falls again and again. $24 = height, $26 = how many drops (a splash counts for two), 0 for ever; $28 = what it does below: 0 a ripple, 1 a splash; $2A = pause, $2C and $2E = priority of ripple and drop | 11 |
| 08 | `Butterfly_Run` | a butterfly in a rectangle of cells. $24, $25 = column and row of the upper left cell, $26, $27 = the lower right one, $28, $2A, $2C, $2E = the metatiles of the ground on which it sits down | 1 |
| 09 | `Faller_Run` | a thing that falls down and hops to the side; no script uses it. $24 = height; the number is kept back until it lies. It would never fall: nothing sets the frames before the fall, and with 0 there the step does nothing | none |
| 0A | `Chest_Run` | as script command $2B makes it: something that opens and closes; an event may start it by its state $1F | 23 |
| 0B | `Dog_Run` | a dog that falls asleep on its way unless $24 is 0 | 9 |
| 0C | `Held_Run` | a thing that a person holds or wears. $24 = number of the person, $26 = distance to the left hand of the person, $28 = before it, $2A = height, $2C = 0 the pose is the direction, else fixed as seen from the front, $2E = added to the depth | 50 |
| 0D | `Balloon_Run` | a balloon over a person. $24 = number of the person, $26 = kind, 0 to 18, $28 = frames that it stays, 0 for ever; $2A and $2C = moved by so much | 436 |
| 0E | `Leaf_Run` | a leaf or feather that comes down from side to side. $24 = height, $26 = frames before it begins, $28 = what it does below: 0 ends, 1 lies, else floats on water for 120 frames; $2A = 0 the picture of the record, 1 or 2 a small sprite of its own; $2C = the metatile that is water | 4 |
| 0F | `SwingDoor_Run` | a door that opens. $24 = 1 the narrow one of the map, else the wide one; $26 = 0 it is shut at first and its noise is played at once (C4:3FC1), else it is open at first; $28 not 0: a shut one stays shut. A script that sets $1E to 3 then makes it close | 136 |
| 10 | `Glint_Run` | something that glints, 4 poses | 1 |
| 11 | `Pulsing_Run` | a floating thing. $24 = drawFlags, $26 = 0 it grows and shrinks in turn, $28 = 0 two poses in turn | 33 |
| 12 | `Crumble_Run` | a wall that breaks, 3 poses once | 2 |
| 13 | `SavePoint_Run` | the place where the game can be saved | 37 |
| 14 | `Fencer_Run` | somebody who practises with a sword. $24 = 0 to one side, else to the other | 4 |
| 15 | `SinkingDust_Run` | something that shakes and sinks, 6 poses once | 2 |
| 16 | `FixedPose_Run` | a thing with one pose. $24 = pose | 88 |
| 17 | `Giant_Run` | a big figure that walks on the spot; it makes an object of kind $1F (C4:4F51) that knows it | 1 |
| 18 | `Block_Run` | a block that the player pushes and pulls. $24 = pose | 17 |
| 19 | `Rope_Run` | a line from a person to two points; no script uses it. $24 = number of the person, $26, $28 and $2A, $2C = the points | none |
| 1A | `DustTrail_Run` | dust behind a person. $24 = number of the person, $26 = frames until it ends, 0 for never; $28 = 0 always, else only from speed $200 on | 7 |
| 1B | `Puff_Run` | a puff of dust, made by code only. $24 = record whose place it takes, or 0, $26 = depth | none |
| 1C | `Companion_Run` | a small sprite beside a person. $24 = number of the person | 2 |
| 1D | `FallingFlame_Run` | a flame that falls. $24 = y at which it ends | 1 |
| 1E | `Behaviour_DoNothing` | an open door of the map, an object of kind 8 (C4:3F3A). $24 = 0 the narrow one, else the wide one; $26 = goes to $21 of the record | 1 |
| 1F | `SmallExplosion_Run` | an explosion once, with a noise | 7 |
| 20 | `Shimmer_Run` | a glow that comes again after 30 frames; no script uses it | none |
| 21 | `Orb_Run` | an effect with 8 poses, once, with a noise. $24 = depth, $26 = depth from pose 4 on | 2 |
| 22 | `Bouncer_Run` | a thing that waits until the script variable at scriptR + 6 is 8 or more, is thrown up and bursts; no script uses it | none |
| 23 | `Shot_Run` | a shot. $24 = frames until it bursts, $26 and $28 = speed in x and y, 256 for a pixel, negative to the left and up | 3 |
| 24 | `Circling_Run` | two small sprites that go round a person. $24 = number of the person | 6 |
| 25 | `Wader_Run` | a person that makes ripples; nothing to begin | 7 |
| 26 | `Insect_Run` | an insect that flies at height 32 and goes everywhere | 6 |
| 27 | `Musician_Run` | somebody who plays with the music. $24 to $2E = up to six times in the song, a byte each, $FF ends | 3 |
| 28 | `Jet_Run` | a stream of small sprites in the direction of the object. $24 = length in pixels, $26 = number of rows, $28 = palette | 4 |
| 29 | `Thrown_Run` | a thing thrown up that falls down again. $24 = speed up, 256 for a pixel, $26 = height: with 0 its place moves until it is off the screen, else only the height falls, and it stays on the ground; $28 = depth or 0, $2A = priority | 12 |
| 2A | `MirrorImage_Run` | the picture of a person in a mirror wall, as an object. $24 = number of the person, $26 and $28 = moved by so much, $2A = height | 2 |
| 2B | `Countdown_Run` | 3, 2, 1 before a race | 2 |
| 2C | `Lift_Run` | a thing that goes to and fro and floats. $24 = how far to the right, $26 = where the floating begins, 0 to 63 | 10 |
| 2D | `ThirdLayerHurts_Run` | nothing to see | 4 |
| 2E | `Geyser_Run` | four columns that shoot up one after the other. $24 = depth. Loads Packed_Block0211 to VRAM $6800 | 2 |
| 2F | `GrowingLight_Run` | a light that gathers and bursts. $24 = kind of the figure that C0:AF5B makes | 1 |
| 30 | `Aura_Run` | a circle of light round a person. $24 = number of the person, $FF for the place of the record, $26 = colour, $28 = for CGADSUB | 16 |
| 31 | `FeetInThird_Run` | the feet of a person in the third layer. $24 = number of the person | 1 |
| 32 | `Arrow_Run` | a big arrow in the direction of the object | 3 |
| 33 | `DarkSpiral_Run` | the colours become half as bright, and two lights turn. Another object fades (kind $19), with a noise | 2 |
| 34 | `RisingSign_Run` | a sign that grows from a quarter of its height to all of it and then rises out of the picture. $24 = pose, $26 = frames that it stays | 1 |
| 35 | `LightStar_Run` | three triangles of light that make a star. $24 = for CGADSUB, $26 = colour, $28 = size, $2A = frames that it stays. Makes three tables for a window at 7E:6180, 924B and 9A4B | 3 |
| 36 | `Floating_Run` | a person that floats. $24 = height | 19 |
| 37 | `Bridge_Run` | a bridge that hangs and sways under the player. $24 = length in cells, $26 = form, $28 = for form 1 | 17 |
| 38 | `SwitchedFloater_Run` | a thing that floats only after an event has set $1E. $24 = height | 1 |
| 39 | `Hoverer_Run` | a thing with three poses. $24 = 0 it stays on the ground, else it floats | 11 |
| 3A | `Tossed_Run` | a thing that a person throws. $24 = number of the person, $26 = 1 with a shadow, $28 = speed ahead, $2A = speed up, $2C = priority, $2E = bits: 0 bounces once, 1 blinks for a second at the end | 7 |
| 3B | `TakingGame_Run` | the other player of a game in which each takes one to three things and the last one loses. $24 = number of things, $26 = how well he plays, 0 to 2, $28 = 1 he begins. The variable at scriptR + 6 tells the result | 1 |
| 3C | `Timer_Run` | seconds that run down over the player. $24 = seconds | 1 |
| 3D | `WindowBurst_Run` | a light that bursts out of a place, by a window and the colour registers | 1 |
| 3E | `HurtingFlame_Run` | a flame that hurts; no script uses it | none |
| 3F | `Twinkle_Run` | a glint. $24 = depth | 6 |
| 40 | `Guard_Run` | a guard that runs after the player. $24 and $26 = how far to each side and up and down he watches, $28 = 0 he starts his event when he reaches the player | 5 |
| 41 | `Searchlight_Run` | a cone of light that moves to a point of the screen. $24 and $26 = the point, $28 = colour. World maps only | 6 |
| 42 | `GlowingColours_Run` | the colours 29, 30 and 31 glow. $24 = frames for each step, $26 = how bright. An event starts it by its $25, a step | 4 |
| 43 | `ExplosionGroup_Run` | explosions about a place. $24 = frames between them, $26 = how many, $28 = palette | 9 |
| 44 | `BigThing_Run` | a thing as large as six cells, made of sprites. $24 = 0: the four cells that it stands on become closed (groundKinds) | 9 |
| 45 | `NearEvent_Run` | an event that starts when the player is near | 1 |
| 46 | `PersonTiles_Run` | puts the tiles of a person into VRAM, so that many persons of one picture need no copies ($47). $24 = place in VRAM | 17 |
| 47 | `FixedPerson_Run` | a person that is drawn from the tiles which behaviour $46 has loaded. $24 = low byte of its first tile word | 61 |
| 48 | `Machine_Run` | a machine from Packed_Block0186, at VRAM $6800. $24 = palette, $26 = which of four parts is on it | 3 |
| 49 | `SwellingLight_Run` | a light that grows out of a place while all persons are covered (bit 15 of mapFlags), with a noise. $24 = size in the end | 5 |
| 4A | `Flash_Run` | a glint once. $24 = depth | 7 |
| 4B | `Block0351_Run` | a figure of two by three sprites from Packed_Block0351, at VRAM $6600 | 1 |
| 4C | `Block0319_Run` | a figure of 15 sprites from Packed_Block0319, at VRAM $6600. $24 = high byte that is added to the tile words | 1 |
| 4D | `Block0352_Run` | a figure of 10 sprites from Packed_Block0352, at VRAM $6800 | 1 |
| 4E | `Platform_Run` | a platform that goes between three places. $24, $25 and $26, $27 and $28, $29 = column and row of the places, $2A = priority, $2C and $2E = numbers of the zones on it | 4 |
| 4F | `Ghost_Run` | a figure of four by six sprites from Packed_Block0315 that fades towards the ground | 1 |
| 50 | `ShyAnimal_Run` | an animal that sits down now and then | 13 |
| 51 | `Block0189_Run` | one of four things from Packed_Block0189, at VRAM $6600. $24 = which | 1 |
| 52 | `ListThing_Run` | one of four things made of sprites. $24 = which | 8 |
| 53 | `Gathering_Run` | sparks that gather at a place. $24 = frames until it ends, 0 for never; then the script variable at scriptR + 6 is 1. With a noise | 2 |
| 54 | `Block0342_Run` | something that turns, from Packed_Block0342 at VRAM $6800 | 6 |
| 55 | `Bat_Run` | a bat. $24 = height | 30 |
| 56 | `Blinking_Run` | something on a person. $24 = number of the person | 1 |
| 57 | `Swinging_Run` | a thing that falls and swings, made of sprites | 2 |
| 58 | `Fluttering_Run` | a thing that falls at height 64, faster and faster to one side by chance | 1 |
| 59 | `Block0364_Run` | a figure of 14 sprites from Packed_Block0364, at VRAM $6800 | 1 |
| 5A | `Splash_Run` | a splash, with a noise | 2 |
| 5B | `Shape_Run` | one of six things of a few sprites. $24 = which | 30 |
| 5C | `Rock_Run` | something that falls down from a height. $24 = height, $26 = 0 the first, 1 and 2 another form that bounces | 18 |
| 5D | `Block0340_Run` | a figure from Packed_Block0340, at VRAM $6800, with colours of Map_Colours for palette 0 of the sprites | 1 |
| 5E | `Puffs_Run` | puffs round a person for 30 frames. $24 = number of the person, $26 = noise or 0 | 10 |
| 5F | `PictureBlock_Run` | a figure of 16 sprites from one of twelve packed blocks, at VRAM $6800. $24 = which | 3 |
| 60 | `Burst_Run` | a burst of 12 frames. $24 = 0 or 1: which of two | 5 |

**Balloons** (`$0D`): 19 kinds, `Balloon_Starts` and `Balloon_Kinds`. Kinds 0 to 7, 10 and 11 grow from a point in 8 frames, the others are there at once.

## Faults of the original

| Where | What | To see it |
|---|---|---|
| `C6:DC16`, `CA14`, `CB24`, `DDF4`, `DF3B` | **A direction above 3 is no index.** Tables of four routines are read with `direction * 2`. With `$12` it is the word at `C6:E8FF`, 0 in `Person_StepFrames`, and the program goes on at `C6:0000`, which is no code | warp to one of the maps 0110 to 011D, leave by a way out, press A on map 010F |
| `C6:173B` | **`Pulsing_Run` leaves X on the stack** when the thing ends (cell `$29` set) while it is off the screen: `phx`, then a branch behind the `plx`. The `rts` goes to the address of the record + 1 in bank `C6`, the middle of other code | made in the emulator with a thing far off the screen in each of 42 records: 23 times the game stood still, 19 times it went on by luck. The three scenes that set `$29` have the thing on the screen |
| `C2:0C69`, `C2:0E7D` | the same in `Object_Draw`: when 128 sprites are reached in the mirror picture of a wide object or in the middle of a column of a stretched one, a word stays on the stack | called with a nearly full list: [engine.md](engine.md#faults-of-the-original). In the runs below the most in any frame is 44 |
| `C6:95A2` | A fallen party closes the cells it lies on, so that those who come stand round it. If it stands between two rows, the cell below is meant, but the one to the right of that is closed (`groundKinds + 1`) | seen in the emulator: the party fallen at 160, 232 on open ground (cell 10, 14 and half of 10, 15) closes the cells 10, 14 and 11, 15; at 160, 224 only 10, 14 |
| `C6:CF11` | A ladder (ground `$13`) halves the speed with `lsr`, reached with 16-bit A between two rows, but with 8-bit A where `y` divides by 16: there only the fraction is halved | seen in the emulator with ladder under the whole of map 0032: 14 frames of 1 pixel, then one of 2, up and down |
| `C6:E6B4` | The calling bird turns at the right edge of the map by the **height** of the map, not the width | on a map that is wider than high it turns too early |
| `C6:51D0` | `Machine_DrawPart1` draws four sprites from a list of one: the other three are the first of the next list | part 1 of behaviour `$48` |
| `C6:69F4`, `C6:6A07` | The pieces of a rock take bit 2 of x instead of bit 8 for the ninth bit of x: that bit is set already, so nothing comes of it, and a piece that hangs over the left edge of the screen is missing there and seen at the right one | a rock (`$5C`) that breaks at the edge |
| `C6:554C` | `Block0319_Run` takes the ninth bit of x from the place of the whole figure for each of its sprites | the figure (`$4C`) half off the screen |
| `C6:B112`, `C6:B6AA` | A branch of the change to a fight reads `$28` for `$26`, and is written for 16-bit A but reached with 8 bits | never: it is for a second round of the angle, which 32 pictures do not reach |
| `C6:B45E`, `C6:B9E6` | the same routines take `$24` from the stack into `$22` | harmless: `$24` is set anew for each picture |
| `C6:4B93` | `Searchlight_Run` changes bit 1 of `modeFlags` to use two tables in turn, but looks at bit 0, which is always set in flight: it writes the table that is shown | not seen as an error on the screen |

**The direction `$12`.** `$12` = 18 comes from the forest of script 30, maps 0110 to 011D. Its rooms are not joined by their exits: the script keeps the number of the room in `v9`, looks up direction and next room in the row `v9 + 2` of its lists,
and only the two entrances set `v9`, to 11 and 13 (`v59` says which). A warp from outside leaves 0. Then the row is one that belongs to something else: direction 18, and the map 272 + 0 - 1 = 271 = 010F, a house that no way out of the forest leads
to. The hero sits because pose `18 * 4 + 1` is in the poses of sitting. In a game played from the start it cannot come: both variables are saved with the game; from the two entrances all 46 states of the forest were walked, and the 67 of the second
maze (script 44, maps 015C to 0168) from its four: only directions 0 to 3. All other `go_map` commands name a direction or take it from a list with values 0 to 3.

## Proof

```
python tools/formats/actor/cli.py verify              the files give the ROM's bytes: 61 ranges, 23,716 bytes
python tools/formats/actor/actortest.py errors        28 wrong files, each refused with file and line; four empty ones, refused with the file
python tools/formats/actor/actortest.py mod           13 changes in 4 files, built and read again from the ROM
python tools/game/actorview.py check                  2,891 poses and 35 lists can be drawn
python tools/game/actorview.py maps all --every 8     all maps in the emulator, 4 processes
python tools/game/actorview.py walk all               the same for the way they go
```

The first four are parts of `tools/check.py`; the last two need the emulator (`build/actorview/`).

**Pictures** (`maps`). For each eighth frame the sprites are made anew from the records of that frame and the files, and compared with the list `7E:2F00`, OAM, the tiles in VRAM and the colours. 544 maps, 33,557 frames, 218,149 sprites with 625,500 tiles: all equal, down to 23,748,986 pixels.
Pictures: 85,474 drawn, all exact, 153 different ones of the 255; lists of sprites (`Sprites_DrawList`): 590, all exact. 30,616 more sprites are made by other routines (hand, windows, behaviours that write their sprites themselves) and are only counted. `Sprites_DrawBytes` (`C6:515E`) was not seen: its behaviours are in scenes that the
runs do not reach. The most sprites in one frame: 44 of 128.

**Ways** (`walk`). `tools/game/actorsteps.py` goes the way of the player and of all persons by the rules above, from the first frame of a map on. It gets the buttons, the flags, the random numbers, and what scripts change; a place is not corrected from the game, so an error would stay; only behind a place that was taken from the game does it begin anew. 1,607 visits of maps:
202,262 places of the player, 140,130 of them while he goes, the longest run 624 frames; 521,899 of persons, 176,640 of them of one that goes, the longest 648 frames. **None is wrong**: x and y with their fractions, direction, pose, step of the walk, waits, ground, height and animation.
Taken from the game and not told: 33,484 places, 32,195 of them on slopes and stairs, 1,289 in frames with the button for yes or the menu. Kinds of objects other than `$0C` and `$0D` are not followed.

**A change shows.** The ROM of `actortest.py mod` has another palette, shadow and other poses for the hero (picture 0) and a longer step for speed 64:

```
python tools/game/actorview.py maps 0005 0034 0058 --rom build/actor-mod/phantasia.sfc --tree build/actor-mod-assets
python tools/game/actorview.py walk 0034 --rom build/actor-mod/phantasia.sfc --tree build/actor-mod-assets
```

On 8 maps: with the changed files 2,047 of 2,055 pictures exact and no place wrong. The 8 are the first frames of map 0004, where the save state of the unchanged ROM has put the hero's old tiles into VRAM; they stay until his next pose. With the unchanged files 449 pictures and
5 places are wrong: the changes are in the running game.
