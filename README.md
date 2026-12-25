# Tales of Phantasia (Super Famicom, Japan): disassembly

A disassembly of *Tales of Phantasia* for the Super Famicom, the Japanese release of 1995, as ca65 assembly source. Assembled and
linked from your own copy of the ROM it gives a file that is byte-identical to that ROM. Every routine is named and described,
the data are files that can be changed, and the ROM can be moved: see [Where it stands](#where-it-stands).

- **You need your own ROM.** This repository contains no ROM and no game data. What is not code is extracted from your ROM
  into the gitignored `assets/` and `build/`.
- **It is assembly, not C.** The game was written in 65816 assembly by hand, so there is no C to recover.
- **It is not a patch, a translation or a port.**
- **Licence:** [MIT](LICENSE) for the project's own work (tools, database, documentation, names and comments). It grants
  no rights to the game.

## Requirements

- `Tales of Phantasia (Japan)`, headerless, 6,291,456 bytes, SHA-1 `fdecb234f416eb1cc1924e4f3d52c080c5bcd8d0`. Other releases and patched ROMs are not supported.
- Python 3.11 or newer and a C compiler (`gcc` or `clang`), which builds the assembler once. `make` is optional.
- Only for runs under the emulator: Windows, the .NET 8 desktop runtime, `numpy`, and Mesen, which `python tools/emu/setup.py` fetches.

## Build

The tools are a git submodule, so clone with `--recursive`. GitHub's "Download ZIP" leaves `toolkit/` empty and does not build.

```
git clone --recursive https://github.com/verdite-project/tales-of-phantasia-disasm
cd tales-of-phantasia-disasm
cp /path/to/your/rom.sfc baserom.sfc
python tools/setup.py                          # once: the pinned assembler and linker
python tools/build.py --build-dir build/x      # must print MATCH
make check                                     # everything that has to stay true
```

## Change something

```
cp -r assets build/my-files                                           # a copy with its hidden files; change only the copy
python tools/build.py --build-dir build/mine --mod --assets build/my-files   # prints MOD BUILD OK and the name of the new ROM
```

Between the two commands edit a file in `build/my-files/`, for example `maps/map/002.tmx`, a map for the editor [Tiled](https://www.mapeditor.org)
([docs/formats/maps.md](docs/formats/maps.md)), a scene or a text in `script/` ([docs/script.md](docs/script.md)), an enemy in `stats/` ([docs/formats/stats.md](docs/formats/stats.md)), or a song in `sound/` ([docs/formats/sound.md](docs/formats/sound.md)). The banks have little free space: what does not fit stops the build with a message.

## How it is made

| Place | Holds |
|---|---|
| `db/` | everything known about the game, as text: module map, names, comments, types |
| `build/` | generated source (`build/x/src`) and ROMs; never committed |
| `assets/` | the decoded data; never committed |
| `docs/` | how the game works |
| `tools/` | the commands, and what is made for this game alone |
| `toolkit/` | the toolkit [snesdis](https://github.com/verdite-project/snesdis), a git submodule at a fixed commit; not edited here (`python tools/kit.py verify`) |

The source is generated from the ROM and `db/`: change `db/`, not the output. `python tools/show.py <address or name>` shows a routine with its
callers, or every use of a RAM address.

How the game runs, read this first: [docs/engine.md](docs/engine.md). What lies where: [docs/survey.md](docs/survey.md). Formats of the data: [docs/formats/README.md](docs/formats/README.md).

## Where it stands

| | | Printed by |
|---|---|---|
| ROM | byte-identical | `python tools/build.py --build-dir build/x` |
| Code found | 481,813 bytes; nothing left that looks like code | `python tools/dis/trace.py --check` |
| Packed data | 1,186 blocks unpacked and packed again; all but five by the original rule | `python tools/formats/packing.py verify` |
| Maps | 544 maps and 4 worlds for the editor Tiled, their tilesets, 282 files of other graphics: rebuilt byte-identical | `python tools/formats/maps/cli.py verify`, `python tools/formats/gfx/cli.py verify` |
| Scripts, texts | 50 event scripts for 548 maps with 3,201 texts, and 926 short and 620 long texts of menus and battles: as text files, rebuilt byte-identical | `python tools/formats/script/cli.py verify`, `python tools/formats/text/cli.py verify` |
| Battles | rules with the address of each step; 176 enemies, 372 groups, 319 things, spells, shops as TOML; 9,204 numbers of played battles as the rules reckon them | [docs/battle.md](docs/battle.md), `python tools/game/fightlog.py check` |
| Menus, saves | every page and button, shops, inns, the save field by field; words, windows and lists as text files; 144 results predicted and played | [docs/menu.md](docs/menu.md), `python tools/game/menuplay.py` |
| Persons on maps | 97 behaviours, how they go and collide; 255 pictures with 2,891 poses and 31 animations as text; sprites and ways compared with the running game | [docs/actor.md](docs/actor.md), `python tools/game/actorview.py maps`, `walk` |
| Figures and effects | 53 figures of enemies, 10 of members and guests, 115 kinds of missiles, 58 pictures of spells: poses, films and pictures as text, rebuilt byte-identical; 227,875 pictures of running battles against the files, 5 not as in them | [docs/figure.md](docs/figure.md), [docs/effect.md](docs/effect.md), `python tools/game/figureview.py battle GROUP...`, `spell SKILL...` |
| Engine | from power-on to the frame, interrupts, copies, memory; one changed value predicted and played | [docs/engine.md](docs/engine.md), `python tools/emu/frame.py map` |
| Scenes in code | 142, each with what it shows and the scripts that start it; 151 jobs start them | [docs/scene.md](docs/scene.md), `python tools/game/scenepage.py check` |
| Stage of a battle | how it begins and ends, 45 backgrounds, what is sent in the blank | [docs/backdrop.md](docs/backdrop.md), `python tools/game/backdrops.py check` |
| Sound | 80 songs, 227 effects, 249 samples, the sound program: as files, rebuilt byte-identical | `python tools/formats/sound/cli.py verify`, `stats` |
| Run in the emulator | 70.2 % of the code bytes without the scenes; 1,871 jobs | [docs/emulator-runs.md](docs/emulator-runs.md) |
| Moved ROMs | four layouts with 1.9 to 5.9 million bytes in another place play eight input scripts, 28,672 frames, with every picture the same; what else differs is explained | [docs/relocation.md](docs/relocation.md) |
| Names | 7,481; every routine has a name and a header | `python tools/lint.py` |
