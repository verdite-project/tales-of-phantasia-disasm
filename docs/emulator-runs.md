# Runs of the game under the emulator

What there is to run, how it is run, and what the runs have shown. The tools are described in the toolkit (`docs/emulator.md` there); the plug-in for this game is
`tools/game/emu.py`, and its first lines say how each action works. Everything below works from the tracked files and the ROM.

## Work RAM that the runs rely on

Addresses are in bank 7E. "Word" is 16 bits.

| place | meaning | evidence |
|---|---|---|
| `$1380` | word: the map, 0000-021F; 0400, 0401, 0402 the world maps of the three times | command 24 writes it; 544 records in EF:3800 (packed) |
| `$132E`, `$1330` | square one comes in at | command 24; saved |
| `$2140` | the player: kind ($0C on a map, $12 on a world map), +$02 x, +$05 y in pixels, +$14 direction (0 up, 1 right, 2 down, 3 left) | the profile `walk` steers by them |
| `$2000` + $50 n | the other entities, the same form | the profile walks to them and talks |
| 7E:9E4B, 7E:AE4B | one byte for each square, `$133C` squares a line, `$133E` lines: bit 5 closed; bit 7: the second table has the number of the floor script | C6:DCCB, C6:DD1F; ways found with it are walked in the jobs |
| `$13B4` | bits 0-1 a text window, bit 2 a script holds the player, bit 3 the menu, bit 7 a battle | `ready` in the plug-in |
| `$142C` | brightness as in INIDISP | pictures of the jobs |
| 7E:BFA0 | the script of the map: word B, word start, then 4 bytes for each person (0) or floor (2): kind, number, word offset; FF. `$13BE` where the interpreter is, `$D5` its stack (empty: $BF80), `$13C0` its wait | C4:0000; actions are begun with them |
| `$14B3` | gold, 3 bytes | cell 0 of the scripts (C4:2DEF); shown by the menu |
| 7E:8969, 7E:8AA9 | bag: number of the thing; how many (bits 0-3), bit 7 is bit 8 of the number | the jobs `things_*`; shown by the menu |
| `$14C3` on | story flags, a bit each | commands $31, $32 |
| 7E:6A91 + $100 n | record of the member at place n (6): +$01 number, +$1B state, +$3F life, +$3B greatest, +$45 skill points, +$41 greatest, +$47 level, +$7B seven things worn (words), +$89 experience (3 bytes), +$26 the spell being said and 1 | battles and menu; the jobs write and read them |
| 7E:7091 + n | skill n of the hero known (n of $64 + n); 7E:7096 + $20 place + n: the same for the others | C4:239F, C1:21E1 |
| `$0728`-`$072B` | the four skills on the hero's buttons: number - $63 (near, far, with Up near, with Up far) | C1:2E46; the jobs `skill_64`-`skill_88` |
| `$03C0`, `$03BF` | group of the battle, background | C8:0020 |
| 7E:8169 + $100 n | monster n: +$01 kind, +$04 x, +$07 y, +$3F life; `$0664` how many are left | requirements `hurt` and `won` |
| `$143C` | steps until the next battle, counted down | `inputs/battle.inp`: it comes at 0 |
| `$05BE`, `$05BF`, `$05CC` | list of spells in a battle: column (3), line on the screen, lines above it | C1:21B2 |

Members: 1 the hero, 2 the healer, 3 the witch, 4 the archer, 6 the summoner; 5 and 7 are guests whose values the menu does not show.

## Input scripts

| file | from | what happens |
|---|---|---|
| `power_on.inp` | power-on | title; the check of the build uses it |
| `start.inp` | power-on | a new game with the name offered, the battle and the scenes of the opening, first moment of control on map 0004; saves the state `control` |
| `menu.inp` | `control` | the menu and each of its pages but saving |
| `walk.inp` | `control` | through the village, a scene at the gate, the world map (the state `world`) |
| `battle.inp` | `world` | a walk until a battle comes, the battle won, back on the map |
| `save.inp` | `world` | the menu saves in slot 1 |
| `load.inp` | power-on, with a save RAM | slot 1 is loaded |

`python tools/emu/inputs.py frames FILE` prints the length. They use the pad only. Start ends the words before the title and the title picture. No button was found that leaves
out the scenes of the opening: A held, B with A, and Start do not get further than A pressed again and again; a press every 8 frames was the fastest of the periods 2, 4 and 8.

## Save RAM

8 KB at B0:6000, three slots; `tools/game/saveslot.py` describes, shows and changes them.

    python tools/game/saveslot.py example build/example.srm      the game itself saves a party of four with many things on a world map
    python tools/game/saveslot.py show build/example.srm
    python tools/game/saveslot.py prove build/example.srm        2368 of 2368 bytes the same; 2354 of 2354 cells as read from the changed file

`prove` writes the slot of the game anew from what it has read, and compares; then it changes many cells, lets the game load the file and compares the work RAM. The example is
made on the spot and not tracked.

## The order of a frame

    python tools/emu/frame.py map|world|menu|battle|scene      calls of the loop, interrupts, DMA, HDMA, each with the line of the picture
    python tools/emu/frame.py pad                              in which frames a held button counts

What it shows is explained in [engine.md](engine.md).

## Jobs

`python tools/emu/joblists/make.py` writes the lists; its first lines say what each is.

    python tools/emu/mkstate.py --rom baserom.sfc --states build/cmp/states/base
    python tools/emu/jobcmp.py run tools/emu/joblists/LIST.jsonl build/cmp/LIST --states build/cmp/states --workers 4

This plays the original alone; `--b NAME=ROM` adds other ROMs to compare with. Every job has a requirement that shows it did what it is for; the last lines of the run count them. A
requirement that is not met is a line with FAILED. `saved.jsonl` needs `build/example.srm`.

| list | jobs | frames | what |
|---|---|---|---|
| `story.jsonl` | 5 | 17,060 | the input scripts `start`, `menu`, `walk`, `battle`, `save` |
| `saved.jsonl` | 1 | 1,060 | `load.inp` with the example save |
| `maps_a`, `maps_b`, `maps_c` | 576 | 402,800 | 544 maps and 32 squares of the three world maps: control after the way in, walks, talks, ways out |
| `events_a`, `events_b` | 275 | 275,000 | scripts of persons and floors, begun by the interpreter: all kinds of commands of each file of scripts |
| `groups_a`, `groups_b`, `groups_c` | 372 | 408,400 | 372 groups of monsters: somebody loses life |
| `skills.jsonl` | 91 | 81,900 | 91 skills in a battle |
| `things_a`, `things_b` | 319 | 204,160 | 319 things in the menu: 238 used or put on |
| `shops.jsonl` | 56 | 42,560 | 56 windows of the scripts: the keys for buying and selling, and control again behind it |
| `menu.jsonl` | 24 | 21,600 | the eight entries of the menu, three ways each |
| `scenes.jsonl` | 151 | 83,930 | the 142 scenes in code, begun by the interpreter; an address in each that runs only near its end or at the step it is played for: [scene.md](scene.md#played) |
| `flight.jsonl` | 1 | 2,000 | the flight over the first world map, with the bit for it set by hand: take-off, turns, height, landing |

1,871 jobs, 1,540,470 frames; `jobcmp.py run` prints the time of each list.

Some requirements prove less than others: `shops`, `menu` ask that the window was opened and, for shops, that the player had control again, not that something was bought or
changed. A battle counts when the group was there and somebody lost life. That takes up to 2,400 frames with the groups in `SLOW`, 1,000 with the others. The maps in `SCENE` of `make.py` begin with a scene of the story and ask only that the map was there.
81 things (`IDLE`) are only shown to be in the bag: the menu does not take them away.

What the jobs met:

- Skills: 24 of member 3 (00-17), 18 of member 2 (1E-2F), 12 of member 6 (36-41), 37 of the hero (64-88). Command 44 takes the numbers between them too, and writes a cell that the
  lists of the menu and of the battle do not show.
- Voices: ten skills send a sample to the sound CPU that no other skill sends (`VOICES` in `make.py`); their jobs ask for it with the requirement `voice`.
- The menu and the shops use 7E:BFA0 on for themselves, and the game unpacks the script of the map again behind them. What the plug-in wrote behind the script is lost then, and is written anew (`keep`).
- The skills 22 and 27 can only be chosen for a member with bit 0 of the state set, 2F with bit 1 or 3 (C1:55C6).
- A way out of the forest (maps 0110 to 011D) after a warp into it leads to map 010F, and the player has the direction $12 there; A before the first step stops the game. The scripts of the forest find the next room from `v9`, the
  number of this one, which only the two entrances set: with 0 they read beside their tables. It cannot happen in a game played from the start ([actor.md](actor.md), "Faults of the original").
- The skills 67 and 75 on the hero's button stop the game when he begins one in the first 160 frames of a battle: the routine C9:D4CB (its stores C9:D569, C9:D610) writes over the records of the monsters
  (7E:8169 on), and the program jumps into data (BRK at C7:9907). From about 190 frames on they work. The two have no name, and the game draws what stands there instead:
  [battle.md](battle.md), "Two arts that do not exist".

## Which code runs

    python tools/emu/joblists/coderun.py build/cmp/LIST ...          share of the bytes in the code map; --missing: what ran and is not in the map; --routines FILE: what never ran

All lists together, but without `scenes` and `skill_88`, run 338,396 of the 481,759 bytes that the code map had then (70.2 %): packing 93.4 %, sound 83.3 %, system 90.8 %, the rest 69.9 %.

These runs showed one stretch that the code map lacked, C6:0A16-0A35 (script command $0A, by the constant of C4:1D65). It is in the map now.
