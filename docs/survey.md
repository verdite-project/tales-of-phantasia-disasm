# What lies where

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

481,767 bytes of code, 207,026 instructions; 163 tables with 1,807 entries lead to parts of it (`trace.py --check`).

| Bank | Code | Addresses | What |
|---|---|---|---|
| C0 | 44,946 | 268 | `0000` NMI, `0166` IRQ, `0508-283C` sound, title and opening, objects and drawing of the battles, `BF73` start after reset |
| C1 | 61,816 | 1,155 | battle: persons, enemies and what they do, `B556` who is hit, `FDE8` a new effect, 151 kinds of effects (`FE12`) |
| C2 | 55,796 | 1,877 | battle: windows and tests; persons outside the battle, 86 kinds with 10 routines each (`15E8`); menus |
| C3 | 18,013 | 292 | `0000` steps through lists of pictures; figures of the battles; `AE31` on: pictures behind the battles and scenes |
| C4 | 58,254 | 1,002 | `0000-2D70` commands of the map scripts; scenes with pictures and texts |
| C5 | 52,249 | 834 | effects of the battles: tables for windows, colours and shifts, line by line |
| C6 | 60,504 | 892 | maps: loading, persons, moving tiles; `E000` on: behaviour of the persons |
| C7 | 63,612 | 1,128 | figures of the battles; `F4CF` the unpacker |
| C8 | 18,923 | 676 | figures of the battles, letters and windows of the texts |
| C9 | 5,812 | 8 | routines that draw the figures of the battles; `CEF2` colours from bank DA, `D952` and `D967` wait for the picture |
| CA | 41,444 | 300 | figures of the battles, the world map (`7500` on) |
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
| `C1:FE12` | kinds of the effects of a battle, 151 far addresses; the records of the objects are at `7E:2000` |
| `C2:15E8` | kinds of persons outside the battle: 86 records of 10 routines (start, step, ...) |
| `C7:0045` | what a figure of a battle does in each frame: 177 words, by the number at `+1` of its record |
| `C8:023B` | how a figure of a battle is drawn: 175 far addresses in bank C9 and an empty one, used by nine `jml [$0088]` in bank C7 |
| `C0:1D4D` | commands of the effect scripts of the sound |
| `C6:E8CB`, `C6:E8D3` | phases of a person's behaviour |
| `C6:F803-F893` | behaviour: a routine and a number for each entry (four bytes) |
| `$002D`, `$002F`, `$004C` in a record | address of the routine of the next frame, set by constants (`immslot` in `db/seeds.txt`) |
| `$149C`, `$149E` | what the NMI calls once, set through `C4:3DBA` |

One jump stays without a target, and has none: the script command at `C4:0162` divides, pushes a byte (`C4:0190`) and does not take it off before its `rts`.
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
| C2:10FC-15E7 | tiles of small pictures (`1100`), places for persons (`1106`, `1144`) | C2:0D4D, C6:C68D |
| C2:3625-385E | a word and a byte for each number from $12E on | C2:3592 |
| C2:68FE-6B1B | tiles for windows and places in menus | C2:B7C7, C2:48B2, C2:3E9A |
| C2:8A29-8B48 | texts of a menu as `C8:EDF0` writes them, in front their addresses | C2:8931 |
| C2:E8BE-EB04 | the number of a picture for each thing: up to $18F at `E9B1`, from $190 on at `EAF0`. No code names `E8BE-E9B0` | C2:BEC8 |
| C1:6824-6CA0 | pictures and groups of sprites for the marks and cursors of a battle; the pixels of some are at `40:F1C0-FD5F`, seen in bank 00 | C1:1612, C1:5A7D, C1:67A1 |
| C3:0400-206D, 2366, 26F8, 29CF, 2BEA, 30FF-ABE1 | lists of pictures for figures: words with the start of each list, then the steps, read by C3:0000 | C3:0068 ... C3:3099 |
| C3:B1E1-B32F | an address for each picture behind a battle, and blocks of $1A and $24 bytes that are copied as a whole | C3:B186, C3:BBCD |
| C3:E84B-EBFF | the angle for a quotient, and sine curves | C3:E432, C3:E484 |
| C4:2D71-38BC | tables of the commands, then bits (`305E`) and curves | C4:0899, C4:1D78 |
| C4:7D0A-7E17 | places and lengths for the pictures of scenes | C4:7BA6 |
| C4:C959-CF58 | three tables of 128 colours for the lines of the picture (HDMA), four bytes each | C4:C899, C4:C8B1, C4:C8C8 |
| C4:FB3E-FCC3 | places and groups of sprites of a scene | C4:F9E1, C4:FA08 |
| C5:69E9-86CD, F119-FFF3 | pictures out of tiles for effects: width, height, words (`tools/formats/tile_pictures.py`); and lines of brightness (`69FF`). No constant names the 128 bytes at `F74E` | C5:148A*, C5:2B1C, C5:91E0 .loword(data_C5F534)  # ptrarg Y of the call at C5:91E6 |
| C6:283B-2954, 5DB4, 6165, 6D12, C494 | groups of sprites, and places for them | C6:27A1, C6:5DA3, C6:6CFD, C6:C2A4 |
| C7:FD5E-FF9D | sine, 256 steps for a circle, and the first quarter again | C4:7F0B, CA:A492 |
| C8:068E-0CF9, 0E60-8093 | lists of pictures for figures, as in C3 | C8:067B, C8:0D0F |
| C8:9BA1-C73E | records that the menus and the battles read, fields up to `+$21` | C2:278A, C2:86F1, C8:9730 |
| C8:CB09-D236 | codes of letters to tiles | C8:C9E8 |
| C9:0FE5, 120F, 181E, 2261, 290D, 2B7C-BF92, C0AC-CEF1 | lists of pictures for figures, as in C3 | C9:0FA9 ... C9:2B65, C9:C095 |
| CA:A01F-A225 | tiles of the world map | CA:9F5F |
| CA:A671-F24E | outside the battles, for each of 256 kinds of figure: a word with the start of its record (`A693` on), then the records: 6 bytes for the kind, 6 for each picture (`tools/formats/field_figures.py`) | C2:03EC, C4:09F2, C6:016B |

Banks CB to FF and 41 to 5F have no code. CB has the records of the four worlds and the tables behind them (`CB:0000-2FFF`), read from CA and C4;
what lies in the others stands in the tables of [packing.md](formats/packing.md#what-the-banks-hold).

## Ends of the banks

The program was written into the banks up to these places. What follows is the state of an erased chip: in every row the bytes at even
addresses have many bits set and those at odd ones few, or the other way round, changing every 128 bytes.

| From | To | |
|---|---|---|
| C1:FFD7 | C1:FFFF | |
| C2:F2A8 | C2:FFFF | |
| C3:EC00 | C3:FFFF | about; behind the curves |
| C4:FE2C | C4:FFFF | |
| C6:FCD7 | C6:FFFF | |
| C7:FF9E | C7:FFFF | |
| C8:F94F | C8:FFFF | |
| C9:DA44 | C9:DFFF | `C9:E000` is a packed block; behind it, from `F82F`, the same again |
| CA:F24F | CA:FFFF | behind the pictures of the last figure |
| 40:F186 | 40:F1BF | then sprites up to `FD5F` |
| 40:FD60 | 40:FFAF | the header follows |

No code names a byte in these ranges, and no input script and no job of `tools/emu/joblists` reads one. They are `filler` lines in `db/seeds.txt`, so moved and edited
builds take their room there. The exception is `C1:FFD7-FFFF`: the log of the runs has a read of `C1:FFFF`, and no instruction was found that does it. Five more ends hold other left-over
bytes and are read by nothing: `5E:D5C0-FFFF`, `EF:694D-6FFF`, `EF:F004-FFFF`, `FF:A217-DFFF` and `FF:F8B8-FFFF`.

## Code that nothing reaches

99 labels in `db/unreferenced.txt` are whole routines that no jump, table or far address leads to; the search was the code map and every
byte of the ROM as part of a `jsr`, `jmp`, `jsl`, `jml` or a far address. Among them: a viewer for pictures behind an endless loop (`C0:C3FD`: the pad moves the
picture, A ends it) and in front of it a test of the picture with four HDMA tables (`C0:C36B`, `C277`), four tests (`C2:34CC`) that the table in front of them does not use, twelve ways to add to a colour channel (`C6:A192`).
Their register widths are taken from what they do (tier 2 and 3 in `db/seeds.txt` and `seeds.auto.txt`).

## What is not known

- The descriptions of the data above come from the code that reads it, not from edits. "Records" without fields are not decoded yet.
- `python tools/emu/audit.py --inputs FILE` lists the words in data that the game uses as addresses and the database does not name yet. A build with
  moved data is wrong wherever they point.
