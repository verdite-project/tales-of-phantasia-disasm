# What lies where

How the program runs, from power-on to the frame: [engine.md](engine.md).

The cartridge has 6 MB. Banks `$C0-$FF` are its first 4 MB, banks `$40-$5F` the other 2 MB; the upper half of each bank is also seen in `$80-$BF` and
`$00-$1F`. The program does not use these second views: all of its code runs in `$C0-$CA`, but for `40:F000-F185`, which runs in bank 00
because reset and the vectors lead there.

| Question | Command |
|---|---|
| How many bytes of a bank are code, addresses, rebuilt files, free, not decoded? | `python tools/game/banks.py` |
| What lies between the code of a bank, and who names it? | `python tools/game/banks.py C3` |
| Who reads a place? | `python tools/show.py C8:023B` |
| How much code is found, is anything left that looks like code? | `python tools/dis/trace.py --check`, `python tools/dis/dispatch.py --untraced` |
| Does the game run code that the map does not have? | `python tools/emu/audit.py --inputs inputs/power_on.inp` |

Packed blocks and what is in them bank by bank: [formats/packing.md](formats/packing.md). Songs, effects and samples: [formats/sound.md](formats/sound.md).

- [Code](#code)
- [How the code finds its way](#how-the-code-finds-its-way)
- [Data between the code](#data-between-the-code)
- [Ends of the banks](#ends-of-the-banks)
- [Code that nothing reaches](#code-that-nothing-reaches)
- [What is not known](#what-is-not-known)

## Code

481,813 bytes of code, 207,049 instructions; 163 tables with 1,807 entries lead to parts of it (`trace.py --check`).

| Bank | Code | Addresses | What |
|---|---|---|---|
| C0 | 44,922 | 392 | `0000` NMI, `0166` IRQ, which is the clock of the game, `0508-283C` sound, members of the party in battles, `7915` title and opening, `A309-B0F9` shapes in the windows, `BF73` start after reset, saves |
| C1 | 61,816 | 1,247 | battle: persons, enemies and what they do, `B556` who is hit, `FD44` the objects of maps and scenes, `FDE8` a new one, their 151 kinds (`FE12`) |
| C2 | 55,796 | 1,877 | `0000-1105` list of the sprites, pictures of objects; menus, 86 states with 10 routines each (`15E8`) |
| C3 | 18,013 | 292 | `0000` steps through lists of pictures; figures of the battles; `ABE2` on: beginning and end of a battle, the 45 backgrounds ([backdrop.md](backdrop.md)); `E3A7` on: angles, products, divisions, chance |
| C4 | 58,254 | 1,002 | `0000-3DB9` commands of the map scripts; `3DBA` on: the 142 scenes in code (`9A4D`) |
| C5 | 52,249 | 1,152 | effects of the battles: tables for windows, colours and shifts, line by line |
| C6 | 60,536 | 892 | maps: loading, persons, moving tiles; `E000` on: behaviour of the persons |
| C7 | 63,612 | 1,128 | figures of the battles; `F4CF` the unpacker; `F724` the loop of the game, pad, fades |
| C8 | 18,923 | 676 | figures of the battles, letters and windows of the texts, `EFEA` on: shapes in the windows for maps |
| C9 | 5,858 | 8 | which picture a figure of a battle shows; `CEF2` colours from bank DA, `D952` and `D967` wait for the picture |
| CA | 41,444 | 300 | enemies and missiles of the battles, the world map (`7500` on) |
| 40 | 390 | 0 | `F000` reset, `F002` the handler of the other interrupts, `F0F0` upload of the sound program |

`C0:F000-FFFF` is a copy of `40:F000-FFFF` except for the checksum. Nothing calls it or runs in it, and no name points into it; over all the
jobs four pieces of 8 to 10 bytes are read (`C0:F404`, `FD04`, `FF04`, `FF24`), so it is no `filler`.

**`BRK`, `COP`, `STP`, `WAI`, `WDM`** do not stand in the code found. `BRK` and `COP` would lead to `40:F002`, which switches the picture off and
stays in an endless loop. So `[trace] trap` in `game.toml` is empty: a place where the trace meets one of them is a fault of the map.

## How the code finds its way

The habit of this program is a call through a cell: `lda table,x : sta $88 : per next-1 : jmp ($0088)`, or with three bytes for each entry and
`jml [$0088]`. The routine returns to the instruction behind the jump. `db/seeds.txt` has a `codetable` line for each table, with the place that limits the index.

| Place | What |
|---|---|
| `C4:2E5E` | commands of the map scripts, 256 words; the script is at `7E:BFA0` |
| `C1:FE12` | kinds of the objects of maps and scenes, 151 far addresses, called from the loop of a map (`C7:F77D`, `C7:F7EE`); the records are at `7E:2000` ([actor.md](actor.md)) |
| `C4:9A4D` | the scenes in code, 142 words |
| `C2:15E8` | states of the menu: 86 records of 10 routines, one for each button ([menu.md](menu.md)) |
| `C7:0045` | what a figure of a battle does in each frame: 177 words, by the number at `+1` of its record |
| `C8:023B` | how a figure of a battle is drawn: 175 far addresses in bank C9 and an empty one, used by nine `jml [$0088]` in bank C7 |
| `C0:1D4D` | commands of the effect scripts of the sound |
| `C6:6165` | the 97 behaviours of persons and things, two routines each |
| `C6:E8CB-E8FA` | steps of a person by direction and by state, six tables of four |
| `C6:F803-F893` | behaviour: a routine and a number for each entry (four bytes) |
| `$002D`, `$002F`, `$004C` in a record | address of the routine of the next frame, set by constants (`immslot` in `db/seeds.txt`) |
| `$149C`, `$149E` | two routines in bank C4 that are called when the map comes back after a fight, set through `C4:3DBA` |

One jump stays without a target, and has none: the script command at `C4:0162` divides, pushes a byte (`C4:0181`) and does not take it off before its `rts`.
A script that used it would crash; no run so far has met one.

## Data between the code

Every stretch from 250 bytes. "Read at" is the code that names it, or, with `*`, that was seen to read it in a run (`run.py --trace` from power-on to
the first control) through an address taken from other data.

| Range | What | Read at |
|---|---|---|
| C0:283D-458D | tables, lists and records of the sound | [sound.md](formats/sound.md) |
| C0:95A5-98D6 | the opening: pairs of a word and an address in bank C0 | C0:94B7 |
| C0:9F02-A308 | the opening: brightness by lines (`9F02`), addresses of the lines of text (`9F88`) and these, letters to tiles (`A295`) | C0:9DAD, C0:98EC, C0:9E26 |
| C0:B0FA-BF72 | rectangles for hits in battles, four words each | C1:B5C3*, C1:B69A* |
| C0:DA21-DBC7 | words, steps of a movement | C0:DCE4, C0:DE56 |
| C0:E8F1-F019 | the first six bytes of a saved game, by which the program knows that there is one; then records with addresses of work RAM | C0:E570, C0:E89A |
| C1:6824-6CA0 | battle: records with places; two tables of addresses for them at `6A0C`, `6A36` | C1:5A7D, C1:67A1 |
| C1:7AE5-7C41 | battle: a byte for each of 19 persons and enemies (`$08EC`), then other small tables | C1:761F, C1:7719, C2:E19F |
| C1:DEBD-E05E | battle: words, then lists that lie at these distances; the number is `+$1C3C` of a person | C1:DDFA |
| C2:10FC-15E7 | tiles of the shadows (`1100`), animations of the persons (`1106`, `1144`) | C2:0D4D, C6:C68D |
| C2:3625-385E | a word and a byte for each number from $12E on | C2:3592 |
| C2:68FE-6B1B | tiles for windows and places in menus | C2:B7C7, C2:48B2, C2:3E9A |
| C2:8A29-8B48 | texts of a menu as `C8:EDF0` writes them, in front their addresses | C2:8931 |
| C2:E8BE-EB04 | the number of a picture for each thing: up to $18F at `E9B1`, from $190 on at `EAF0`. No code names `E8BE-E9B0` | C2:BEC8 |
| C1:6824-6CA0 | pictures and groups of sprites for the marks and cursors of a battle; the pixels of some are at `40:F1C0-FD5F`, seen in bank 00 | C1:1612, C1:5A7D, C1:67A1 |
| C3:0400-206D, 2366, 26F8, 29CF, 2BEA, 30FF-ABE1 | lists of pictures for figures: words with the start of each list, then the steps, read by C3:0000 | C3:0068 ... C3:3099 |
| C3:B1E1-B32F | an address for each background of a battle, and tables for the rows of the third layer | C3:B186, C3:BBCD |
| C3:E84B-EB78 | tangents (`E881`), cosine and sine for 36 and for 144 directions. Nothing reads `E84B-E880` | C3:E432, C3:E484 |
| C4:2D71-38BC | tables of the commands, then bits (`305E`) and curves | C4:0899, C4:1D78 |
| C4:7D0A-7E17 | places and lengths for the pictures of scenes | C4:7BA6 |
| C4:C959-CF58 | three tables of 128 colours for the lines of the picture (HDMA), four bytes each | C4:C899, C4:C8B1, C4:C8C8 |
| C4:FB3E-FCC3 | places and groups of sprites of a scene | C4:F9E1, C4:FA08 |
| C5:69E9-86CD, F11A-FFF3 | pictures out of tiles for spells ([formats/effect.md](formats/effect.md)), in front of them tables for HDMA | C5:13F2, C5:146F, C5:1552, C5:2B1C |
| C6:283B-2954, 5DB4, 6D12 | ways and groups of sprites of the behaviours ([formats/actor.md](formats/actor.md)) | C6:27A1, C6:5DA3, C6:6CFD |
| C6:C494 | the routine that draws a member in flight, by the kind of the member | CA:84F5, C2:742D, C4:8B93 |
| C7:FD5E-FF9D | sine, 128 steps for a circle and half a circle more; from `FEDE` on the same with 64 steps, which nothing reads | C4:7F0B, CA:A492 |
| C8:068E-0CF9, 0E60-8093 | lists of pictures for sparks and for missiles, as in C3 | C8:067B, C8:0D0F |
| C8:9BA1-C73E | records that the menus and the battles read, fields up to `+$21` | C2:278A, C2:86F1, C8:9730 |
| C8:CB09-D236 | codes of letters to tiles | C8:C9E8 |
| C9:0FE5, 120F, 181E, 2261, 290D, 2B7C-BF92, C0AC-CEF1 | lists of pictures for figures, as in C3 | C9:0FA9 ... C9:2B65, C9:C095 |
| CA:A01F-A225 | sprites of the small map and of the compass | CA:9F5F, CA:9DE2, CA:9D2C |
| CA:A671-A692 | tables of windows for HDMA | CA:7A59, CA:7EAA, C4:6E2E |
| CA:A693-F24E | the pictures of persons and things: a word for each of 256, then a head of 6 bytes and 6 bytes for each pose | C2:03EC, C4:09F2, C6:016B |

Banks CB to FF and 41 to 5F have no code. CB has the records of the four worlds and the tables behind them (`CB:0000-2FFF`), read from CA and C4;
what lies in the others stands in the tables of [packing.md](formats/packing.md#what-the-banks-hold).

## Ends of the banks

The program was written into the banks up to these places. What follows is the state of an erased chip: in every row the bytes at even
addresses have many bits set and those at odd ones few, or the other way round, changing every 128 bytes.

| From | To | |
|---|---|---|
| C1:FFD7 | C1:FFFF | |
| C2:F2A8 | C2:FFFF | |
| C3:EB79 | C3:FFFF | behind the curves; a spell reads the first four bytes by mistake ([engine.md](engine.md#faults-of-the-original)) |
| C4:FE2C | C4:FFFF | |
| C6:FCD7 | C6:FFFF | |
| C7:FF9E | C7:FFFF | |
| C8:F94F | C8:FFFF | |
| C9:DA44 | C9:DFFF | `C9:E000` is a packed block; behind it, from `F82F`, the same again |
| CA:F24F | CA:FFFF | behind the last pose |
| 40:F186 | 40:F1BF | then sprites up to `FD5F` |
| 40:FD60 | 40:FFAF | the header follows |

No code names a byte in these ranges, and no input script and no job of `tools/emu/joblists` reads one. They are `filler` lines in `db/seeds.txt`, so moved and edited
builds take their room there. The exception is `C1:FFD7-FFFF`: the log of the runs has a read of `C1:FFFF`, and no instruction was found that does it. Five more ends hold other left-over
bytes and are read by nothing: `5E:D5C0-FFFF`, `EF:694D-6FFF`, `EF:F004-FFFF`, `FF:A217-DFFF` and `FF:F8B8-FFFF`.

## Code that nothing reaches

97 labels in `db/unreferenced.txt` are whole routines that no jump, table or far address leads to; the search was the code map and every
byte of the ROM as part of a `jsr`, `jmp`, `jsl`, `jml` or a far address. Among them: a viewer for pictures behind an endless loop (`C0:C3FD`: the pad moves the
picture, A ends it) and in front of it a test of the picture with four HDMA tables (`C0:C36B`, `C277`), four tests (`C2:34CC`) that the table in front of them does not use, twelve that move a layer by 32 (`C6:A192`).
Their register widths are taken from what they do (tier 2 and 3 in `db/seeds.txt` and `seeds.auto.txt`).

## What is not known

- The descriptions of the data above come from the code that reads it, not from edits. "Records" without fields are not decoded yet.
- `python tools/emu/audit.py --inputs FILE` lists the words in data that the game uses as addresses and the database does not name yet. A build with
  moved data is wrong wherever they point.
