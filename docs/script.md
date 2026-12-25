# Event scripts

Everything that happens on a map outside of the battles is told by scripts: who stands where, what they say, doors, chests, scenes, songs. Bank `$C4`
has the interpreter (`C4:0000-2D70`, module `script`), blocks in the banks `$E8` to `$EC` have the scripts, each with the texts that it shows. The
commands: [formats/script-commands.md](formats/script-commands.md). Texts, letters and windows: [formats/text.md](formats/text.md).

```
python tools/formats/script/cli.py extract               ROM -> assets/script/
python tools/formats/script/cli.py verify                both ways, and the comparison with the ROM
python tools/formats/script/cli.py stats                 how many scripts, commands, texts; which commands are never used
python tools/formats/script/cli.py room                  how much longer the scripts can get
python tools/formats/script/cli.py flags 41 42           which script sets, clears and tests a flag; without a number all
python tools/formats/script/cli.py uses battle go_map    where commands stand
python tools/formats/script/cli.py handlers              the table of the commands against the code of their handlers
python tools/formats/script/scripttest.py errors         wrong files and the messages for them
python tools/formats/script/scripttest.py longer DIR     a copy of assets/ with a longer script and longer texts
python tools/formats/script/scripttest.py mod            builds such a copy and reads the new ROM back
python tools/formats/script/scripttest.py play           a new scene in the village of the beginning, played beside the original (after `mod`)
python tools/build.py --build-dir build/x --mod --assets DIR          a ROM from changed files
```

`stats` counts 50 scripts for 548 maps, with 939 events of persons and 1,821 of zones, 38,733 commands and 3,201 texts in 9,056 lines. 88 of the 90
commands are used.

## How to change a scene

1. `cp -r assets build/my-files` (with its hidden files; `make` has written `assets/`). Keep the copy below `build/`, which git ignores: it is the content of the game.
2. Find the script. A file `build/my-files/script/NN.txt` says in its first line which maps it belongs to. Search for the Japanese line that the game shows.
3. Change it, then `python tools/build.py --build-dir build/mine --mod --assets build/my-files`. A mistake is reported with file, line and reason.

A person who talks, asks and remembers the answer. The first line goes to the other `on` lines at the top, the rest to the end of the file, and the person has to stand on the map: a row `130, 288, 240, down, 10, 0, 2` below a `create_person:` that `main` runs (number, x, y, direction, figure, move, speed; here for the village of map 4, script 1).

```
on person 130 guard

guard:
    test_flag 500 -> r1
    if r1 == 0 else again
    say_open
        "A FIRST LINE"
        "AND A SECOND ONE"
    wait_text
    choose 130, 0
    if result == 0 else no
    set_flag 500
    gald += 50
    say
        "GALD {number gald}"
    wait_window
    end

no:
    close_window
    end

again:
    say
        "YOU HAVE {item 3001}{page}"
        "A SECOND PAGE"
    wait_window
    end
```

- `on person N label` and `on zone N label` stand at the top: the event that starts when the player talks to person N, or steps on a tile of zone N.
  `main:` is what runs when the map is entered.
- A command stands with its values on a line. A label belongs to its file. What follows a `#` is a comment; the names of items there are only for the reader.
- Behind `say`, `say_open`, `say_low`, `caption` and `show_letters` follow strings, one for each line of the window: 16 letters, a longer one is broken without regard to words (`caption`: one line of 15). `{page}` ends a string: the player presses a
  button, and a new page begins. The other codes: [formats/text.md](formats/text.md#texts-of-the-maps).
- `say` does not wait for the text: the script goes on while it runs. `wait_window` waits until the player has closed it. For `choose` the window has to stay: `say_open`, then `wait_text`.
- A command followed by `:` takes several rows, one below the other: `set_person:` with the lines `33, 23, 1` and `34, 23, 1`. That saves a byte for each command and
  runs in one frame. Commands that wait, jump or show a text cannot have rows.
- A scene in which the player shall not walk stands between `begin_scene` and `end_scene`.
- An event has to come to an `end`, `return` or `goto`; the last command of a file has to be one of them.

### Values and variables

A value is a number, a variable, or for some commands a name (`up`, `right`, `down`, `left`). Numbers can be written `$1F`.

| | |
|---|---|
| `v0` to `v255` | 256 bytes at `7E:9D4B`, the same for all maps. `v0` to `v95` are saved with the game: the scripts keep 56 variables of one to three bytes there, up to `v87`. `v96` on are not saved and nobody clears them: for use within an event, set them first. `v96` is one byte, `v96.w` two, `v96.l` three, so `v96.w` is also `v97` |
| `r1` to `r4` | words; the game uses them for what a command has answered: `test_flag 5 -> r1` |
| `result` | what the last command with an answer has said |
| `gald`, `map`, `battleGround`, `stepsToBattle`, `mapSong`, `worldHeight` ... | cells of the game: the table `C4:2DEF`, names in `tools/formats/script/scriptlang.py` |

`v96 = v111.w - 1`, `v96 += 2`, `v96++` give a value; `* / | &` and brackets work as well. `if v96 == 3 and v97 >= 2 else L5` goes on in the next line if the
conditions hold and to the label if not. One `if` takes several `and` or several `or`, not both: the game never looks at what stands behind the first change (played: `a and b or c` is `a and b`), so the tool refuses it; use a second `if`. There are no brackets in conditions. `if v97 else L5` asks if it is not 0. Values are compared without a sign.

### Persons

A person has a number, which the scripts of a map give: `create_person 130, 336, 128, up, 147, 0, 2`. Places of persons are in dots, 16 to a tile, places in
`zone`, `set_tile`, `place_chest` and `go_map` in tiles. Number 0 is always the leader. `set_person` writes a cell of the object of a person;
the cells are the struct `MapObject` of the module `map`.

## Flags

| Command | Flags | Where |
|---|---|---|
| `set_flag`, `clear_flag`, `test_flag` | 0-511, the story | `7E:14C3`, 64 bytes |
| `place_chest`, `test_chest` | 0-1022, chests that are open; 1023 is a chest without a flag | `7E:1513`, 128 bytes |
| `change_map`, `test_change` | 0-127, changes of maps that are kept; from 256 on others that are not | `7E:1503`; `7E:1597` |
| `give_item`, `count_item` with items from 400 on | key items | `7E:1593` |

A flag is one bit, the lowest of a byte first. All of them are 0 when the game starts and are saved with it, but not those from 256 on of `change_map`. A flag has no meaning of its own: it means what the scripts make of it. Only the three
commands of the scripts touch those of the story; `python tools/formats/script/cli.py flags` lists for each in which scripts it is set, cleared and tested:

- 344 of 512 are used; six places take the number out of a variable. 168 are free for new scenes; 511 is one of them.
- Tested, but never set or cleared by a number: 122-123, 134, 207-210, 213-214. Set, but never tested: 136, 161, 163, 179.

`names.txt` in `assets/script/` gives names to flags, chests, changes and persons: with the line `flag 500 = guard_paid` a script can say `set_flag guard_paid`. `extract` writes the
names of `tools/formats/script/names.txt` into all scripts: 187 flags whose meaning the scripts show plainly. The others stay numbers.

## Which script runs when

- The record of a map ([map.md](map.md)) has the number of its script; 50 scripts serve 548 maps, so many begin with `if map == 14 else ...`. All world maps have scripts together.
- `Map_LoadScript` (`C6:79C1`) unpacks two blocks of the list `E8:0000`, six bytes for each script: events to `7E:BFA0`, texts right behind them.
- Entering the map starts `main` (`C6:7089`). Talking to a person looks for the event `on person` (`C6:919E`), stepping on a zone for `on zone` (`C6:DD1F`). Both put the script that runs on a
  stack below `7E:BFA0`; at `end` it goes on where it was.
- In each frame `C7:F724` calls `Script_Run`. It runs commands until one waits.

Other programs that look like scripts and are none: the 142 **scenes** (`start_scene`, table `C4:9A4D`) are 65816 code of their own in bank `$C4`; battles are code and tables in the
banks `$C0` to `$C3` and `$C7`; items and shops are code in bank `$C2`. None of them reads the bytes of this language.

## The interpreter

`Script_Run` (`C4:0000`): Y is the place in the script, counted from `mapScript` (`7E:BFA0`), and is kept in `scriptPos`. A command is one byte, its handler comes from the table `C4:2E5E`; 166 of 256 numbers have none.
A byte `$81` to `$FE` in front is the number of rows.

**Operands.** A byte says what follows: bit 7 clear, a constant of 1 to 3 bytes (bits 0 and 1); bit 7 set, a variable (bit 6: a cell of the game) of 1 to 3 bytes. `$F0 + n` says that this and the next n operands are
single bytes, without such a byte. So the length of a command is only known by reading it.

**Proof of the lengths.** `verify` decodes all 50 scripts: every byte belongs to a command, every jump goes to the start of one, no byte is left, and the files give the same bytes. `handlers` follows every path
through the code of each handler and compares the number of operands and bytes that it takes with `commands.txt`: 0 do not agree.

| Cell | |
|---|---|
| `7E:13BE` | `scriptPos`: place of the next command |
| `7E:13C0` | `scriptWait`: frames until it goes on; `$FFFF`: no event runs |
| `7E:14B9` | `scriptResult` |
| `7E:13CD` | number of the script that is loaded |
| `7E:9D4B` | `scriptVariables`, 256 bytes, the first 96 saved |
| `7F:CF00` | address of the object of each person, a word by number |
| `7E:137C` | `modeFlags`: bit 7 an event of a person runs, bit 6 another event waits below it |
| `7E:137D` | `scriptFlags`: bit 3 the script stands still while a scene runs, bit 1 zones start nothing, bit 2 the player obeys no button |
| `7E:137E` | `sceneFlags`: bit 0 one can save here and no fights come by chance; the other bits, and `effectFlags` (`7E:137F`): `db/modules/script/ram.txt` |
| `7E:13B4` | `windowFlags`: bits 0 and 1 a window, bit 2 the script holds the player, bit 3 the menu |
| `$DB` | `eventStack`: the events that were interrupted, down from `7E:BFA0` |
| `$D5` | stack of `call` and of values, down from `7E:BF80` |

## Limits

- **RAM.** Events and texts of a script have 16,224 bytes together (`7E:BFA0-FF00`); the build refuses more. The largest, script 30, has 15,957. `$100` bytes behind them are for the text of a chest.
- **The bank.** The blocks are packed and lie one behind the other in the banks `$E8` to `$EC`. A longer one moves those behind it, and the addresses in the list follow. The build packs tighter than the original did, and that is all the room there is:
  `room` prints 794, 717, 774, 629 and 476 bytes, packed, for the five banks. A letter is one or two bytes before it is packed, and packing takes a quarter off (411,596 bytes make 310,969). The 4 KB behind `EC:C030`, which nothing reads, give no room yet: the toolkit does not take them.
- 126 rows for a command; 65,535 bytes for a jump; 32,768 texts for a script. `caption` reaches only the first 128 of them: its number is doubled in 8 bits (`C4:0EC2`).
- The build refuses numbers for which the game has nothing: scenes, maps, songs, groups of enemies, items, skills, letters, names of members, texts in `{item N}`. It does not know whether a line is too wide for its window or a place lies on the map.

## Colours

19 scripts have the command `colours`, with the address of 112 or 16 colours in the ROM. The build has to know these addresses when a bank moves, so the events of these scripts are not only files but source: `build/*/src/` has them as an image with `.faraddr`
lines, and the packer runs after the linker. `db/script_colours/data.txt` lists the places; `python tools/formats/script/cli.py fields` writes it. A changed file may have other addresses in other places.

## Faults of the original

- A division of bytes (`v1 = v2 / v3`) leaves a byte on the stack of the CPU and does not come back. No script does it; `v1.w` works.
- `<=` compares the upper halves of the values the wrong way round. It is right up to 65,535.
- `fill_tiles` on the ground writes the kind of the floor only once and wrong. `set_floor_area` behind it helps.
- `change_map` with rows, as one script has it, goes back one byte when it has to wait and then reads a value as a command. It works as long as nothing makes it wait.
