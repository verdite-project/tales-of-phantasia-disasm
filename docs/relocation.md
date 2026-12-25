# The moved ROMs

What a moved ROM is, how it is checked and what a check is worth: `toolkit/docs/relocation.md`. This page has the state for this game.

```
python tools/build.py --build-dir build/x --moved rot=rotate shuf=shuffle=2 lab=shuffle=1,labels r256=rotate=256
python tools/emu/compare.py --a baserom.sfc --b build/x-lab/phantasia.sfc --inputs inputs/battle.inp --channels video,apu,ppu,spc --list
python tools/game/soundram.py build/x-lab/phantasia.sfc 200 1000 3000            # what of the sound processor's memory differs
python tools/emu/mkstate.py --rom build/x-lab/phantasia.sfc --states build/cmp/states/lab
python tools/emu/jobcmp.py run tools/emu/joblists/LIST.jsonl build/cmp/LIST --states build/cmp/states --b lab=build/x-lab/phantasia.sfc
python tools/emu/firstdiff.py build/cmp/LIST --states build/cmp/states --b lab=build/x-lab/phantasia.sfc --channels video     # why a job differs
python tools/emu/audit.py --inputs inputs/battle.inp --moved build/x-lab
python tools/dis/shiftcheck.py coverage build/x-rot build/x-shuf build/x-lab build/x-r256      # addresses that no layout changed
```

`load.inp` needs `--sram build/example.srm`; the lists of jobs: [emulator-runs.md](emulator-runs.md#jobs).

| Layout | Bytes that moved |
|---|---|
| `rot` | 5,934,051 |
| `shuf` | 4,230,966 |
| `lab` | 4,290,029 |
| `r256` | 1,851,958 |

`build.py` prints them. `lab` is the strictest layout: it cuts at every name, not only where a routine or a typed table begins. `shuffle=2` stands for `shuf` because the start
states of the jobs come out the same as in the original there; with `shuffle=1` one is a frame off.

## What was played

| | Frames | Pictures that differ, in each of the four layouts |
|---|---|---|
| `power_on.inp` | 3,572 | 0 |
| `start.inp` | 9,086 | 0 |
| `walk.inp` | 1,548 | 0 |
| `menu.inp` | 2,638 | 0 |
| `battle.inp` | 3,000 | 0 |
| `save.inp` | 724 | 0 |
| `load.inp` | 1,048 | 0 |
| `opening_songs.inp` | 7,056 | 0 |
| `flight.jsonl` | 2,000 | 0 |

The sound (channels `apu` and `spc`) differs in every run from frame 61 on, in its time and in what lies behind the samples: first two rows of the next table.

210 jobs out of all the lists, 174,600 frames, each on the four layouts:

| | All pictures the same | 1 to 4 others | more |
|---|---|---|---|
| `rot` | 90 | 108 | 12 |
| `shuf` | 168 | 11 | 31 |
| `lab` | 185 | 20 | 5 |
| `r256` | 186 | 15 | 9 |

In `rot` the start states are a frame off, which shows in one picture (frame 11) of almost every job. Of the jobs with more than 4, all are explained by the two tables below:

- Time: the same pictures a frame sooner or later (`event_27_2_F3`, `map_018D`, `skill_37`, `scene_023`), and what the keys of the job make of that. 26 of these jobs were
  played again without the keys: 24 show the pictures of the original, some frames later, but for one or two. In group `09D` 13 pictures are new, because two figures that flicker
  meet in another phase. The last is group `119` (below).
- Faults of the original: skills `77` and `88` (`C1:B88C`), group `071` (`C1:B543`), groups `119` and `10F` (`C5:D0F2`).
- Lines of a picture: scene `103`.

All 151 jobs of `scenes.jsonl` on `lab`: 139 the same, 11 with one picture and `scene_091` with 47 in which 2 to 18 points of one line differ.

A fifth layout that nothing was corrected for, `shuffle=7,labels` (4,291,977 bytes), was built when the database was finished: 0 differing pictures in the eight input scripts,
and 66 other jobs drawn at random, 130,480 frames for both ROMs. 51 have all pictures the same, 4 have 1 to 7 others, 3 have 9 to 16 and 8 more. Skill `77` is the fault at `C1:B88C`. Eight of the others
were played again without keys: 9 of 9,900 pictures are not in the original as well (a ring of light in group `111` with some lines a step ahead, a cloud of an explosion in group
`159` a step ahead); all others are the original's pictures, some frames earlier or later. So are those of the six that were not
played again, but for one picture each in `event_0E_2_8A` and groups `09B` and `0C7`.

## Differences that are no fault of the build

| Where | What |
|---|---|
| memory of the sound processor, from frame 61 | C0:0600-0BFF and C0:2180-2600 send samples in blocks of $78 bytes, so up to 79 bytes behind a sample go along, and other ones when something else lies there now. They lie behind the block with the end mark; no voice gets there. `soundram.py` counts them: nothing differs inside a sample that a voice plays. In `r256`, where the samples stay in their order, the memory is the same |
| time of a command to the sound processor | the program waits for an answer (`C0:0C64`, `C0:091E`) or for the end of a line (`C1:FB32`, `C1:FB55`). Moved code takes some clocks more or less, as an indexed read over a page costs one more, and then the loop goes round once more or less |
| voice of an effect, from frame 2382 of `start.inp` | `C0:2615-26A2` looks at an answer of the sound processor to choose one of two voices. The answer comes some clocks earlier or later, and the effect plays on the other one |
| one byte of the pictures for the flight | `CA:88D9` sends $1800 bytes in one blank between two pictures. That takes a little longer than the blank, so the last bytes are lost, and how many depends on the clock at which the wait at `C9:D95F` ends |
| start of a battle | the groups of enemies (`C9:E000`) hold addresses of colours. When those move, the block is packed anew, and unpacking it takes some clocks more or less |
| a frame more or less in jobs | the start states and the ways into a battle or a map load for some frames. The end of the loading falls into the frame before or behind; the keys of a job come by frames, so they meet the game one step further on. From there on it is another game: a battle with other hits. `firstdiff.py --channels video` shows that both ROMs run the same instructions up to a key or a frame counter (`$8C`, `$93`) |
| one frame of twice the size, or other pixels in one to six lines, in single frames of jobs | the program writes to the PPU, or into a table that HDMA reads, while the picture is drawn, and the write falls some clocks earlier or later (the shapes of light of scene 103, `C4:D4FF`). In some battles the emulator gives one frame as 512 x 448 because the mode of the picture changes within it; the points are the same ones |

## Faults of the original that a moved ROM shows

The original reads something that is not meant for it in these places, and gets by; elsewhere other bytes lie there.

| Where | What |
|---|---|
| `C4:2E5E`, commands of the scripts | a script that runs over its end meets numbers without a command. Their entry is 0, and the jump leads to `C4:0000`, the interpreter itself, which goes on. In a moved ROM something else lay there, until each such entry became the address of the interpreter (`ptrfield` lines behind the table in `db/seeds.txt`) |
| `C1:B7CB`, `C1:B684` | take the second rectangle of a picture that has only one: `C9:11A4`, `14BB`, `243E`, `2AED`, `1792`, `1797`, `179C`, `1C29`. The bytes behind are taken for an address in bank C0, and the four words there for the rectangle |
| `C1:B88C`, `C1:BBDA` | the same with the pictures at `C3:2833-2CE2` |
| `C1:B510`, `C1:B543` | look whether a figure stands above or below: `cmp $0007,x`, its height, but the data bank is C0 at that point and not 7E, so the word comes from the program (`C0:6A98`, `6B98` … for the heroes). The line for the other direction, `cmp $7E0004,x`, is right. A battle can go on differently when bank C0 moves |
| `C1:B00A`, `C1:B09E` | a figure without a picture has the address 0: the record is read from the start of bank C3 or C9, where code lies |
| `C2:B14A` | a hero without a skill on a button: number 0, less 1, is $FFFF, and the byte is read from `C3:6AA5`. Bit 2 of it chooses the colours of an empty line |
| `C7:F0FD` | the first step takes a counter as it stands in the record, which can lead behind the 8 shifts into the $20 of the next table. Both are one `unit` |
| `C5:D0F2` | for the first four steps of an effect nobody has set Y: what an earlier loop left in it (`C800`, a place in work RAM) is taken for a picture in bank C5, and the bytes of the program there are drawn as tiles |
| `C6:0AB7`, `C1:ABF2` | one more step than the table has. `unit` lines keep what follows with them |
| `C7:3198`, `5961`, `63AB`, `A1A4`, `ABCF` | called with a 16-bit A, `cmp #$58` takes a byte of the next instruction along, and the rest of that one runs as `ora ($60,x)`. What is compared is never equal, and the routine ends as if it were not its turn |
| `C1:FB39`, `C1:FB5C` | send $80 bytes for each piece of a figure, four squares, also where the piece is one square of $20 (the cursors at `40:F1C0-FD60`): `C1:FA27` looks at `$28`, large or small, as a word, and `$29` is not always 0. The three others are not shown |
| `C1:CBAB-CC07`, `C1:01CD` | a table for the picture is read on into the program behind it. Channel `ppu` only: the lines are below the picture |

## What the layouts do not move

| Place | Why |
|---|---|
| CC, F0, 43, 44, 48 | pictures or letters that fill the bank, in one piece. No layout moves them |
| D2, D3, E3, 40, 42, 5F | two or three pieces without room between them: only `rot` moves them, 42 and 5F also `r256` |
| `40:FFB0-FFFF` and `40:F000`, `F002` | header and vectors |

## What is not proved

- **Other banks.** Every layout keeps a thing in its bank. So 332 bank bytes in the code are checked by their value alone (`shiftcheck.py`), not by a run. Packed blocks do
  change their bank in an edited build: `python tools/formats/packed/packedtest.py mod` moves 64 of them and looks at the 456 pointers that follow.
- **1,415 addresses** that lead into the pieces no layout moves (the table above).
- **Code that no run reached** ([emulator-runs.md](emulator-runs.md)). Its addresses are found by the rules of the toolkit and the lines in `db`; the numbers in it that could be
  addresses (`raw` in `shift-report.txt`) were read one by one, and they are places in work RAM, counts, limits and numbers of texts.
- **The world map from far above** ran on a moved ROM only with `7E:1466` set by hand to 2. The game itself never shows it ([map.md](map.md)).
- **The story from start to end.** The jobs begin with states made for them, not with a game played up to there.
