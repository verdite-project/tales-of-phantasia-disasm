# The packing

The game has one general unpacker, `Packing_Unpack` (`C7:F4CF`), and four small ones for a special kind of data. 1,186 blocks are packed for the
general one: 2,432,698 bytes, 4,450,163 unpacked. There is no text dictionary: the code that reads texts (scripts in `7E:BFA0`, lists at
`EF:7000`) reads codes of characters.

```
python tools/formats/packing.py verify            unpack and pack all blocks, compare with the ROM
python tools/formats/packing.py list              number, address, sizes, kind, name and loader of each block; the totals above
python tools/formats/packing.py unpack ADDRESS FILE
python tools/formats/packing_forms.py verify      the same proof for the other four forms
python tools/formats/packing_emu.py all           the game's own unpacker on all blocks, to 7F and to 7E, compared with packing.py
python tools/formats/packing_emu.py play --list   the same for the blocks, tile words and layouts that a recorded play loads
python tools/formats/packed_list.py banks         what is packed in each bank, and what is left
python tools/formats/packed_list.py search        is there a block that the list does not have?
python tools/formats/map_directory.py             the parts of the directory of the maps
python tools/formats/packed/cli.py verify         the files of the codec
```

## The blocks

A block has a head of nine bytes, and lies in one bank.

| Offset | |
|---|---|
| 0 | kind: `$81` copies, `$83` copies and runs, `$80` stored |
| 1-4 | packed length, without the head |
| 5-8 | unpacked length |

The unpacker reads the lower two bytes of each length; the others are 0. For `$81` and `$83` it goes by the packed length only, for a stored
block by the unpacked one. Any other kind would count as stored.

`$81` and `$83`: a byte of flags, bit 0 first, for the next eight items.

| Flag | Bytes | |
|---|---|---|
| 1 | `v` | the byte `v` |
| 0 | `dddddddd nnnndddd` | copy `n` + 3 bytes from `d` bytes back; the second byte has the upper four bits of `d` (1-4095). In `$83` n is at most 14 |
| 0, only `$83` | `v`, `1111nnnn`, n not 0 | `n` + 3 times the byte `v` (4-18) |
| 0, only `$83` | `m`, `11110000`, `v` | `m` + 19 times the byte `v` (19-274) |

A copy goes upwards byte by byte, so it may reach into what it writes.

### How the original packs

`pack()` in `tools/formats/packing.py` gives the bytes of the ROM for 1,181 of the 1,186 blocks by these rules:

- It is the public LZSS program of H. Okumura (`LZSS.C`, 1989; [sources](../sources.md)) with a ring of 4,096 bytes and its binary trees: at every
  place the longest copy, of several the one its tree meets first. No looking ahead.
- The packer read one byte too many, the end mark `$FF`. In 150 of the 2,372 runs of `packing_emu.py all` this byte also comes out behind the end.
- Of `$81` and `$83` the shorter one is taken, `$83` when both are equal; the block is stored when packing gains nothing.

Five blocks differ: `EC:8F88`, `56:E87F`, `5A:57DE` and `5B:A8B1` in one copy, which the original takes from another place, and `5B:F342`, which has
kind `$81` though `$83` is shorter. They keep the bytes of the ROM as long as their contents do not change.

`pack_tight()` finds the shortest form. Only changed games use it.

## The other forms

All of them are applied to what `Packing_Unpack` left in RAM, except for the rows of the world maps, which lie in the ROM.

**Tile words** (`Packing_UnpackTileWords`, `C9:D974`): entries of tile maps, 121 blocks of metatiles. The layout:
a word, the length unpacked in bytes; two bits, highest first, for each group of four words; the low bytes; the high bytes.

| Bits | Low bytes of the four words |
|---|---|
| 11 | four bytes |
| 10 | `n m` for `n, n+1, m, m+1` |
| 01 | `n` for all four |
| 00 | `n` for `n, n+1, n+16, n+17`: a square of 16 x 16 pixels |

The high bytes are pairs, a value and the number of words that have it. The original packer compares the bytes with signs: `$7F, $80` do not
count as consecutive, `$FF, $00` do.

**Layouts** (`Map_LoadLayout`, `C6:7836`): a layout of a map has one or more layers. As the game uses it, a layer has a head of four words, `width * 256`,
`height * 256`, 0, 0, and then `width * height` numbers of metatiles, row by row. A layout that begins with another byte than 0 is cut into squares: a byte `$22` or `$44`
(2 x 2 or 4 x 4 metatiles), the width, the height, and the squares row by row; `$FF` ends the layout. 19 of 492 are packed so.

**The difference** (`Packing_UnpackDifference`, `C7:F6D4`), used once: block `E0:8062` holds what to change in block `DE:C23C`. A byte 0: the end. 1-127: so
many new bytes follow. 128-255: `n` - 126 bytes stay.

**Rows of the world maps** (`World_UnpackRow`, `CA:9BAC`; `World_UnpackRowWords`, `CA:9BE2`): 256 rows of 128 words. In front a word for each row,
its distance from the end of these words; `$FFFF`: the row is the same as in the map at `ED:0000`. A row is a chain of bytes: bit 7 clear, a word
that comes `n` + 1 times; bit 7 set, `n` + 1 words.

## Who loads which block

A loader has the address of a block as constants (146 blocks, `ptrarg` in `db/modules/packing/trace.txt`) or takes it from one of these tables:

| Table | Entries | Used by |
|---|---|---|
| `C0:2ABE` | 5 bytes: address and a word; 80 blocks of samples, numbers 1-80 | `C0:1FF9`, to `7F:D100` |
| `C1:EB3E` `Packing_NumberedBlocks` | 3 bytes; numbers 1-86, 0 for none | `Packing_GetNumberedBlock`, called at `C1:CE0D` and `C1:E7DF`, to `7F:8000` |
| `C2:8D57` | 3 bytes, 8 blocks | `C2:8CAB`, to `7F:D100` and VRAM |
| `C6:6BEF` | 3 bytes, 12 blocks | `C6:6BB7`, the same |
| `E8:0000` `Map_ScriptBlocks` | 6 bytes, 50 scripts: events, texts | `Map_LoadScript`, to `7E:BFA0`, the texts behind the events |
| `CB:0000` `World_Records` | 24 bytes, 4 worlds | `CA:7545`, `CA:7EE6` |
| the directory of the maps | 544 maps | `C6:7089`, `C6:7C0A`, `C6:8052` |

A record of a world: +0 number of the script, +2 tiles (to `7F:0000`, then the high bytes of VRAM), +5 metatiles `EF:1800`, not packed, +8 colours in bank
`$42`, not packed, +`$B` rows, +`$E` a block for `7E:E000`, +`$11` attributes (to `7F:8200`), +`$14` width, +`$16` height. All four use the same tiles, block and attributes.
`CA:79B4` loads `EE:2123` when `$1466` is 2, else `EC:D000`.

### The directory of the maps

The block `EF:3800` is unpacked to `7F:0000` each time a map is loaded; `Map_LoadRecord` copies 256 bytes from the start of the record of map `$1380` to
`7E:6180`. Word 0: where the records start (`$442`); words 1-544: the distance of the record of each map from there. 543 records follow one another
without gaps up to `$B358`, except for 12 bytes at `$1627`; two maps have the same one.

| Part of a record | |
|---|---|
| word | number of the script |
| 3 bytes | block of attributes, to `7F:8200` |
| 7 x 3 | palettes of 32 bytes in banks `$42` and `$DA`, not packed |
| 3 | block of tiles, to VRAM `$0000` |
| 3 | block of further tiles, to VRAM `$2000` |
| 3 | block of the layout, to `7F:0000` |
| 3, 3 | blocks of metatiles, as tile words: to `7F:8300` and `7F:8B00` |
| 3 | `$E0` bytes of colours in bank `$42`, not packed |
| 2, 17 | values for `$1429`-`$142A`, `$1322`-`$1328`, `$139B` (flags), `$139D` (flags), `$13CC`, `$1438`, `$143B`, `$1439` |
| 2 | with `$139D` & `$2000` |
| 4 x (3 + 7) | with `$139B` & `$4000`: tiles that move, to `7F:9B00` + `$C00` * n; only 3 bytes when there are none |
| 4 each | with `$139B` & 6, & `$18`, & `$60` |
| third layer | with `$139B` & 1: a word, a word with `$139D` & `$1000`, block of a layout with `$139D` & `$100`, block of tiles, block of metatiles (to `7F:9300`), 4 bytes |

The build has the directory as source (`db/modules.txt`, `image=mapdirectory`; an `overlay` of the toolkit at the fictitious address
`60:0000`), so its 2,227 pointers follow the blocks, and packs it again.

### The groups of enemies

The block `C9:E000` is written as source in the same way (`image=battlegroups`, address `61:0000`), for it has 1,116 addresses of colours in bank `$DA`.
`C8:0002` unpacks it to `7F:C000` at the start of a battle. Its first 372 words are the offsets of the records, chosen by `$03C0`. A record has 7 bytes for each
enemy (kind, a byte, x, y, a byte), a byte 0, one more byte, and the addresses of three sets of colours. `python tools/formats/battle_groups.py` reads it.

### Is the list complete?

- 186 chains of blocks follow one another without a gap; the archive of the maps, `4C:0000-5E:D5BF`, is full but for a few bytes at the ends of the banks.
- `packed_list.py search` tries every byte outside the blocks as the head of one: no block of kind `$81` or `$83` is left. 21 places have a byte `$80` and
  two equal lengths; all of them lie in graphics that are not packed.
- **No table, record or constant names** `56:FEEA` (277 bytes) and `5B:E027` (206 bytes). Both unpack without fault and lie between blocks of maps.
- Three places hold pieces of older versions of blocks, without a head: `4B:C000-FFFF`, `56:F676-FEE9`, `5E:D5C0-FFFF`. `search` shows for each a piece of
  more than 1,000 bytes that stands in a block as well.
- All writers to `WMDATA` and all `mvn` in banks `$C0`-`$CA` and `40:F000` were read, also in code that is not traced. Apart from the forms above they fill tables for
  windows, copy names and colours, or make letters: `C8:E6C0`, `C8:E999` and `C9:D4CB` add a border or a second column to the letters of the font in bank `$F0`.

## What the banks hold

`python tools/formats/packed_list.py banks` prints the exact ranges. "Tiles" here means 4 bpp tiles as they are; it was seen from pictures, and who loads
them is not known where the table does not say so. "Noise" is what an empty chip gives: about 13 KB in bank `$F0` alone, no structure but a change every 128 bytes.

| Banks | |
|---|---|
| `C0`-`C2`, `C4`-`C8` | code and tables, not yet parted; noise from `C2:F200`, `C8:F900`. `C0:2AB9` table of sounds, `C1:EB3E` and `C2:8D57` and `C6:6BEF` tables of blocks |
| `C3` | code of the scenes of the fights from `C3:AE31` on; before it records of 8 bytes with addresses of tiles in `CB`-`E0`, `FF` and `40`-`4B`; noise from `C3:EC00` |
| `C9` | code and tables; `C9:DA44-DFFF` noise, `C9:E000` the groups of enemies; noise from `F82F` |
| `CA` | code, among it the world map; noise from `CA:F200` |
| `CB` | `CB:0000` worlds, tables up to `2FFF`; tiles from `3000` |
| `CC` | tiles |
| `CD`-`D7` | blocks with the backgrounds of the fights (32,768 bytes each, loaded from `C3`) and further scenes; tiles between them |
| `D8`-`E0` | blocks with effects, title (`D6:0000`, `D7:3E25`, `DB:A0E0`, `E0:A9B5`, `FF:82DD`, loaded from `C0:7A00`-`C0:7C22`) and scenes; tiles between them; palettes in `DA` |
| `E1`-`E7`, `F1`-`F7` | samples (BRR), not packed. `E2:FF9F`, `F6:FF33` blocks of samples; `F3:BA66` the program of the sound CPU |
| `E8`-`EC` | `E8:0000` table, then the blocks of the 50 scripts up to `EC:C030`; `EC:C031-CFFF` noise; `EC:D000` block of a world map, `EC:FA50`, `EC:FF99` |
| `ED` | rows of the second, the fourth and the first world (`0000`, `9811`, `E781`), tiles of the world map (`C006`), two small blocks |
| `EE` | rows of the third world (`0000`), block of a world map (`2123`), tiles in blocks and as they are |
| `EF` | tiles, `EF:1800` metatiles of the world map, small blocks, `EF:3800` directory of the maps, `EF:370C` attributes of the world map, `EF:7000`-`EFFF` texts and names; noise at `694D-6FFF` and from `F000` |
| `F0` | font, 1 bpp, up to `CBFF`; then noise |
| `F8`-`FF` | blocks of samples and samples as they are, alternating; `FF:4EA0`-`FF:A136` tiles and small blocks; `FF:A137-DFFF` noise; `FF:E000` block that `C8:0015` loads together with `C9:E000`, records of numbers; noise from `F8B8` |
| `40` | block `0000`-`A6F6` (a picture, `C4:BEAE`), tiles, code and tiles from `F000` |
| `41` | a picture (`C4:905B`), sprites |
| `42` | colours up to `6FFF`, tiles |
| `43`, `44`, `48` | tiles of sprites |
| `45`-`47`, `49`-`4B` | tiles of sprites, blocks with portraits, pictures and tile maps for scenes; `4B:C000-FFFF` a leftover |
| `4C`-`5E` | the archive of the maps, blocks only, up to `5E:D5BF`; then a leftover |
| `5F` | tiles up to `6CFF`; two backgrounds of fights |

## The files

`assets/packed/NNNN.bin` has the unpacked bytes of block NNNN, counted in the order of the ROM. `directory.bin` is the directory of the maps, with
the addresses of the original; the build translates them. It must keep its size. `world_XXXXXX.bin` is a world map, 256 rows of 128 words.

What is inside the blocks is left to other codecs: they hand them over through the hook `packed_blocks` ([README.md](README.md)).

## Changed blocks in a build

The banks have no free space. When a changed block becomes longer, the codec packs it as short as possible, then the blocks of the same
chain behind and in front of it, until the chain has its old length, then the other blocks of the bank. The linker moves what lies between them,
and all addresses follow, also those in the directory of the maps. `python tools/formats/packing.py tight` prints
what each bank can gain: in the archive of the maps 350 to 1,500 bytes, in many others 200 to 800. When it is not enough the build stops and says how many bytes are missing.

When a changed directory or one of a moved ROM packs to more than its place holds, it is packed as short as possible too.

`python tools/formats/packed/packedtest.py mod` changes four blocks, builds that game and reads it: every block must unpack to its file at its new
address, and every pointer in the directory of the maps must lead to the block it led to before.
