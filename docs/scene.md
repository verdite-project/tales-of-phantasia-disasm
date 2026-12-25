# The scenes in code

Lightning, seals, balls of light, the travel through time, the ending: 142 programs in bank `$C4`, begun by the script command `start_scene` (`$0F`) through `Scene_Table` (`C4:9A4D`). Modules: `scene`, the shapes of light in `system` ([engine.md](engine.md#shapes-in-the-windows)).

```
python tools/game/scenepage.py uses                    how often which script starts which scene
python tools/show.py Scene_TimeStar                    a scene with its header; the routine that runs in each frame is TimeStar_Run
python tools/emu/jobcmp.py run tools/emu/joblists/scenes.jsonl build/cmp/scenes --states build/cmp/states --workers 4 --ids scene_004
python tools/formats/script/cli.py uses start_scene    in which scripts the command stands; the maps of a script are in the first lines of assets/script/NN.txt
```

- [How a scene works](#how-a-scene-works)
- [What they share](#what-they-share)
- [All scenes](#all-scenes)
- [Two chains](#two-chains)
- [Data](#data)
- [Played](#played)
- [What nothing starts](#what-nothing-starts)
- [Faults of the original](#faults-of-the-original)

## How a scene works

1. The script says `start_scene N`. The routine of the scene is called with `jsr` in 16-bit A and index registers. It loads what it needs, asks `Object_Find` for one or more free records of `mapObjects`, writes a `kind` into each and returns. Then the next command of the script runs.
2. From the next frame on `Objects_Run` calls the routine of that kind (`Object_Routines`, `C1:FE12`) in every frame. X is the record; fields from `+$15` on belong to the scene (`db/modules/scene/structs.txt` has a struct for each).
3. The object ends itself with `kind` = 0, or it becomes a fade (`KIND_COLOURS_FADE`, `Colours_RunFade`) that ends when the colours have arrived. Many never end: leaving the map clears all records.

**The script and the scene talk through variables**, mostly r4 (7E:14C1, the fourth word of `scriptR`): the script sets 0, starts the scene and waits until the scene has written 1; or the scene waits until the script says so. Both ways are named in the table as "r4 = 1".
A scene that must not be overtaken sets bit 3 of `scriptFlags`: the script then stands still until the scene takes the bit back.

**For a new scene** take one that nothing starts, 25, 29, 30 or 63, and keep these rules: channels 1, 2 and 7 on a map go through `hdmaTables` with bit 7 of `scriptFlags`, asked for in every frame; tables in turn in the two halves of `windowTables` by bit 0 of
`frameCounter`; colours into `shownColours` with bit 1 of `frameCopies`; pictures to VRAM `$6600-$6BFF`; test the carry of `Object_Find`.

## What they share

| Routine | |
|---|---|
| `Scene_SetLightWindow` `C4:A763`, `Scene_EndWindow` `C4:4687` | registers for a shape of light: window 2, the fixed colour is added inside; and back to the colour math of the map |
| `Scene_EllipseWindow` `C4:46B5`, `Scene_StarWindow` `C4:434A`, `Scene_PolygonWindow` `C4:6B8F` | the shape for this frame |
| `Colours_RunFade` | a range of the colours goes step by step to what `fullColours` holds |
| `Scene_Flash`, `Scene_FlashWeak`, `Scene_Blink`, `Scene_BlinkWeak` | colours twice or half as bright again; falling back, or for 3 frames |
| `Sparks_Burst` `C4:42A6`, `Spark_Add`, `FlashDot_Add` | small sprites that fly or flash |
| `Scene_SendToVram` `C4:5609`, `Scene_SendToVramDark` `C4:5644` | an unpacked block to the video memory, in a blank or with the picture off |
| `Blank_Ask` `C4:3DBA` | a routine that is called when the map comes back after a fight, which has used up the video memory (scenes 40, 41, 46, 62, 78, 79, 84, 141). There is room for two. The menu needs none, it puts the video memory back itself |

## All scenes

"Until the map is left" means that no code of the scene ends it. Where nothing is said it ends by itself. A number behind a script is how often it stands there. "Block" is a packed block ([formats/packing.md](formats/packing.md)).

<!-- scenes: written by tools/game/scenepage.py -->

| | Routine | What it shows, what it changes, how it ends | Scripts |
|---|---|---|---|
| 0 | `Scene_SpreadPeople` `3E0A` | Gives the white birds of the map (kind $0E, behaviour 1) that are not flying (steps 4) different times until they fly off, in field $2D: 1, 16, 31 and so on, so that they do not all fly at once. | 1, 6, 17, 38 |
| 1 | `Scene_OpenDoor` `3E52` | Puts an opening door over the cell that the player has checked (checkedX, checkedY) and plays its sound. The door is wide when the cell beside it belongs to the same zone (lastFloorZone), else narrow; doorPictureWide and doorPictureNarrow say which picture. | 6, 8, 10 (2), 12 (2), 13 (3), 14, 16, 18 (2), 21, 22, 23, 24, 25, 28, 29, 30, 32, 34, 35, 37, 39, 40, 41, 43, 45 |
| 2 | `Scene_ShrinkingLight` `74C7` | The picture is dark but for a round light in its upper left, which shrinks from 128 to 40 pixels and stays until the map is left. | 3 |
| 3 | `Scene_ShakeShort` `4004` | The picture shakes up and down for 8 frames. | 7 (2), 10, 13 (5), 15, 16 (2), 29 (2), 33 (11), 34 (11), 37 (2), 39 (4), 41, 43 |
| 4 | `Scene_TimeStar` `4094` | The travel through time: sparks spring from the middle of the picture, closer and closer, then a star with five points opens there and turns, brighter than the picture. The script stands still (bit 3 of scriptFlags) until it has its size. r4 then: 1 the star grows on over everything and ends, 2 ends it, 3 and more: it shrinks and bursts into eight sparks. | 0, 15 (4) |
| 5 | `Scene_Pale` `44BA` | The colours 16 to 127 fade to paler and bluer ones: red and green 10 steps up, blue 16. fullColours keeps them until the map is loaded anew. | 0 |
| 6 | `Scene_LightAtPlayer` `453A` | A round light grows at the player, flickers for three seconds, becomes a level line and is gone. The script stands still for so long. | 3, 36 |
| 7 | `Scene_MovingBackdrop` `47C2` | Behind the picture a gradient between two light colours moves upward with the map (HDMA channel 1 into colour 0), until the map is left. | 5, 31 |
| 8 | `Scene_RainBegins` `4A6F` | The sky grows dark, rain begins with a few drops and becomes full within six seconds, and it thunders. Changes the colours 16 to 95. | 5 |
| 9 | `Scene_RainFalls` `4AE8` | The same, but the colours are dark and the rain is full at once. | 5 |
| 10 | `Scene_Colours1` `5011` | The colours 16 to 111 fade to another set, one step a frame. | 8 |
| 11 | `Scene_Colours2` `5047` | The same with another set, slower. | 8 |
| 12 | `Scene_Lightning` `4E4C` | Lightning and thunder (effect 13) again and again: the colours 16 to 19 flash. For maps where only the sky shows it. The object stays until the map is left. | 5 (3) |
| 13 | `Scene_Colours3` `507D` | The colours 16 to 111 become another set at once. | 10 (4) |
| 14 | `Scene_ColoursCycle` `509C` | The same with a fourth set; the third layer is added, and the colours 17 to 30 run through three sets (Colours_CycleSets) back and forth, one every eighth frame. The object stays until the map is left. | 10 |
| 15 | `Scene_RisingSparks` `5193` | For six seconds small sparks rise round the person 13 (objectsByNumber), with a sound. | 10 |
| 16 | `Scene_PulsingLight` `527D` | A round light at the person 13 grows, then swells and shrinks while a window of text is open, 200 frames at least. | 10 |
| 17 | `Menu_RestAtInn` `53D5` | A night at an inn: Menu_RestParty, then the colours 16 to 127 of the map (fullColours) are kept at 7E:8169 and made dark, blue to a half, red and green to a quarter, and two objects ($2A in the first place of mapObjects behind the leader, $19 in a free one) do the rest. The place comes from the variables r2 and r3 of the script (7E:14BD, 7E:14BF); r4 (7E:14C1) becomes 0 here, and the scripts wait until it is not. The script has taken the money before. In: DB = $7E, 16-bit index. Out: A 8 or 16 bits wide. | 2, 8, 10, 12, 14, 16, 18, 20, 22 (2), 27 (2), 28, 30, 31, 32, 33, 36 (2), 38, 44 (2) |
| 18 | `Menu_RestParty` `5393` | Everybody rests: for each of the six members who is there and not away luckOwn becomes a number by chance (0 to 255), the bits 0 to 3 of ailments go, HP and TP are at the most, and the values are reckoned anew (Menu_Reckon). Scene 18 of the scripts; no money is asked for here. In: DB = $7E, 16-bit index. | 6, 7 (2), 8, 10, 22, 24, 27, 28, 29 (2), 35, 38, 39, 42 (2), 43 (2) |
| 19 | `Scene_LightGate` `5585` | A thin beam falls from above, opens to a ball of light with sparks and lightning, stays for 130 frames, closes to a line and bursts over the whole picture. The script stands still until the ball is open. Its sparks are block 201, at VRAM $6800; the third layer is off for it. | 13 (2), 14, 38 |
| 20 | `Scene_MagicSeal` `5A96` | A flat star with three corners turns on the floor and opens, stops and stays as a sign of two triangles until r4; then it grows brighter, takes other colours (208 to 223) and shrinks. r4 = 2 at the end. The script stands still until it has opened. Its pictures are block 199. | 13 |
| 21 | `Scene_PersonVanishes` `6065` | The person of the player's record is pulled upward, blinks more and more and is gone, with a flash and a sound; the script stands still. | 13, 29, 37 |
| 22 | `Scene_Fog` `6192` | The third layer moves in waves, line by line (HDMA channel 7), and its colours 22 and 23 change back and forth. The object stays until the map is left. | 13 |
| 23 | `Scene_IslandRises` `84CA` | The way over the sea to the sunken city: the view goes down from the sky to the water, a round light opens there and changes its colour, and in it an island comes up in mode 7 (block 310) until it is near. The program itself takes over the interrupt (irqMode $FF, NMI on), and the script stands still until all is over. | 49 |
| 24 | `Scene_LoadCompass` `7F36` | Loads block 193 to VRAM $6200 and shows a needle in the middle of the picture that turns the way the object of the script moves (kind $13). The object stays until the map is left. | 49 (15) |
| 25 | `Scene_SealShines` `5FF1` | The colours 208 to 223 become those of the seal and two of them blink; the sub screen is off. The object stays until the map is left. | none |
| 26 | `Scene_ScreensOff` `635A` | All layers and sprites off in the next blank, fixed colour 0. | 4, 13 (3), 21, 28, 29, 43 |
| 27 | `Scene_StoneSeal` `6385` | The long scene of the seal that breaks, led by r4: 1 the sign on the stone glows and four times stones burst from a person (128 to 131), 2 comes back; then a ball of light grows and shakes; 3 comes back; 4 and 5 shaking, 6 the light in the floor, 7 the picture goes dark with a ball of light, 8 comes back; a wide beam opens, 9 comes back; 10 the beam closes and the picture is as before with the third layer. Changes r4 itself after 1, 2, 7 and 9. | 13 |
| 28 | `Scene_WorldBegins` `6D5B` | The world map appears out of the dark: its colours 16 to 143 fade in, and the colours 208 to 223, a set of Map_ColoursDA, fade to black; 219 to 223 of them are first taken from flightColours, which is cleared. nmiMode 2 while it runs. | 49 (4) |
| 29 | `Scene_SetFlag3` `6E86` | Sets bit 3 of modeFlags, which nothing reads. | none |
| 30 | `Scene_LeaveIfAsked` `6E8E` | Ends the game loop when bit 1 of sceneFlags is set. No code sets that bit. | none |
| 31 | `Scene_LightFalls` `6E9D` | A ball of light above grows brighter with sparks (r4 becomes 11); r4 = 13 makes it fall as a pillar to the ground, the third layer line by line, with flashes; then it goes out and r4 becomes 14. r4 = 15 ends it at once. | 13 |
| 32 | `Scene_LightFallsAside` `72CC` | The pillar of scene 31 falls at once, from the right to the left; it has no flashes of its own before. | 13 (2), 15 |
| 33 | `Scene_LightBursts` `73C6` | A trembling light grows for three seconds, then bursts over the picture. r4 becomes 18 at the burst, 19 at the end. | 13 |
| 34 | `Scene_DarkWeather` `754B` | Takes the colours of the rain (Scene_RainBegins) for the background and makes everything darker, step by step. | 19 |
| 35 | `Scene_RainOnly` `4B29` | Rain and thunder without other colours. | 19 |
| 36 | `Scene_LoadCart` `75EF` | The car on rails: loads its pictures (block 202) to VRAM $6800 and puts it on the map; the script sets its place in the fields. The object stays until the map is left. | 17 |
| 37 | `Scene_HeatWaves` `7E18` | The third layer waves up and down line by line (HDMA channel 1), as in hot air, until the map is left. A window of text is left out. | 16 (2), 21 (2), 23 (2), 34, 39, 43, 45, 46 (2) |
| 38 | `Scene_SparksAbove` `8135` | For six seconds small sparks rise in the upper middle of the picture, with a sound. | 15 (2) |
| 39 | `Scene_FireFlickers` `F7A4` | The colours 32 to 63 go out and flare up again at moments by chance, until the map is left. | 46 (2) |
| 40 | `Scene_ThirdFadesOut` `81E9` | The colours 25 and 26 of the third layer fade to black (27 is set to 0 in fullColours too, but the range of the fade ends before it), with a sound. The layer goes on being added until the map is loaded again: only then is Job_NoColourMath called. | 16 (2) |
| 41 | `Scene_NoColourMath` `8234` | No colour math from now on, also after a fight. | 16 (2) |
| 42 | `Scene_HealFighters` `8248` | HP and TP full and the poison and the like away for the first four members, also for those who are away. | 4, 5, 13, 16 |
| 43 | `Scene_LoadBlock200` `827A` | Loads block 200 to VRAM $6600, with the picture off. | 23 |
| 44 | `Scene_Quake` `82A1` | The ground trembles in waves (HDMA channels 1 and 7: x of the front and the ground layer), for 45 rounds; the script stands still. | 23 |
| 45 | `Scene_ShipSways` `8403` | The ground layer sways up and down slowly, as on a ship, until the map is left. | 22 |
| 46 | `Scene_LoadBlock209` `8452` | Loads block 209 to VRAM $6A00, with the picture off, now and after each fight on this map. | 15, 16, 31 (2), 36, 42 (5), 46 (6), 49 |
| 47 | `Scene_Dark` `8481` | The colours 16 to 127 are black until the script sets r4; then they fade in. | 24 |
| 48 | `Scene_Bubbles` `8AE0` | Now and then something small rises in the lower part of the picture, until the map is left. | 15, 42 (5) |
| 49 | `Scene_LoadFlightSprites` `8B67` | World_LoadFlightSprites: the pictures of the riders in the air. | 49 |
| 50 | `Scene_ThreeFliers` `8B74` | Three riders fly in the picture (kinds $45 and $46, code of the maps), led by kind $47. | 49 |
| 51 | `Scene_ShowCaption` `8C5C` | A page of text or a picture between the scenes that the title shows by turns; r4 says which (Caption_Pages). Scene_EndCaption takes it away. | 1, 12, 13, 15 (2), 25, 42 (4) |
| 52 | `Scene_EndCaption` `91AA` | After a caption: the layers and the colour math of the map as before. | 15, 42 |
| 53 | `Scene_TitleShow` `92C2` | Title_RunShow, the show of pictures before the title. A button ended it: the game loop ends. Else map 2 is loaded and the script goes on there. | 1 |
| 54 | `Scene_Shutters` `9316` | Two windows of light in the middle of the picture (HDMA channel 1), until the map is left. | 12, 13, 15, 25, 42 |
| 55 | `Scene_ShowFace` `9351` | In the ending: the picture of the hero r4 for 120 frames at one of six places (Face_Places). | 42 (5) |
| 56 | `Scene_FallingLeaves` `A08D` | Leaves or petals fall, one every eighth frame, until the map is left. | 31 (2), 36 (2) |
| 57 | `Scene_UnderWater` `9E2C` | The ground, the front and the third layer sway in waves line by line, as under water (HDMA channels 1, 2 and 7), until the map is left. Windows of text stand still. Sets bit 7 of sceneFlags. | 32 (4), 34, 37 (14) |
| 58 | `Scene_LastFlight` `938E` | The end of the story: a thing with a ball of light rises out of the clouds and flies away to the stars in mode 7, then the names of the makers go by, then EndNames_Show. The script stands still at first. | 49 |
| 59 | `Scene_Lantern` `9B69` | All is dark but for a round light at the player, until the map is left (HDMA channel 1; shape Lantern_Edges in bank EF). Sets bit 6 of sceneFlags. | 33 (7), 40, 46 (2) |
| 60 | `Scene_PersonVanishes2` `9CA9` | As scene 21, with a weaker flash and other colours that blink (68, 72, 73); the script stands still. The bank of mapColours is cleared, which nothing tests. | 33, 37, 46 |
| 61 | `Scene_HurtParty` `9D33` | Ground_HurtParty once. | 33 |
| 62 | `Scene_LoadBlock206` `997C` | Loads block 206 to VRAM $6800, with the picture off, now and after each fight on this map. | 33 |
| 63 | `Scene_ColoursTurn` `9D38` | The colours 29, 30 and 31 change places every eighth frame, until the map is left. | none |
| 64 | `Scene_Fanfare` `9D70` | The song $2C plays for 400 frames; the script stands still, and texts go on by themselves. Then the song of before, and all persons stop. | 6 (9), 8 (2), 10 (3), 12 (2), 13 (2), 16 (5), 18 (3), 21 (5), 23, 24 (4), 25 (3), 27 (2), 28 (2), 30 (7), 31, 32, 33, 34 (9), 35 (3), 36, 37 (4), 38 (4), 39 (2), 40, 42, 43 (2), 44, 45 (3), 46 (5), 47 (3) |
| 65 | `Scene_DarkenAtOnce` `9DEB` | Scene_DarkenColours, and the shown colours at once too. | 13, 14, 15, 21 |
| 66 | `Scene_LoadBlock201` `9E05` | Loads block 201 to VRAM $6A00, with the picture off. | 5, 13 (2), 15 (2), 29 |
| 67 | `Scene_StopColourMath` `99AB` | Like scene 41, but only at once. | 13, 22, 23, 34, 45 (2) |
| 68 | `Scene_CircleCloses` `A195` | The picture goes black, a circle around the lower middle closing; the script stands still. | none |
| 69 | `Scene_CircleOpens` `A1B9` | The picture opens as a growing circle; the script stands still. | none |
| 70 | `Scene_ColoursFlow` `A263` | The colours 29, 30 and 31 change places in a soft way, a fade every 32 frames, until the map is left. | 34 |
| 71 | `Scene_ColoursFlow2` `A2D7` | The same with the colours 21, 22 and 23, every 96 frames. The object stays until the map is left. | 35 (2), 45 |
| 72 | `Scene_Bolts` `A2FB` | Bolts of lightning shoot into the picture from left and right in turn, faster and faster; the picture is dark but for them. r4 = 1 at the end. | 30 |
| 73 | `Scene_Flash` `5E66` | Makes the colours 32 to 127 twice as bright and lets them fall back (Colours_RunFade). | 28, 29, 40, 46 |
| 74 | `Scene_WhiteOut` `A4F9` | Sparks spring from the middle for four seconds, then the picture is white with dark figures (r4 = 1), and the colours come back (r4 = 2). | 29 |
| 75 | `Scene_SealBursts` `A721` | A flat star of light on the floor with twelve flames around it trembles for four seconds, turns, and bursts to a ball of light with an endless shake (r4 = 1). The object stays until the map is left. | 28 |
| 76 | `Scene_FloatingLights` `A993` | 24 lights float in a band across the picture, until the map is left. | 21 (2) |
| 77 | `Scene_StarFalls` `AAC9` | A beam falls from the upper right to the ground, bursts there with a shake that dies out, the colours turn to others and the light spreads. r4 = 1 two seconds after; then the colours 240 to 255, those of the hero, become white. The object stays until the map is left. | 21 (2) |
| 78 | `Scene_LoadBlock190` `ACFE` | Loads block 190 to VRAM $6A00, with the picture off, now and after each fight on this map. | 16 (3), 45 |
| 79 | `Scene_ThirdGreen` `AD2F` | The colours 21, 22 and 23 of the third layer become others, also after a fight, and it is mixed without halving. | 45 (3) |
| 80 | `Scene_FloatingFigures` `AD74` | Two things float up and down in the picture (block 204 and four tiles of a person), until the map is left. | 49 |
| 81 | `Scene_LightWalks` `AF8D` | A ball of light grows in the middle of the picture; with r4 = 1 it goes to the right and down, shrinks to the ground and goes out (r4 = 2); r4 = 3 lights the last shape again. The object stays until the map is left. | 22 |
| 82 | `Scene_IslandNears` `B207` | The island of scene 23 comes out of the dark, turning, and nearer and nearer in mode 7, with sounds; r4 = 4 when it is so near that few points fill the picture. Bit 5 of scriptFlags: only sprites and this are run. The map must be loaded again afterward. The object stays until the map is left. | 22 |
| 83 | `Scene_LightAwaits` `B44A` | The persons stand in a ball of light on a dark picture; with r4 not 0 it closes and the colours come back. | 35 |
| 84 | `Scene_LoadBlock350` `B536` | Loads block 350 to VRAM $6A00, with the picture off, now and after each fight on this map. | 21 (3), 32, 33, 44 (2) |
| 85 | `Scene_DayColours` `B567` | The colours 32 to 95 follow the hour (steps walked), until the map is left: night, morning, day and evening. r4 = 1 at 240 of 480. | 44 |
| 86 | `Scene_LightsAppear` `B750` | Groups of six floating lights appear, four times, on the sub screen; each group passes into the picture before the next. | 21 |
| 87 | `Scene_StarOpens` `B86B` | A star with sparks opens in the middle of the picture (r4 = 1), shrinks another way and is gone. | 15 (2), 28 (2), 29 (2), 41 |
| 88 | `Scene_Colour23` `B97D` | The colour 23 fades to grey. | 29 |
| 89 | `Scene_LoadBlock349` `99B7` | Loads block 349 to VRAM $6800, with the picture off. | 8 |
| 90 | `Scene_LightGrows` `B9A4` | In the darkened picture a flickering light grows in three pushes; r4 = 1 when it is full; r4 = 2 ends it, with the colours of the map. | 15 |
| 91 | `Scene_LightBreathes` `BB60` | A band of light nearly as wide as the picture glows and fades twice, glows again, and narrows to a ball (r4 = 1) that stays until the map is left. | 15 |
| 92 | `Scene_LastPicture` `BC87` | Words (block 341) open line by line over the picture; with r4 = 1 (it becomes 2) all goes dark, and a new picture (block 307) comes in mode 4. The object stays until the map is left. | 5 |
| 93 | `Scene_WhiteFigure` `BF6F` | The colours 241 to 255 become white for 70 frames: the hero and whoever else has the palette 7 is a white figure. Then they fade to black while the sprites are added to the picture, so the figure vanishes. All persons take the palettes of the covered (bit 15 of mapFlags). | 39, 41 (2) |
| 94 | `Scene_WhiteWave` `C016` | The hero and whoever else has the palette 7 becomes white (colours 241 to 255), then fades out, as in scene 93. The ground layer, now with the map at VRAM $5000, goes on the sub screen too and moves in waves (HDMA channel 7), and a light opens over it and closes slowly (r4 is one more at the end). The script stands still until the light is open. | 35 |
| 95 | `Scene_LampsBlink` `C276` | The colour 46 changes between two tones, and 76 to 78 change places, every 34 frames, softly, until the map is left. | 35 |
| 96 | `Scene_SealRing` `C315` | Flames run along the sides of a large triangle of 43 sprites for three seconds, the picture blinks; r4 = 1 at the end. | 37 |
| 97 | `Scene_LightChanges` `C445` | The colours 32 to 111 become a second set, 32 frames later a third, after a second the second and after four seconds the third again, with sounds. | 15 |
| 98 | `Scene_BlueMix` `CF59` | The colour math adds a fixed colour, half, of 31 parts blue, 15 red and 15 green. | 12 |
| 99 | `Scene_TimeStorm` `C455` | The travel in the machine: colours as in scene 97 at first, then the picture is replaced by a storm of colours (three HDMA channels, blocks 207 and 208) with lightning; r4 not 0 ends it with a ball of light (r4 = 2). Removes scene 48. | 15 |
| 100 | `Scene_Hologram` `CF73` | The picture of a speaker appears on the third layer, with lines that jump by chance (HDMA channel 7). Scene_HologramEnds takes it away. | 35 (4) |
| 101 | `Scene_ShakeUntil` `401A` | The picture shakes up and down until the script sets r4. | 14 (2), 35 (2), 41 |
| 102 | `Scene_HologramEnds` `D141` | The colours of the third layer fade to black, and Hologram_Run is removed. | 35 (3) |
| 103 | `Scene_RockComes` `D192` | The view goes up from the clouds to the sky with the sun, and a rock (block 353) comes out of the distance in mode 7 until it is near. The script stands still at first. | 49 |
| 104 | `Scene_Bombs` `D5D6` | Burning stones fall from the sky all the time, each with a burst of light where it hits, until the map is left (block 296). | 49 |
| 105 | `Scene_PoisonFog` `6173` | The waves of Scene_Fog, and the air hurts the party (PoisonAir_Run). The waves are only the changing colours then. | 13, 37 (14) |
| 106 | `Scene_Creature` `D93C` | A light opens above, and what is drawn with the sprite colours 224 to 239 (the creature, an object of the script), black until then, appears as a white figure, with lightning around, while the ground layer moves up and down in waves; then its colours come (r4 = 1). | 40 |
| 107 | `Scene_BallRises` `DD1D` | A trembling ball of light grows for four seconds in the middle, shrinks (r4 = 1), rises and falls away. The object stays until the map is left. | 40 |
| 108 | `Scene_BallFalls` `DE5E` | A bright ball falls from above to the middle (r4 = 1), then shrinks to nothing (r4 = 2). | 40, 41 |
| 109 | `Scene_LampFlickers` `DF37` | Two colours of one of four palettes flicker like a broken lamp for a while, again and again, until the map is left. | 40 (5), 41 |
| 110 | `Scene_BallLeaves` `DFFD` | A ball of light grows at the player (r4 = 1) and rises out of the picture (r4 = 2). | 41 |
| 111 | `Scene_WhitePersons` `E0D1` | The persons with the palettes 1, 2, 5 and 6 (colours 144 to 175, 208 to 239) become white, the hero with palette 7 does not; with r4 not 0 their colours come back. | 37, 45 |
| 112 | `Scene_SparksGather` `E177` | Two clouds of 64 sparks burst; with r4 = 1 each flies to its place in a figure (SparksGather_Places), r4 = 2 ends them. | 30 |
| 113 | `Scene_DarkenColours` `75AE` | FullColours 16 to 255: red 2 less, green 5 less, blue half. The colours fade there when something lets them. | 16, 36 |
| 114 | `Scene_ThirdBySteps` `E495` | The third layer takes four sets of colours, one with each change of r4 (0, 1, 2, other), with a flash and thunder each time. | 13 |
| 115 | `Scene_Mosaic` `E567` | The upper part of the picture is coarse and coloured, by two fixed HDMA tables, until the map is left. | 12 |
| 116 | `Scene_LightWithin` `E65A` | A light with sparks grows over the picture, and one palette of persons turns white and back every 64 frames. The object stays until the map is left. | 36 |
| 117 | `Scene_WaterTurns` `E78D` | The colours 113 to 121 change places every fourth frame, until the map is left. | 41 (3) |
| 118 | `Scene_PictureBreaks` `E817` | The ground layer jumps line by line as on a bad screen for five seconds (r4 = 1), is pressed to a line, and that shrinks to a point; then the layer is off. The script stands still. | 41 |
| 119 | `Scene_ColourBars` `EB51` | Bars of a colour by chance, new in every frame, over the whole picture until r4 is not 0. | 41 |
| 120 | `Scene_PictureOpens` `EC34` | The picture on the front and the ground layer opens from the middle line up and down; the script stands still. | 41 |
| 121 | `Scene_LeavesInWind` `ED4B` | Leaves fly across the picture from left to right until r3 is not 0. | 5 |
| 122 | `Scene_ShakeForever` `402E` | The picture shakes up and down until the map is left. | 13 (3), 15 |
| 123 | `Scene_LightLines` `EE51` | The backdrop is filled with bands of light that grow and shrink, with thunder and flashes, until r4 is not 0. | 8 |
| 124 | `Scene_ThingDissolves` `EFAF` | The things of block 349 (scene 89) dissolve point by point in 64 frames; the script stands still. | 8 |
| 125 | `Scene_LoadBlock344` `99DE` | Loads block 344 to VRAM $6A00, with the picture off. | 26 |
| 126 | `Scene_LoadBlock343` `9A05` | Loads block 343 to VRAM $6800, with the picture off. | 39 |
| 127 | `Scene_FlyToWorld` `9A2C` | Title_RunFlight, then the world map in the view of a flight, at the place `result`, r1. | 15, 35 (2) |
| 128 | `Scene_SparksRise` `F093` | Sparks turn upward around the player for four seconds; the script stands still. | 7 (4), 30, 40 (4), 43 |
| 129 | `Scene_LoadBlock346` `F201` | Loads block 346 to VRAM $6800, with the picture off. | 35 |
| 130 | `Scene_BeamDarkness` `F228` | The picture trembles and is darkened; with r4 not 0 a light flashes, then a beam comes from the upper right to the middle, with sparks where it hits, and goes away. | 49 |
| 131 | `Scene_LoadBlock323` `F584` | Loads block 323 to VRAM $6600, with the picture off. | 13 (2) |
| 132 | `Scene_Explosions` `F5AB` | After a flash nine explosions follow each other in the middle of the picture and go on burning, while it trembles, until the map is left (block 316). | 49 |
| 133 | `Scene_GiveTitle` `F77E` | The hero gets the title r4 (heroTitles) and carries it. | 6 (6), 25 |
| 134 | `Scene_CopyPlayer` `F876` | Leaves a second picture of the player where they stand (kind $4C, code of the maps). | 34 |
| 135 | `Scene_WaterShines` `F8A1` | The colours 123 to 125 blink white as long as the script holds the player (bit 2 of windowFlags). | 40 |
| 136 | `Scene_OrbRing` `F909` | Four orbs circle on a flat ring that sinks into the picture and widens, then r4 becomes 1 and bolts strike from the orbs; while r4 stays 1 there are fewer of them. Until the map is left. | 35 |
| 137 | `Scene_LavaTurns` `FCC4` | The colours 161 to 166 and 225 to 230 change places every fourth frame, until the map is left. | 15 |
| 138 | `Scene_HasTitle` `FD52` | Result = 1 when the hero has the title `result` (0 to 7 only), else 0. | 25 |
| 139 | `Scene_SparksAtPlayer` `FD67` | A blink, and eight sparks fly from the player. | 46 |
| 140 | `Scene_FrontJolts` `FD7C` | The front layer drifts in jolts after a table, with a flash. The object stays until the map is left. | 13 |
| 141 | `Scene_LoadBlock329` `FDFD` | Loads block 329 to VRAM $6600 in a blank, now and after each fight on this map. | 34 |

<!-- end of scenes -->

Scripts 0 to 47 belong to maps, script 49 to the world maps. In script 34 the number of one scene stands in a variable; the values it can have are 68, 69 and r1. These two scenes start in no other way.

## Two chains

- **Before the title.** Map 4 runs script 1: `Scene_ShowCaption` (51) shows the page r4 of `Caption_Pages`, `Scene_EndCaption` (52) takes it away, and between them maps with their own scripts show places of the story. Scene 53 is the fight and the flight of the title.
  Any button ends it (`demoRuns`).
- **On the world map.** Script 49 has one event for the world, `afterNaming` tells it what to do: 1, 9, 10, 11 scene 28; 2 the scenes 49 and 50; 3 the scenes 46 and 58, the end of the story; 4 scene 80; 6 and 7 the scenes 103 and 104; 17 scene 130; 18 scene 132; 71 scene 23.
  They need the view of a flight (`worldHeight`, `worldAngle`, `flying` set before): without it the horizon is missing. Scene 104 goes on where 103 stops: started alone it colours the whole picture instead of an ellipse, because the window registers are those that 103 has left.

## Data

All tables stand in bank `$C4` behind the scene that uses them, but for `Lantern_Edges` (`EF:360C`), the half circle of scene 59. They are typed lines in `db/modules/scene/data.txt`, so the source has them as numbers with a header that says what a column is:

- places: `Cart_Places` (nine stations and corners of the rails), `Face_Places`, `SparksGather_Places` (64 points of a figure), `OrbRing_BoltPlaces`;
- ways: `Cart_PathStarts`, 5 x 5 addresses of `Cart_Paths`: direction and next place, closed by `$FF`; `FrontJolts_Drifts`;
- sprites: `Cart_Sprites`, `Compass_Sprites` (eight directions), `LastPicture_Sprites`, `Bomb_Sprites`, `Explosion_Sprites` with `Explosion_Starts`, `CreatureBolt_Sprites`, `OrbRing_Bolts`;
- waves: `Fog_Waves`, `UnderWater_Waves` (32 lines), `WhiteWave_Waves` (16);
- colours: `Colours_CycleSets`, and three tables of 128 lines for the storm of scene 99 (`TimeStorm_Colours1` to `3`), in the form of HDMA mode 3: the number of the colour twice, then the colour;
- HDMA tables that never change: `Shutters_Table`, `Mosaic_Sizes`, `Mosaic_Tints`, `Creature_Windows`, `LastFlight_Horizon`, `RockComes_Horizon`.

Whole sets of colours come from the bank `$DA`, pictures from packed blocks.

## Played

`tools/emu/joblists/scenes.jsonl` has a job for each of the 142 scenes, 151 in all: some scenes have two ways. `tools/emu/joblists/scenes.py` is the list they are made from: map, what is set before, and an address that runs only when the scene has got as far as the text there says.

```
python tools/emu/jobcmp.py run tools/emu/joblists/scenes.jsonl build/cmp/scenes --states build/cmp/states --workers 4
base: 151 job(s) did what they say, 0 failed
```

What this proves: the routine runs, the scene gets to its end or to the step named in the list, and the game goes on. That the picture is what the table says was looked at in pictures of all 151 jobs. It is not proved that a scene looks the same at its place in the story: most jobs start it by a small script on a quiet map,
and a scene that only loads pictures (43, 46, 62, 66, 78, 84, 89, 125, 126, 129, 131, 141) shows nothing there.

## What nothing starts

`python tools/game/scenepage.py uses` gives 0 for the scenes 25, 29, 30, 63, and for 68 and 69, which start through the variable. All others stand in a script; 564 starts.

- 25: the colours of a seal blink; the scene stands behind 20 in the code and uses its colours.
- 29 sets bit 3 of `modeFlags`; `python tools/show.py modeFlags` lists no reader that tests it. 30 waits for bit 1 of `sceneFlags`, which no code sets. Both look like leftovers of a way to end a scene from outside.
- 63 turns three colours at once; 70 does the same softly and is used.
- `Unused_LoadBlock211` (`C4:81BC`) is no scene: like the loaders, but nothing calls it.

## Faults of the original

| Where | What happens | How to see it |
|---|---|---|
| `SignGlow_Run` `C4:6CEE` | With r4 = 10 the object should become a fade (`lda #$19`), but `stz` clears its kind. The dark colours of the last frame stay until something else changes them | seen in job `scene_027`: kind 0 in the frame of r4 = 10, and the colours come back 7 and 9 frames later only because the weak blink of the same scene (`Blink_Run`) copies all of them |
| `FlyingStones_Run` `C4:6C7C` | A value is loaded, masked and loaded again; the second should be a store. The stones do not change their priority on the way up | read in the code: nothing is written between `C4:6C78` and `C4:6C83` |
| `PoisonAir_Run` `C4:D8C4` | The loop ends at 7E:6F91: the sixth place is never hurt | seen in job `scene_105` with six members of 800 HP set by a script: five fall to 0 in eight steps, the sixth keeps 800 |
| `Scene_HealFighters` `C4:8248` | Heals the first four places only, and also who is away | seen in job `scene_042` with six members of 1 HP, the fourth away: the first four get 800, the others keep 1 |
| `FrontJolts_Run` `C4:FDA7` | The table has five entries and no end. 255 frames after the last one the code behind the table is read as drift | seen in job `scene_140` with 2,600 frames: five entries in 132 frames, then 16 more out of the code, such as `$20C2`, `$20E2` |
| 92 of 175 calls of `Object_Find` in this module | The carry is not looked at. When no record is free, `Object_Find` answers with X = 7E:2EB0, so the scene takes the last record away from the object that has it, and that one is gone; the scene itself runs | seen in job `scene_004` with all records filled by a script: carry set, X = `$2EB0`, the scene goes to its end |
| scenes 12, 21, 60 and others | clear the bank of `mapColours`; no code tests it | no effect |
