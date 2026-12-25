# Texts

The game has three kinds of texts, two fonts and no compression of its own: no dictionary, no words of two letters. What is packed is packed as a block ([packing.md](packing.md)).

| | Where | Files |
|---|---|---|
| texts of the maps | behind the events of each script, in the blocks of `E8:0000` | `assets/script/NN.txt`, inside of the commands that show them ([script.md](../script.md)) |
| texts with a number | bank `$EF`, `EF:7000-F003`: 926 short and 620 long ones | `assets/text/short.txt`, `long.txt` |
| names of the makers | `C0:9F88-A294` in the opening, `C8:CBBF-D236` at the end | `assets/text/opening.txt`, `end.txt` |

```
python tools/formats/text/cli.py extract         ROM -> assets/text/
python tools/formats/text/cli.py verify          both ways, and the comparison with the ROM
python tools/formats/text/cli.py stats           how many texts, by what they are for
python tools/formats/text/cli.py uses            which code shows which number
python tools/formats/text/cli.py errors          wrong files and the messages for them
```

The tool prints Japanese for errors only; the files are UTF-8. Letters are written full width or half width, as they are read: `Ａ` and `A` are the same.

## Letters

**Small font**, 8 x 8 dots, one byte for a letter: the tiles of the packed block 61 in the order of the table `SMALL` in `tools/formats/text/textsmall.py`. Codes `$C0` to `$E8` are a letter with `゛`, `$E9` to `$F2` one with `゜`: two tables
(`C9:D135`, `C9:D15E`) say which letter, and the mark is a tile of its own in the row above. `$FC` is a new line, `$FF` the end.

**Large font**, `F0:0000`, 32 bytes for a letter: 16 x 16 dots, one bit each, all letters equally wide. The PNG belongs to the codec `gfx`. The program draws the outline itself. Letters stand 14 dots apart, so four of them share seven tiles:
the second to fourth are moved 2, 4 and 6 dots to the left (`Text_DrawGlyph`). `C9:D85F` has the large letter for each code of the small font; with it names and items get into the large texts.
Which letter is which picture stands in `tools/formats/text/textletters.py`.

## Texts of the maps

A number in the text is one byte below `$80` or two with bit 7 in the first: seven bits, then the upper eight. A list of offsets stands in front of the texts of a script, and the end is the word `$FFFF`. Letters are glyph + 5; below are the codes:

| Code | In a file | |
|---|---|---|
| 0 | a new string | next line |
| 1 | `{page}` | waits for the button; the lines roll up, and an empty page begins |
| 2, n | `{name n}` | name of member n as the player has given it, 0: of the leader (`7E:07D1`, 8 bytes each) |
| 3, n | `{speed n}` | frames for each letter; 255: as the player has set it |
| 4, n | `{colour n}` | colours of the letters that follow; the next one starts on a whole tile |
| `$4001`, variable | `{number gald}`, `{number v99.w}` | a variable of the scripts, up to eight digits |
| `$4006`, word | `{item 3001}` | the short text with this number |
| | `{glyph n}` | a picture of the font without a letter |

`stats` of the script codec counts 3,201 texts; among them are 2,195 names, 113 items and 26 numbers. A line has room for 16 letters. The program breaks a longer one itself, and takes a letter that must not begin a line (list `4B:A50E`) along into the next.
A page has as many lines as the window, four for `say`; more lines wait for the button by themselves.

## Windows

`Window_Open` (`C8:D237`) makes the window: the object `7E:20A0`, struct `TextWindow`. Its frame and its place come from HDMA tables, channels 3 to 6, so that it opens over the map in a few frames. Kinds: 0 with a frame, 1 plain (`say_low`), 2 letters as sprites without a window (`show_letters`).

| Object | |
|---|---|
| kind 4 | `Window_Grow` (`C8:D55B`): opens or closes, a step in each frame |
| kind 5 | `Window_RunText` (`C8:D94A`): the text of an open window |
| kind 6 | `Window_RunLetters` (`C8:E099`): letters as sprites |

| Cell | |
|---|---|
| `7E:13C4` | `textPos`: place of the next letter; 0: no text runs |
| `7E:13C6`, `7E:13C8` | the person that talks, and where it looked before |
| `7E:13C9` | frames for each letter |
| `7E:146A` | not 0: pages go on by themselves after so many frames |
| `$D7` | `mapTexts`: address of the texts, `7E:1434` their length |

A name or an item in a text is written behind all texts of the script, as a text of its own, and read from there. That is why `$100` bytes have to stay free behind them.

## Texts with a number

Two lists of numbers, with an offset for each text: the short ones have a byte for a letter as above, the long ones a word, glyph + `$10`, with `$0D` for a new line, `$FFFF` for the end, and `$0A` n (`{text n}`) for another long text inside.
Texts can share their bytes: `3005 = 3004` in a file. The number says what a text is for:

| Short | | Shown by |
|---|---|---|
| 1000-1033, 10000-10063 | sound test, names of the songs | `C0:C79E`, `C0:CA07` |
| 2000-2506 | spells and arts, 2000 + number; what an enemy is weak against | `C1:7289`, `C1:CF3C`, `C1:E958`, `C2:DC7C` |
| 3000-3420 | items, 2999 + number; key items, 3400 + number | `C1:741E`, `C2:225A`, `C2:3935`, `C2:8602`, `C6:9482` |
| 5001-5018, 31000-31006, 62004-62014 | titles, family names, first names | `C2:8D6F`, `C2:A892`, `C8:8094` |
| 30000-30177, 60001-60015 | words of menus and battles | bank `$C2`, `C4:8FD6`, `C6:F04E` |
| 31099-31136 | sword arts as they are read | `C2:DC7C` |
| 50000-50173 | enemies, 50000 + number | `C1:D144`, `C1:EA31` |
| 61000-61019 | orders in battle | `C1:1CF2`, `C2:8D6F` |

| Long | | Shown by |
|---|---|---|
| 1-12, 100-136, 200-230 | messages of battles, sword arts, what enemies do | `C1:0B40-7950`, `C1:CFA4`, `C7:050D-E470` |
| 3000-3420 | what an item is | `C2:C89D`, `C2:E7AF`, `C2:BF27` |
| 3500-3565, 4000-4036 | what a spell or a sword art does | `C2:DC7C` |
| 30000-30102 | headings and messages of menus, shops, chests, the end | bank `$C2`, `C4:8DE5`, `C6:8CC2`, `C6:97A1`, `C6:E9AF` |
| 60000-60046 | parts for `{text n}` | `Text_DrawNextWord` |

`tools/formats/text/sections.txt` has the full list. `uses` finds 221 numbers as constants of the code or in the 15 lists of menu words; each lies in one of the sections. The others are reckoned from the number of an item, a spell or an enemy. No code shows 34997-34999 and 60003.
Names of places are not texts of this kind: they are in the scripts, as `caption`.

## Names of the makers

The opening has a list of addresses in the order of showing, and for each a line for the work and one for the name: only `A-Z a-z -`, drawn as sprites by `C0:9DD4`. The end has pages of two lines and a roll, drawn by the module `text` (`C8:C73F`) with letters of their own width, two bytes for each at `C8:CB09`.

## Limits

- Bank `$EF`: texts with a number end at `EF:F003`; behind them are 4,092 bytes that nothing reads, and 1,715 in front of `EF:7000`. The build gives both to longer texts. The addresses follow, also those in the code.
- A new number is a new line in the file; it costs four bytes more. Nothing shows it until a script does (`{item n}`) or new code.
- A list of numbers ends with 0, so there is no text 0. The menus put words side by side: one that is longer than its neighbour is far away, is drawn over. About eight letters are safe. The build refuses a line of more than 32 letters (36 for the long texts) and warns of a text that is longer than every other of its section was; whether it fits its window it cannot know.
- The names of the opening keep their size of 781 bytes all together. Tables in the banks `$C3`, `$C8` and `$C9` point behind them into bank `$C0`, and until these are known nothing there may move.
- Names of the end: until bank `$C8` is full (`C8:F94F-FFFF` is free).
