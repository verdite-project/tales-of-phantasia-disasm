# Numbers of battles, things and shops

The codec `stats` writes the tables that battles, menus and shops use as TOML files, and builds the tables from them. What the numbers do is in
[battle.md](../battle.md).

```
python tools/formats/stats/cli.py extract | build | verify       as every codec (README.md)
python tools/formats/stats/stattest.py errors                    wrong values are refused
python tools/formats/stats/stattest.py mod                       a game with changed numbers, read back
```

| File in `assets/stats/` | Contents | Place in the ROM |
|---|---|---|
| `monsters.toml` | 176 kinds of enemies | packed block 306 (`FF:E000`), records of `$3C` bytes |
| `groups.toml` | 372 groups: who stands where, escape, palettes | packed block 0 (`C9:E000`) |
| `things.toml` | 319 things: price, food, what they add when worn, use, power | `C8:9BA1`, records of `$23` bytes |
| `arts.toml` | 37 arts of the hero: TP, how they are learned and mastered | `C1:A7CD`, `C1:77EE`, `C1:7AE5`, `C1:7AF8` |
| `spells.toml` | 82 spells: TP, frames, own picture, what the computer thinks of them, what member 2 learns | `CA:73D0`, `CA:7422`, `CA:746E`, `C0:7885`, `C0:78A9`, `C1:780B` |
| `members.toml` | experience of the levels, speeds | `C1:7B1C`, `C8:8913` |
| `uses.toml` | who can be chosen for a use of a thing | `C1:5576` |
| `encounters.toml` | sets of groups, zones of the world maps | `CB:16B5`-`CB:2564` |
| `shops.toml` | what 56 shops have | `CB:2565`-`CB:29E8` |

Each file begins with a line of meaning for each field. A field that is 0 is left out. Things, monsters and spells have numbers and no names: the
names are texts. A list may become shorter; it may grow as far as the range has room (zones, shops, learned arts) and the groups as far as the
`$4000` bytes at `7F:C000`. The two packed blocks go through the codec `packed`, which finds the room.

## Not in these files

- The values with which the members join, and by how much a level raises them, are constants in code: `C8:8A49`-`C8:90C5` and `C1:6DAD`-`C1:7108`.
- The strength of each spell is code too (`battle.md`, "Spells").
- The set, the background and the least steps of a map with enemies are fields of the record of the map.
- `groups.toml` holds addresses of palettes in bank `DA` (`palettes`). They stand inside a packed block, so nothing moves them when bank `DA` moves.

## Lengths

| Table | Length | Reason |
|---|---|---|
| monsters | 176 | 10,560 bytes unpacked; no group has a kind above 176; the table of the figures `C8:023B` has 176 entries too |
| groups | 372 | the first word of the index is `$02E8`; the last group ends with the last of the 11,238 bytes |
| things | 319 | the end `C8:C73E` is the start of other data; the number has 9 bits, and 319 is the last with a text |
| spells | 82, 76, 76 | the three tables of `CA:73D0` follow each other, and `CA:74BA` is code data of the world map. Casting frames and pictures end at spell 76: members and enemies have none above it (`spell1`-`spell4` at most 76) |
| arts | 37, 19, 18 pairs | from one table to the next or to code: `C1:A7F2`, `C1:7AF8`, `C1:7B1C`; the loops end at `$13` (`C1:763C`) and `$12` (`C1:7738`) |
| learned | 14 and 18 pairs, 0 behind the last | the 0 ends the search (`C1:7206`, `C1:728E`) |
| experience | 98 | level 99 is the last (`C1:6D16`); then code (`C1:7C42`) |
| uses | 17 | then code (`C1:5587`); the uses of the things that have one below `$80` are 1 to 17 |
| speeds | 11 | then code (`C8:8929`); eleven persons (`C8:89AF`) |
| sets | 80 | `CB:20B5` is the first zone; the highest set of the zones is 68, the others belong to records of maps |
| zones | 3 x 256 | three world maps (`CA:87D9`: 256 for each) |
| zone lists | 20 | the highest zone is 20; the first word of the index belongs to zone 0 and is not used |
| shops | 56 | the lists follow the index, each one behind the `$FFFF` of the one before |

## Fields that nothing reads

| Field | Search |
|---|---|
| monster `$07`, `$09`, `$0B`, `$11` | `C8:044B` is the only code with the unpacked records; it reads the bytes in front of them with 8 bits. All are 0 |
| monster `$10` | goes to `+$54` of the enemy; every other access to `+$54` in the banks C0 to CA has a member (`Fighter::defenceFull`), and 166 traced battles with 76 groups show no other |
| monster `$35` | goes to `+$71`, which the figures set to 0 before they use it; 1 everywhere |
| thing `$06`, `$10`, `$11` | `Thing_GetField` is asked for other fields only (`C8:90C6` and six more calls), and no code has a direct operand `C8:9BA7`, `C8:9BB1` or `C8:9BB2`. `$10` and `$11` have values up to 50 |
| zone entry `+4` | `CA:8856` reads the first four bytes. The values are 18, 44 and 56, as `steps` has them in the records of the maps, while `steps` is 0 here |
