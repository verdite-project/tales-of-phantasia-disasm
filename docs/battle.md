# The battles

Code: modules `battle` (banks C0, C1, C8, CA) and `stats` (what menus and battles share). The enemies themselves (C7), the pictures of the spells (C5) and the missiles (CA) use the
same records. The numbers of enemies, things and spells are files: [formats/stats.md](formats/stats.md). Records: `db/modules/battle/structs.txt`, cells: `db/modules/battle/ram.txt`.

```
python tools/game/fightlog.py check      plays battles and holds every number the rules reckon against the formulas of this page
python tools/game/fightlog.py mod        a game with twelve other values: what they lead to, reckoned first and then played
python tools/game/fightlog.py spells     what each spell of the members does at two levels
python tools/show.py Battle_Run
```

"rnd" is a number of the generator, 0 to $FFFF, or its lower byte where the code compares with 8 bits. Divisions drop the rest. Numbers behind $ are hexadecimal.
A "frame" is a step of the battle, and that is two pictures of the screen: the loop waits until two have passed (C1:04BB). So 30 steps are a second, and `battleFrame` counts steps.

## Records

| Record | Place | |
|---|---|---|
| `Fighter` | 7E:6A91, six of $100 bytes | the members; the first four stand in a battle, the first is the hero |
| `Fighter` | 7E:8169, eight of $100 bytes | the enemies. Up to `$4F` both sides have the same fields, but `$4C` is thrust for a member and defence for an enemy |
| `Missile` | 7E:C7A0, 64 of $30 bytes | arrows, spells, states that show |
| `Sprite` | 7E:BFA0, 64 of $20 bytes | small pictures |
| `Number` | 7E:2F00, eight of $50 bytes | the numbers that jump up |
| `Monster` | 7F:8000, 176 of $3C bytes | the kinds of enemies, unpacked for each battle |
| `Thing` | C8:9BA1, 319 of $23 bytes | |

Most values stand twice in a `Fighter`: the one that counts now, and the full one from which it is reckoned anew each frame (C0:6BB1).

## Chance

`Random_Next` (C3:E793) goes through a table of 55 words (7E:103E) and makes it new when it has come to the end (C3:E7B7). There is one generator for rules and pictures, so a number
depends on all that was drawn before.

## Flow

`Battle_Run` (C1:0000) is a whole battle. `battleGroup`, `battleBackground` and `battleMode` say which; `battleResult` is 0 won, 1 lost, 2 fled.

1. **Set up.** C1:F525, the members (C8:8094: values reckoned anew, places), the enemies (C8:0000: record of the kind, place, palette, `fleeNeeded`).
2. **Each frame**, all fighters at the same time: the hero by the pad (C1:0E47), timers (C1:0C73), the other members (C0:458E), the enemies (C7:0000, a routine for each kind), missiles
   (CA:13E0), the picture of a spell (C5:0000), numbers, windows. Bits of `battlePause` stop the parts: menu open, spell with a picture of its own, end.
3. **End.** Defeat when nobody can fight in four looks one after the other (C8:9B2E); victory when `enemiesLeft` is 0; escape. Each end is a list of steps: C1:4760 (33 steps), C1:4DFF, C1:4EBF.

Victory, in this order: money (C1:7830), experience (C1:7950), levels and what is learned with them (C1:6CB1, C1:71B5), TP (C1:733D), arts that are mastered (C1:760A, C1:76FB), loot (C1:741E).

## Values of a member

C8:90C6 reckons them from the member's own values and the seven things it wears, when something is put on and before a battle.

| Value | From | Greatest |
|---|---|---|
| attack, thrust | strength + the field of the things | 9999 |
| defence | own + things | 5000 |
| agility | own + things | 200 |
| evade, accuracy | own + things | 1000 |
| luck, critical chance | own (critical: 0) + things | 255 |
| reach of a bow | things | 1024 |
| push of a blow | things, at least 1 | 8 |
| against each element, death, states | the highest of the things | |
| elements and states of the blow | all of the things together | |

Then the powers of what is worn (C8:94F4), each a use of $80 and more in the list of things. A power sets one bit in `powers1` to `powers7` or `partyPowers` (C8:9383, 52 routines).

| Bit | Does | Where |
|---|---|---|
| powers1.0 | spells and arts cost half | C1:E07C |
| powers1.1 | evades every blow; may break | C1:DAB1 |
| powers1.2 | keeps every state away; may break | C1:E0DE |
| powers1.3, .4, .6, powers7.0 | keeps states away, by chance | C1:E0DE |
| powers1.5 | evade +10 % | C8:950A |
| powers1.7 | defence 0; hero: no arts | C8:9525, C1:2E61 |
| hero powers1.7 | experience twice | C1:7A1B |
| powers2.0 | defence +10 % | C8:9537 |
| powers2.1 | speed +25 %, to $400 | C8:9554 |
| powers2.2 | a blow of an enemy does 70 % of its damage | C7:0BDC |
| powers2.4, .5 | greatest HP, TP +30 % of the own | C8:9574, C8:9597 |
| powers2.6 | luck +50 | C8:95BC |
| powers2.7 | two arrows | C0:6729 |
| powers3.0 | an arrow is never evaded | CA:1743 |
| powers3.1 | an arrow leaves pictures behind it | CA:1627 |
| powers3.2 | an arrow costs 10 HP and strikes harder | C0:6729, CA:1776 |
| powers3.3, .4, .5, .6, powers6.3 | lights at the staff of member 2, round a member that stands, round the hero | C0:4FC2, C1:127E |
| powers3.7 | 5 % HP each 128 frames | C0:6C7C |
| powers4.0 | attack and thrust +10 % | C8:95D3 |
| powers4.1 | casting takes half the time | C0:4913 |
| powers4.2 | spells and arts cost two thirds | C1:E098 |
| powers4.3, .4 | as powers1.1 and .2, another thing | C1:DB82, C1:E1FC |
| powers4.5, .6, .7 | evade +5 %, speed +20 %, speed half and pushes half as far | C8:9607, C8:9625, C8:964C, C1:1211 |
| powers5.0-.3 | keeps some spells away | C1:E185 |
| powers5.4, .5, .6 | takes poison, petrifaction, paralysis away | C0:552B |
| powers6.0, .7 | luck +10 %, defence +5 % | C8:965D, C8:9683 |
| powers6.1 | comes back once | C0:556D |
| powers6.2 | hero: experience one and a half; no arts | C1:7A39, C1:2E7C |
| powers6.4 | a daze ends twice as fast | CA:1E33 |
| powers6.5 | 1 TP each 128 frames | C0:6CEC |
| powers6.6 | hero: a blow costs 1 TP, an art 4 more | C1:2D30, C1:E0B7 |
| powers7.1 | hero: no arts | C1:2E74 |
| partyPowers.0, .4 | money and experience +20 %, +10 % | C1:787F, C1:789E |
| partyPowers.1, .5 | flight in half, in 70 % of the time | C8:01F7, C8:0205 |
| partyPowers.2, .3 | set by $AA and $AB (C8:94BB, C8:94C4) and read by nothing | |
| artCommandsOn | use $AD: arts by directions of the pad, see "The hero" | C8:94D1 |

The use $80 sets powers1.0 and so on; the routines stand in this order from C8:93EB on. `powers7.1` is read, but no use sets it.

## Does a blow hit?

Boxes first: the box of the weapon is part of the picture of the fighter, and whoever it touches is in `hitList` (C1:B556, C1:B791). Then each may evade.

| | Chance to evade in 256, 0 to 255 | |
|---|---|---|
| enemy | evade + agility / 4 - accuracy of the member | C1:DA5A |
| member | (agility / 4 + evade) - accuracy of the enemy; the sum in brackets one and a half times while it stands still | C1:DAB1 |

It evades when rnd is less. No evading when the blow comes from behind (the target looks the way the blow goes), when the target is off its ground and is not one that always flies, or
when it is dazed, petrified, paralysed or dead. `powers1.1` and `powers4.3` evade always; the thing $51 breaks then with rnd < $7FFF, the thing $117 with rnd < $FD6F, in $10000 each.
One who evades is still pushed, half as far.

## Critical blows

C1:3C36 for the hero, C7:0729 for an enemy: when the lower byte of rnd is less than `criticalChance`, the factor goes up by one, and with another rnd of $8000 or more the target is dazed for
60 frames. The other members never strike a critical blow (C0:5422, C0:7384).

## Damage

Blow at an enemy C1:C160, at a member C1:C248; spells and arrows C1:C329 and C1:C3FE, which leave out step 1.

1. attack - 4 x defence, 0 to 9999. The attack of the hero is `attack` for a slash, `thrust` with "Up", or a value of the art.
2. For the elements of the blow, a bit each, from the lowest: what the target has in `against0` to `against8`: 0 goes on to the next, 1 twice, 2 half, 3 nothing, 4 and more turned round. **The first**
   that is not 0 ends the search, but for a blow at a member (C1:C248) all are looked at and **the last** counts.
3. More by chance: 1/8 of the value; with rnd < $D6D8 (84 %) 1/16, and then with another rnd < $AFC8 (69 %) 1/32.
4. Factor 0 as it is, 1 one and a half times, 2 twice.
5. -9999 to 9999. A negative number heals.

At C1:C2A9 the member version takes the eighth from the number with its sign, so that at C1:C2F3 the sum comes out positive, and the check for the lowest number makes -9999 of it: a blow of an element
that a member turns round heals it completely, whatever the blow. Spells do not have this fault.

Damage is taken in C1:3D7B; 0 HP begin the death of the target, healing stops at the greatest HP. The number of blows in a row (7E:0730, shown from 2 on by C1:D144) changes nothing in the damage.

A blow of an enemy that takes more than 1/8 of the greatest HP (C7:07BC) and one of the hero that takes 1/16 or less (C1:3D02) are noted in `supportWanted`; member 2 goes by it.

## Spells

Casting: `castFrames` of the spell run down one a frame (C0:51A1), half with `powers4.1`; a push ends it. Then the TP are paid (C1:E05F) or a message comes. The cost is that of the list, half with `powers1.0`, else
two thirds with `powers4.2`, at least 1 (C1:E06E). After a spell a member waits 60 frames (`spellRest`).

Strength: code, not data. Each spell or its missile has a * level + b, with the level of who casts it, and then goes through "Damage" from step 2 on; a spell with a picture of its own does it at C5:24EA. Nothing else of the caster
counts. `fightlog.py spells` prints a, b and the elements for each spell of the members.

Healing of member 2 stands in the missiles: CA:246D rnd & 3 + 100 + 2 x level, CA:2765 rnd & 15 + 500 + 8 x level, CA:3638 rnd & 31 + 2500 + 32 x level, up to 9999. The two that heal everybody: CA:570E
rnd & 63 + 800 + 8 x level (a missile), C5:3D0D rnd & 127 + 1600 + 32 x level (a picture).

## States

| State | Bit | What it does | Where |
|---|---|---|---|
| poison | ailments.0 | 10 HP each 128 frames for the hero, member 2 and the enemies. The others lose nothing: their routines do not call for it. Outside a battle 1 HP each 32 pictures of walking | C1:63F5, C0:6B76, C7:110A, C6:98DD |
| petrified | ailments.1 | no action, no evading; lasts | C0:552B |
| paralysed | ailments.2 | the same | |
| dead | ailments.3 | | C0:4E5A |
| hidden | ailments.4 | an enemy that is out of sight or in the ground: no blow looks for it and nobody runs into it | C1:B556, C1:B2AF, C7:10AB |
| three that burn | effects.0-.2 | 30 HP each 64 frames, 15 with half against that element | C0:6AEC |
| defence half, +25 % | effects.4, .5 | | C0:6BEF |
| attack and thrust +50 % | effects.6 | | C0:6C18 |
| dazed | effects.7 | no action | |
| speed +25 %, half | effects2.0, .1 | | C0:6C39 |
| accuracy half | effects2.2 | | C0:6C6A |
| heals | effects2.3 | 5 % HP each 128 frames | C0:6C7C |

An attack that brings a state has a chance of n in 256. Killing and petrifying (CA:737D): less `againstDeath`, never with 255, and never for an enemy with `keepsStates`. The others (CA:73AC): less `againstStates`, never
with 255. It works when the lower byte of rnd is less than what is left. For a blow of an enemy n is 38 for most kinds (C7:0375 and more). Spells of the members have level + a number, up to 255.

What a member wears is asked separately (C1:E0DE): `powers1.2` and `powers4.4` keep everything away and break with rnd < $7FFF and < $FD6F in $10000; `powers1.3` keeps poison and paralysis
away in 30 % of the cases, `powers1.4` petrifaction in 30 %, `powers1.6` paralysis in 50 % and `powers7.0` in 30 %.

Coming back (`powers6.1`, C0:556D and C1:44D1): 60 frames after the death, with rnd < $FD6F in each frame, so nearly at once, with a quarter of the HP; the thing $11E is gone. The hero always comes back, and only
the loss of the thing goes by chance.

## Things

`Battle_UseThing` (C1:E221) goes by the use of the thing. The next one can be used after 150 frames.

| Use | |
|---|---|
| 1, 2, 3 | 60 % of the greatest HP, TP, both (CA:378F, CA:3814) |
| 4, 7 | the enemies stand still for 301, 151 frames, counted anew when they do already (C1:E40D, C1:E4C4) |
| 5 | five missiles of strength 2000 without element (CA:5861), thrown up to 32 pixels beside the enemy at random (C1:E453), so some may miss |
| 6 | shows the values of an enemy (C1:E84C) |
| 8, 17 | brings back with a quarter, half of the HP (CA:5CB9, CA:5B93) |
| 9 | attack +30 % for 450 frames (C0:6BBA) |
| 10 | attack and thrust to 80 %, and `powers5.4` to `.6` (C1:E53A) |
| 11 | takes away poison, petrifaction and paralysis (CA:59DD) |
| 12, 13, 14 | 30 % of the HP, TP, both (CA:5A9C) |
| 15 | all HP and TP, and the three states (CA:5AEF) |
| 16 | begins spell $12 (C1:E7DB) |

## The menu

`battleMenu` is the window that is open, with a routine for each frame (called from C1:0E47) and one that closes it when the battle ends (C1:4878). While it is not 0 the battle stands still by the bits 0 to 2 of `battlePause`; the windows of members and enemies are seen with 0, 1, 3, 8 and more (C1:DD85).

| | | Runs |
|---|---|---|
| 1 | four icons above the hero: spells, strategies, formation, things | C1:1733 |
| 2 | spells of a member, nine at a time | C1:1FB0 |
| 3 | who casts; dark is who cannot (C1:C756) | |
| 4, $0B | the enemy for a spell, for a thing; left and right go from one to the next | C1:496F, C1:4B3B |
| 5 | the bag, eight at a time | |
| 6, 9 | the four strategies; whose | |
| 7 | the formation: places from $20 to $E0. A member that comes nearer than 32 pixels to another changes places with it | C1:5E23 |
| 8, $0A | the member for a spell, for a thing; dark is for whom it would do nothing | C1:5587, C1:57F9 |

A spell from the menu is an order (`orderedSpell`, `orderedTarget`), which the member obeys when it can; a thing works at once.

## The hero

By the pad. A blow: C1:2CE9, near the enemy that is chosen at once, else he runs there. An art: C1:2E46 takes one of four, by the distance to the enemy ($80 pixels) and "Up"; it costs its TP (C1:E0A2) and counts its use, up
to 100. An art of the first list (`masterable`) that was used 100 times is mastered after the battle; an art of the second list is learned when both of its parts are mastered.

**Actions.** What he does is a number in `action`, with a routine for each in `Battle_HeroActions`. 0 is standing and walking by the pad, 1 and 2 running (1: back to `heroStart`), 3 slash, 4 and 5 leaps, 6 and 7 struck, 8 thrust, 9 the run up to the
enemy for an art, $0A taking back a weapon that lies on the field. All others are arts. `enemyFrame` of his record counts the frames of the action, `hasHit` keeps one action from hitting twice; an art that hits more often clears it again.

An art begins with a routine of its own (`Battle_StartArt`). Those that need the enemy near let him run first (action 9): three times as fast as he walks, until fewer than `artReach` pixels are left, and then `Battle_ArtsAfterRun` begins the action `artAfterRun`.

| Art | Runs to | Actions | |
|---|---|---|---|
| 1 | 36 | $0B | a leap with two cuts, half as much again each (C1:7FC6) |
| 2 | at once | $0C | a wave from the sword, spell $47 (C1:832B) |
| 3 | at once | $0D, $0E | plants the sword; needs one (C1:83EA) |
| 4 | 36 | $0F | no name, three cuts (C1:857D) |
| 5 | 48 | $10 | many thrusts, half the thrust each (C1:873F) |
| 6 | 64 | $11 | one cut with three times the attack (C1:89AF) |
| 7 | at once | $12 to $14 | pushes everybody in his way up to 96 pixels, then the roar; stopped by an enemy with `weight` 3, or 2 further back in the row (C1:8AE9) |
| 8 | 36 | $15 | hurls the sword, which then lies on the field (C1:8E3A) |
| 9 | at once | $16 | 1000 + rnd & 31 + 8 x level HP (C1:90A0) |
| 10, 11 | at once | $17, $18 | attack +50 %, defence +25 %, as long as missile $56 lives (C1:91D1, C1:9249) |
| 12 | at once | $19 to $1B | leaps out of the picture, a bird of fire flies (C1:931B) |
| 13 | 24 | $1C | kicks in the air (C1:9580) |
| 14 | 96 | $1D | a high leap with claw and lightning (C1:9858) |
| 15 | at once | $1E | a blow with twice the attack and a shockwave (C1:9AC2) |
| 16 | at once | $1F | cuts out of nothing (C1:9CDA) |
| 17 | at once | $20 | vanishes and falls on the enemy from above (C1:9E6E) |
| 18 | | $21 | see "Two arts that do not exist"; nothing sets the action (C1:A09B) |
| 19 | 32 | $22 | a leap in a circle of darkness (C1:A0F6) |

The arts 20 to 37 are pairs: the actions $23 to $36 are those of their parts with other frames or with something of the first part added (its wave, its roar, its claw). 20 to 23 begin with art 2, 24 to 27 with 7, 28 to 31 with 14 and 32 to 35 with 12, each followed by 13, 1, 5 or 15; 36 is 19 and 16, 37 is 17 and 16.

**Arts by the pad** (C1:DD9C). With `artCommandsOn` a sequence of directions and then the cancel button begins an art, wherever it lies. `Battle_ArtCommands` (C1:DEBD) has 37 offsets and the sequences, each ended by 0. A step is one byte: bits 0 to 3 the directions, of which one is enough, with bit 4
exactly these; $1F in front lets the step behind it fail once. There are 15 frames for each step. Of several that are complete the longest wins. The arts 1 to 19 must be known, 20 to 37 mastered. At the right edge ($1D6 and more) nothing begins.

**After a hit** many blows, arts, missiles and spells set `holdFrames` and `slowBlows`: all fighters stand still for the first number of frames, and then act only in each fourth frame for the second (C1:00B6, C1:0F8C). The menu, what burns and heals the hero and a hit on him go on in each frame. The death of the last enemy does it too, with 20 and 45 (C1:0087).

## What the other members do

One of ten states each (`Battle_MemberRoutines`, C0:45D4). In state 0 a member keeps its place in the formation, strikes what comes nearer than $24 pixels ($20 for the members 3 and 6), and looks for a spell in each frame in which `spellRest` is over. An
order of the player (`orderedSpell`) comes first. Then by the strategy, a number from 0 to 3 for each member (`strategy`):

| | Member 2 (C0:4889) | Members 3 and 6 (C0:5931, C0:6F48) | Member 4 (C0:6532) |
|---|---|---|---|
| 0 | help 1/8 a frame, else cure, else heal | spell with rnd < $4B0 (1.8 % a frame) | shoots, 1/4 a frame, up to its reach + 64 |
| 1 | cure, heal, help 1/128 | rnd < $180 (0.6 %) | only up to its reach |
| 2 | heal, cure | rnd < $180; the farthest enemy | as 0, only while the hero acts |
| 3 | nothing | nothing | nothing |

Member 4 shoots with a weapon of kind 4 only; with any other it strikes. Member 6 needs, with the strategies 1 and 2, a target that still stands.

**Healing** (C0:495C). Those with at most 1/3 of the greatest HP (strategy 2: 2/3) count, and the one with the fewest HP is healed. Two or more: spell $2F if that one has 2000 or more at most, else $2B. One alone: $26 from 3200, $22 from
800, else $1F, each only when it is known, switched on and can be paid. With $2B known and one alone who has more than half of the limit it waits (not with strategy 2).

**Curing** (C0:4A44): the dead $30, petrified or paralysed $28, poisoned $23, weakened $2A.

**Help** (C0:4B3E): $2E when an enemy is at least three levels above the hero, else $21 when one has at least his level, $2D for a fast one, $29 for the hero after a hard blow of an enemy, $27 after a weak one of his own. Nothing asks whether the help still works, so the same spell comes again.

**Spells of the members 3 and 6** (C0:5AF8, C0:5BC3). A value for each spell that is known, on, and cheaper than the TP left: n x 2^n + base (`Battle_WitchPowers`), base $FFFF: 3000 with rnd < $4000, else 0. By what was learned about this kind
of enemy (`knownElements`, written when such a spell was cast before): half, nothing, twice. Wanted: the HP of the enemy, half of it with strategy 1 and 2. The smallest value that is enough wins, or the greatest when
none is; of equal ones the later (C0:5AB2). For member 3 the search takes in one value more than there are spells (C0:5BBA), the word at 7E:1C30. With nobody in front the target stays the one of before,
but its kind is lost: the search leaves 0 in A (C0:5A67), C0:5A82 takes that for the address of the enemy, and so the kind is the byte at 7E:0001. That was always $FF in the battles played (left from a count below 0), and the four bytes
of such a kind (7E:1BFC) are 0: nothing is known, and a spell counts in full that the member knows to be weak. This is a fault of the original; for member 3 and member 6 alike. The level counts for nothing: it is loaded and not used (C0:5A81). `Battle_GetSpellCost` is called here with the row of the spells in Y and not the member, so what makes spells cheaper is
looked for in other cells (C0:5B11).

## What the enemies do

`C7:0000` runs the routine of the figure of each kind (table C7:0045); the states are alike in all. Walking to the nearest member (C1:C02A), or to any (C1:C0AC). Near enough, each fourth or eighth frame (`battleFrame`): the lower byte of rnd less than
`strikeChance` begins a blow, and when the member itself strikes, less than `counterChance`.

A spell (C7:F2FF): `spell1`; if the lower byte of rnd is 100 or more and there is a `spell2`, that one, and so on to `spell4`. Its time is `castFrames` of the same list as for the members, TP are not looked at. Some kinds take HP or TP with a blow:
8 x `blowStatus` + rnd & 7, or 4 x `drainsTp` + rnd & 3 (C7:7306, C7:77E0, C7:85EA), and get it themselves. The one at C7:77E0 never comes: [figure.md](figure.md), fault 7.

At C1:C101 the search for any member to the right has an `and` where the one to the left has a `cmp`: to the left each further member takes the place of the one before with a chance of 1/2, to the right the first one stays.

Kind 22 (C7:2C3A) has an action that it does once, tried each 32nd frame with `specialChance` in 256. The level that is compared there is its own (C7:2C5F), so the comparison says nothing about the hero.

## Escape

While L is held the hero runs to the left edge of the field (0), with R to the right one ($1DE); the buttons are those of 7E:009D and 7E:009F (C1:0FAB). There every second frame counts, and seven marks have to be full (C1:672D). A mark takes `fleeNeeded` counts (C8:019B):

    half of the sum of the levels of the enemies - quarter of the sum of the levels of the party, 0 to 244; half of it, + 4

halved or 70 % with a power of the party. So an escape takes 14 x `fleeNeeded` frames at the edge. Flags of the group: 1 no escape, 2 the members begin 80 pixels nearer. Nothing here goes by chance.

## Experience, money, loot

- **Money**: sum of `money`, 32767 at most, +20 % or +10 %; 9,999,999 is the most one can have.
- **Experience**: sum of `experience`, 65535 at most, divided by the number of members who are neither petrified nor dead and rounded up, +20 % or +10 %. Each of them gets it but the paralysed, whose part is lost; the hero twice or one and a half times
  with a power (with both one and a half times).
- **TP**: 5 % of the greatest (C1:733D).
- **Loot** (C1:741E), for each enemy: average luck of the members / 16 - 7 is added to `loot1Chance`, 0 to 255; the lower byte of rnd less than that: `loot1`. If not, the same with `loot2`. 15 of a kind is the most.

## Levels

The next level comes when the experience is that of the table (`Level_Experience`), one after the other, to 99. What it gives (l: the level before):

| Member | HP | TP | |
|---|---|---|---|
| 1 | rnd mod 50 + 26 + l + l/2, and what is missing to 80 (l - 1) | rnd mod 5 + 8 | C1:6DAD |
| 2 | rnd mod 30 + 16 + l + l/2, 70 | the same | C1:6E62 |
| 3 | rnd mod 40 + 16 + l, and what is missing to 50 (l + l/2 - 1) | the same | C1:6F11 |
| 4, 5 | rnd mod 50 + 21 + l + l/2, 70 | none | C1:6FC5 |
| 6 | rnd mod 40 + 21 + l + l/2, 60 | rnd mod 5 + 8 | C1:7055 |

Strength, defence, agility, accuracy and evade each get 0 or 1, some always 1 or 1 to 2, one rnd for each: `LEVELS` in `tools/game/fightlog.py` has them. The members 1 and 2 learn by level (`arts.toml`, `spells.toml`); the
others learn by the scripts of the maps.

## Food and walking

While the party walks on a map, in each picture whose number (`frameCounter`, C7:F73C) divides by 32 (C6:98DD): a poisoned member loses 1 HP but never the last one. If somebody is hurt, the best food bag that is not empty loses 25, 15 or 10, and everybody who can fight gets as many HP. In a food bag a thing counts with
its `food` (`things.toml`).

Steps until a battle (C6:ACAD): the least number of the place + rnd & 31 (from 44 on & 63) + average luck / 8 - 16, at least 1; 255 with one charm, 10 + rnd & 15 with the other (`$148B`). Which group (C6:94A6): the lower byte of rnd against the
eight limits of the set, the first that is not less.

## Faults of the original

- **Registers through the wrong bank.** Where the darkness of an art is ended early, $2123 to $2132 are written with DB = $7E and so go into memory: C1:1354, C1:4B55 and on, C1:CC2C and on.
- C1:9249 (art 11): when no small object is free, the branch at C1:9295 pulls X and P, which nobody pushed, and ends with `rtl` in a routine called by `jsr`. Played with all 64 objects set to be in use: the game stops there.
- C1:EEA3 and C1:F033 (healing spells) look up the target and then ask whether the *caster* is petrified or dead.
- C1:EF4D takes the place of its sound from the field $02 of the target, not from `xPos`. C1:EFD3 adds a byte of the missile where the width of the caster was meant. C1:E5DD writes the variant into the record of the target and not of the missile, which has the right value already.
- C1:AFDE reckons the lower edge of the body of a walking member with $02 and not with its way (C1:B066); its sister C1:B2AF has it right.
- C1:516E compares the top row of the bag with $7C where the list ends at $9C: only a sound comes at the wrong place.
- C8:8EAB (member of kind 6 joins) writes the marks of its twelve spells $0600 too far, to 7F:3096, because it reads `index` with the byte behind it.

## What nothing uses

Found by tools/unrefcheck.py: no jump, no table and no far address leads there.

- **A viewer for the boxes** (C1:C7D3, C1:C858, C1:CA6E): in the pause the right button would light up the box of the body or the weapon of a fighter by the windows, and other buttons would change the fighter. The pause jumps over it.
- **A text told in battle** (C1:D256, C1:D31C): opens a large window and starts long text $3E8, letter by letter. The routine that tells it (C1:D34D) runs in each frame and finds nothing to do.
- Six routines that set up members with fixed things, names and spells (C8:8266 to C8:8708), older than C8:8094.
- C1:6C96, a seventh picture of the window of the formation; C1:142B, the camera to a member; C1:9D17, a way back for art 16.

## Two arts that do not exist

The arts 4 and 18 (skills $67 and $75) have a routine (4) or none (18), costs, and no name: the list of names, EF:E5DA, has every other art. No game played as it is meant gets them: no level teaches them, no script of the maps
gives them, and the script that gives everything (map 0004, a room for tests) steps over just these two numbers. Set by hand, the hero can begin them, and that may stop the game:

1. C1:CFA4 writes the name of the art. C9:D045 looks the number up, finds nothing and returns without a word, so the letters of the name (7E:076B) stay as they were.
2. C9:D1E8 draws letters from there up to the first $FFFF. When a name was shown before, that is the old name, and nothing is wrong. At the start of a battle there are zeros only: 206 letters are drawn.
3. The pictures of the letters go to 7E:7969 on, $20 or $40 bytes each, without a limit. They run over the enemies (7E:8169) up to 7E:AE68.
4. The routine of an enemy then goes by what stands in its record, and the program ends in data.

So it is not the time that decides but whether a name was shown before in this battle: also the name of a spell or of what an enemy does will do.

## Checked

`fightlog.py check` plays nineteen battles and one walk, notes the inputs, the random numbers and the results in the running game, and reckons the same from the formulas above. In one run the elements of each blow and what the target has
against them are set by chance (all of 0 to 5, up to nine elements). Others: an escape, four things from the menu, members who die and come back, members with what keeps states away. `fightlog.py mod` changes twelve values in the files and
says beforehand what HP, defence, attack, money, experience, loot and TP must be.

Also played, by writing the number of the action into the record of the hero: 33 actions of the arts, each to its end, with the frames at which they end or go over into the next one as the routines have them.

Also played, by changed cells of a battle and not by the tool: each use of a thing from 4 to 17 but 12 to 15, the things that break, the curing of member 2 (all four spells) and the help (all five), the escape with each of the two powers of the party (needed 12: 6 and 8).
