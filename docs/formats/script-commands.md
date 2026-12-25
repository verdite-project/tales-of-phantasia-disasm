# Commands of the event scripts

Made by `python tools/formats/script/cli.py docs` from `tools/formats/script/commands.txt`. The language and the interpreter: [script.md](../script.md); what may stand
in a text: [text.md](text.md). `python tools/formats/script/cli.py handlers` compares this table with the code of the handlers, `uses NAME` lists the scripts that have a command.

| "Goes on" | |
|---|---|
| next | the command behind it runs at once, in the same frame |
| waits | the command runs again in a later frame until it can go on |
| jumps | it can go on at another place |
| ends | nothing behind it is read |
| result | it sets the variable `result`; `-> r1` behind a command keeps it in r1, r2, r3 or r4 |

| Type of a value | |
|---|---|
| n | a number from -32768 to 32767, or a variable |
| person, chest, change, flag, skill, member | a number, a variable, or a name of `names.txt`; persons and members up to 255, skills up to 136, flags up to 511, chests up to 1023 |
| item | a number: 1 to 319; from 400 on key items, 400 to 420 have a name |
| scene, map, song, group | a number: scenes up to 141, maps up to 547 and 1024 to 1026 for the worlds, songs up to 79, groups of enemies up to 371 |
| dir | `up`, `right`, `down`, `left` (0 to 3), a number or a variable |
| colours | an address of the ROM: `$4214D0` |
| to | a label of the file |
| text | strings in the lines below, one for each line on the screen |
| variable | a variable |
| byte | a number from 0 to 255, no variable |

A name with `:` behind it takes rows of values, one in a line: the command runs once for each row. Commands that wait, jump or have a text cannot have rows; `change_map` can.

| No. | In a script file | Goes on | What it does |
|---|---|---|---|
| 00 | `nop` | next | Nothing. No script uses it |
| 01 | `v96 = v111.w - 1` | next | `v96 = v111.w - 1`: a variable gets the value of an expression |
| 02 | `v96++` | next | `v96++`: one more |
| 03 | `v96--` | next | `v96--`: one less |
| 04 | `goto label:to` | jumps | Goes on at the label |
| 05 | `call label:to` | jumps | Goes on at the label; `return` comes back |
| 06 | `return` | jumps | Back behind the last `call`. Without one it takes what lies on the stack of the events |
| 07 | `if v96 == 3 and v97 else L5` | jumps | `if v96 == 3 and v97 else L5`: goes on, or at the label if the conditions do not hold. `a and b or c` is a and (b or c) |
| 08 | `create_person person, x, y, dir, figure, move, speed` | next | A person with this number, at x, y in dots (-1: where the leader stands). `move` is the kind of its steps (object +$17), `speed` in quarters of a dot |
| 0A | `place_chest chest, x, y, content, figure` | next | A chest or a thing to take, at x, y in tiles (+128: half a tile further), if the flag of the chest is not set. 1023 has no flag and is always there. `figure` 250-252 are the pictures of a chest |
| 0D | `caption text:byte` | waits | One line of text in the middle at the top, all letters at once; it goes away after 240 frames or with a button. 15 letters at most: more are not drawn. Waits while another text runs. One of the first 128 texts of the script only: the handler doubles the number in 8 bits |
| 0E | `say text` | waits | Opens a window and starts the text; the script goes on at once, `wait_window` waits for the end. Waits while another text runs |
| 0F | `start_scene scene` | next | Starts scene 0-141 of the table C4:9A4D: programs of their own |
| 10 | `walk_to person, x, y, speed` | next, result | The person walks to x, y in dots (-1: to the leader), without a look at what stands in the way. `result` is -1 if the place cannot be walked on |
| 11 | `walk person, dir, tiles, speed` | next, result | The person walks some tiles from where it stands. `result` as above |
| 12 | `animate person, animation` | next | The person shows an animation; 255 ends it |
| 13 | `wait frames` | waits | Waits this many frames |
| 14 | `is_moving person` | next, result | `result` is not 0 while the person walks (object +$36) |
| 15 | `battle enemies:group, ground` | waits, result | Waits until the leader stands on 8 dots and closes the window (not behind `begin_scene`), then a battle. `result` is how it ended (7E:03C2) |
| 16 | `close_window` | next | Closes the window of the text |
| 17 | `song song, page, options` | next | Plays a song, if it does not play already |
| 18 | `fade_song speed` | next | The song gets quiet |
| 19 | `sound_command command, a, b, c` | next | A command of the sound CPU (docs/formats/sound.md) |
| 1A | `store_result variable:cell` | next | Written behind a command: `test_flag 5 -> r1` puts `result` into a system variable |
| 1C | `get_direction person, unread:byte` | next, result | The direction of a person. No script uses it |
| 1D | `ambience x, y, kind` | next | A sound that belongs to a place, x, y in tiles, or to the whole map: table C4:3901 |
| 1E | `fade mode, frames` | waits, result | 0 from black, 1 to black, 2 from white, 3 to white, 4 light at once; `frames` between two steps. Waits while another one runs |
| 1F | `set_tile layer, x, y, tile` | next | Changes a tile of the map: layer 1 front, 2 ground (its kind of floor follows), 3 third |
| 20 | `fill_tiles layer, x1, y1, x2, y2, tile` | next | The same for a rectangle. A fault: on the ground the kind of the floor does not follow, `set_floor_area` has to do it |
| 21 | `zone x, y, zone` | next | Stepping on this tile starts the event `on zone` |
| 22 | `zone_area x1, y1, x2, y2, zone` | next | The same for a rectangle |
| 23 | `change_map change` | waits | Puts a prepared change of the map in (docs/formats/maps.md): 0-127 once, its flag is set; 128-255 only if the flag of n - 128 is set, which is cleared: they take that change back; from 256 on with flags of their own. A change of another map only sets the flag |
| 24 | `go_map map, way, x, y, dir` | next | Leaves for another map, at x, y in tiles. `way`: 0, 1 or 2, how the picture changes |
| 25 | `say_open text` | waits | `say`, but at the end of the text the window stays open and nobody has to press a button: `wait_text` goes on then, for `choose`, more text or `close_window` |
| 26 | `swap_map map, way, x, y` | waits | Puts another map in without leaving the script |
| 28 | `scroll_to x, y, layers` | next | The layers jump to x, y in tiles: 1 front, 2 ground (and the leader with it), 4 third |
| 29 | `move_camera x, y, speed` | next | The camera goes to x, y in dots (-1: to the leader), `speed` in quarters of a dot. While it goes the script stands still |
| 2A | `move_camera_x_first x, y, speed` | next | The same, first to the side and then up or down |
| 2B | `create_object person, kind, x, y, dir, figure, move, speed, a, b, c, d, e, f` | next | An object of a kind of the table C6:6167; what a to f mean depends on the kind |
| 2C | `give_item item, count` | next | Adds to the number of an item, at most 15; 128-255 takes away. From 400 on: key items, with a flag each |
| 2D | `begin_scene` | waits | The player cannot walk any more; the leader becomes a person of the script |
| 2E | `end_scene` | next | The player can walk again |
| 2F | `set_person person, cell, value` | next | Writes into the object of a person: cells 2, 5, 21 and 76 a word, 25 the speed, 20 also turns it (255: against the direction of the leader, so that the two look at each other), else a byte. For 25 it waits until the person stands on 8 dots; in rows it must stand there already |
| 30 | `choose person, kind` | waits, result | Lets the player choose with a hand beside the text: kind 0 and 2 have 2 answers, 3 has 3, 4 has 4 (1 has none: do not use it). `result` is the number of the answer from 0 on; with the cancel button -1, for kind 0 1 |
| 31 | `set_flag flag` | next | Sets a flag of the story |
| 32 | `clear_flag flag` | next | Clears it |
| 33 | `test_flag flag` | next, result | `result` = 1 if it is set |
| 34 | `text_state` | next, result | `result`: 0 no text, 1 a text runs, 2 the window opens or closes, 3 the text has ended and the window is open |
| 35 | `get_person person, cell` | next, result | Reads from the object of a person, as `set_person` writes |
| 36 | `clear_zone x, y` | next | The tile starts nothing any more |
| 37 | `clear_zone_area x1, y1, x2, y2` | next | The same for a rectangle |
| 38 | `sound effect, pan` | next | Plays a sound effect; pan 0 to 128, 255: by the place of the leader |
| 39 | `say_low text` | waits | `say` in a window of type 1 |
| 3A | `set_floor x, y, kind` | next | What can walk on a tile (7E:9E4B, lower seven bits) |
| 3B | `set_floor_area x1, y1, x2, y2, kind` | next | The same for a rectangle |
| 3C | `show_letters text` | waits | A text without a window, its letters are sprites |
| 3D | `turn_world person, angle, speed, way` | waits | An object turns the world map to an angle; `speed` n: $40 * 2^n. Waits for a free object |
| 3F | `set_height person, height, speed` | waits | An object moves the height of the world map |
| 40 | `zoom person, size, speed` | waits | An object changes the size of the world map, $100 is 1:1. Waits also while the map lies at a height (`set_height`) |
| 41 | `fly_to person, x, y, speed` | waits | An object moves the world map to x, y in tiles; x = -1: another object, which only gets `speed` |
| 42 | `test_change change` | next, result | `result` = 1 if the change of the map 0-127 is in |
| 43 | `open_menu kind, number` | waits | Opens a page of the menu (C2:B1E0): shops and the like |
| 44 | `learn skill` | next | A member learns a technique or spell: 0-29 the third, 30-53 the second, 54-99 the sixth, from 100 on the first |
| 45 | `count_item item` | next, result | `result` is the number of an item, or 1 if the key item is there |
| 46 | `join member` | next | The member comes into the first free place of the party |
| 47 | `leave member` | next | The member goes: to place 5 or 6 behind the party, if one is free; members 5 and 7 and those written with +128 keep their place, which counts as empty until `swap_members` calls them back. 255 puts member 3 behind the party and brings the one of place 6 back, 254 only brings that one back |
| 48 | `swap_members member, other:member` | next | Two members change places; `other` 0: the member goes to an empty place. +64: the member whose place counts as empty is back; +128: a new member in place `other` (0-5) |
| 49 | `in_party member` | next, result | `result` = 1 if the member is in the party; 0: how many are in it. Only the first four places count, all five while `storyPlace` is $402 |
| 4A | `equip member, item` | next | The member gets the item on, and the old one goes to the items |
| 4B | `unequip member, place` | next | The item in this place (0-6) goes to the items; it is lost if they are full, and with it the others of its kind if there are 15 |
| 4C | `equipped member, place` | next, result | The item in this place; member 0: how many have the item `place` on |
| 4D | `colours first, source:colours` | next | 112 colours from the ROM from colour `first` on, 16 if `first` is 128 or more |
| 4E | `wait_window` | waits | Waits until no window is open, four frames at least |
| 4F | `wait_person person` | waits | Waits until the person stands |
| 50 | `wait_text` | waits | Waits until the text has ended; the window stays |
| 51 | `random mask` | next, result | A random number and the mask |
| 52 | `lookup table, index` | next, result | A word of a table: `ScriptLookups` (C4:3066) tells where each table begins, counted from C4:30D6; `index` counts bytes |
| 53 | `remove person` | next | The person goes away |
| 54 | `turn person, dir` | waits | Waits until the person stands, then it looks into this direction |
| 55 | `remove_standing person` | waits | Waits until the person stands, then it goes away |
| 56 | `move_person person, x, y` | next | Puts the person to x, y in dots |
| 57 | `face_up person` | next | The person looks up |
| 58 | `face_right person` | next | The person looks to the right |
| 59 | `face_down person` | next | The person looks down |
| 5A | `face_left person` | next | The person looks to the left |
| 5B | `test_chest chest` | next, result | `result` = 1 if the chest is open |
| 5C | `knows skill` | next, result | `result` is not 0 if the technique or spell was learned |
| 5D | `person_and person, cell, mask` | next | A byte of the object of a person and the mask |
| 5E | `person_or person, cell, mask` | next | A byte of the object of a person or the mask |
| FF | `end` | ends | Ends the event. An event that was interrupted goes on |
