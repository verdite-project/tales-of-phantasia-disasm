# Formats of the game's data

Each kind of data has a **codec**: a directory in `tools/formats/` that turns it into files a person can edit, and turns these files
back into the bytes of the ROM. The build uses the files; without a change it gives the original.

| Codec | Files in `assets/` | Page |
|---|---|---|
| `packed` | the packed blocks that no other codec has, unpacked | [packing.md](packing.md) |
| `maps` | maps as TMX, metatiles, tiles, colours, changes, world maps | [maps.md](maps.md), and what they mean: [map.md](../map.md) |
| `gfx` | the other pictures as PNG, tile maps as text | [gfx.md](gfx.md) |
| `figure` | poses, films, pictures and sprites of the fighters, missiles and sparks as text | [figure.md](figure.md), and what the game does with them: [../figure.md](../figure.md) |
| `effect` | pictures of the spells out of tiles as text | [effect.md](effect.md), [../effect.md](../effect.md) |
| `actor` | persons and things of the maps: which part of which sheet each pose is, animations, lists of sprites, numbers | [actor.md](actor.md), and what they mean: [actor.md](../actor.md) |
| `stats` | enemies and groups, things, arts, spells, levels, encounters, shops as TOML | [stats.md](stats.md) |
| `menu` | words, windows, places, scrolling and lists of the menus, prices of the goods to trade with | [menu.md](menu.md), and what they mean: [menu.md](../menu.md) |
| `sound` | songs and effects as text, samples and voices as WAV, the program of the sound CPU as assembly | [sound.md](sound.md) |
| `script` | the event scripts with the texts of the maps | [../script.md](../script.md), [script-commands.md](script-commands.md) |
| `text` | the texts with a number: items, spells, enemies, menus, battles; the names of the makers | [text.md](text.md) |

```
python tools/formats/<codec>/cli.py extract     ROM -> assets/<codec>/
python tools/formats/<codec>/cli.py build       assets/<codec>/ -> build/<codec>/assets/<codec>/*.bin
python tools/formats/<codec>/cli.py verify      both, in a fresh directory, and the comparison with the ROM
python tools/build.py --build-dir build/x --strict-assets             the ROM from the files alone; an error if one is missing
python tools/build.py --build-dir build/x --mod --assets DIR          the ROM from changed files
```

The text files of `packed`, `maps`, `gfx` and `sound` are UTF-8, with or without a byte order mark; both kinds of line end are read. A file that is missing from a tree is put back from the ROM by `build.py`, with a note; `--strict-assets` makes it an error.

For changes copy `assets/` with its hidden files (`cp -r assets DIR`): they record what was extracted, and by that the build knows what
was edited.

## Data without a codec

Some data that has no files yet is full of addresses. These modules walk through it and tell the build where they are; run one to see what it found.
`plugin.py` names them in `POINTERS`. A codec that takes over such a range gives its addresses in its own `pointer_fields` and shortens the module.

| Module | Data |
|---|---|
| `tools/formats/figures.py` | the figures of the battles (`C3`, `C8`, `C9`, `C1:6824-6CA0`): tables, lists of steps, pictures, groups of sprites, addresses of pixels, rectangles in `C0` |
| `tools/formats/tile_pictures.py` | the pictures out of tiles of the effects in `C5` |

## A new codec

`tools/formats/plugin.py` finds every directory in `tools/formats/` that has a `cli.py`; there is no list to change.

| File | |
|---|---|
| `tools/formats/<codec>/cli.py` | `extract` and `build` as above, with `--assets` and `--build-dir` |
| `tools/formats/<codec>/hooks.py` | optional: any of the functions below |
| `db/assets/<codec>.txt` | the ranges of the ROM it covers, each with the file that is built for it |

| In `hooks.py` | |
|---|---|
| `pointer_fields(rom)` | every address inside the ranges, so that data may move |
| `edited_fields(address, data, tree)` | the same for a range whose files were changed |
| `text_labels(rom, tree)`, `label_file(rom)` | the places inside the ranges that others point to |
| `packed_blocks(top)` | blocks that this codec has as files of its own: `{number: unpacked bytes}`. `top` may be a tree without them; then those of the ROM |
| `source_blocks()` | numbers of those blocks whose bytes the assembler builds, because they hold addresses: `packed` leaves their size to the linked image |
| `packings` | `{name: packer}` for the packing that an `overlay` line of the database names; the packer runs after the linker |
| `install()` | called once when the tools start |
| `padding` | byte that may follow a file which is shorter than its range |
| `whole` | `True`: each range is one object |

- The default of `--assets` must follow the environment variable `PHANTASIA_ASSETS`, the directory above that of the codec. `build.py --assets`
  and `--mod` set it; a codec that ignores it builds from the unchanged files.
- Modules of a codec need names that no other codec has: the hooks of all codecs are loaded into one process.
- A codec for what is **inside** packed blocks (maps, tiles, scripts, texts) returns them from `packed_blocks`; `packed` then writes no files
  for these numbers, takes the bytes from the hook, packs them and finds the room. Such a codec needs ranges in `db/assets/` only for data
  that is not packed. The numbers: `python tools/formats/packing.py list`.
- A codec may also have whole blocks as ranges of its own, as `sound` does: `packed` leaves out every block whose address stands in another manifest in `db/assets/`.
