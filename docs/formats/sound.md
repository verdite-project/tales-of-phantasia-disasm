# The sound

Songs, effects, voices and the program of the sound CPU. They take 1,400,399 of the 6,291,456 bytes of the cartridge, most of them for samples
that are sent while the game plays: the sung title song and the voices of the battles.

```
python tools/formats/sound/cli.py verify                 # all ranges to files and back, compared with the ROM
python tools/formats/sound/cli.py stats                  # the counts of this page that have no command of their own
python tools/formats/sound/selftest.py errors            # edits that must be refused, and some that must not
python tools/formats/sound/selftest.py play              # a longer song and another sample, built and played
python tools/formats/sound/portlog.py baserom.sfc inputs/opening_songs.inp --notes       # what the sound CPU is told, and the notes it plays
```

- [Where it is](#where-it-is)
- [Start, songs, effects](#start-songs-effects)
- [Commands](#commands)
- [Streams](#streams)
- [The program of the sound CPU](#the-program-of-the-sound-cpu)
- [Files](#files)
- [Limits](#limits)
- [Bytes that nothing reads](#bytes-that-nothing-reads)
- [What is not known](#what-is-not-known)

## Where it is

| Range | |
|---|---|
| C0:0508-C0:1C67 | streams, called by the timer interrupt (`Sound_Update`) |
| C0:1C68-C0:1F53 | effect scripts (`Sound_UpdateScript`), with the table of their 12 commands at C0:1D4D |
| C0:1F54-C0:283C | commands, songs, effects |
| C0:283D-C0:2AB8 | `Sound_EffectTable`: 318 words, addresses of records in bank C0 |
| C0:2AB9-C0:2C4D | `Sound_SongTable`: 81 entries of 5 bytes: packed song (3), list of samples (2, bank C0). Song 00 has no song, only the common samples |
| C0:2C4E-C0:2F4A | `Sound_SampleTable`: 255 addresses of 3 bytes; 00-03, 3C and 3D are 0: no such sample |
| C0:2F4B-C0:360D | `Sound_SampleLists` |
| C0:360E-C0:458D | `Sound_Effects`: the records |
| 40:F0F0-40:F185 | upload of the program, runs in bank 00 |
| E1:0000-E7:FFFF | samples, and song 01 |
| F1:0000-FF:42D0 | samples, the other songs, and the packed program at F3:BA66-F3:E554 |

Each table ends where the next one begins, and every entry is a valid address of the next kind; the last effect is $13D, the last song $50, the last
sample $FE. In the banks the objects lie one behind the other. None crosses a bank: the address of a sample is counted in 16 bits (C0:0508, C0:2181).
Banks E8 to F0 hold no sound.

`cli.py stats` lists what each bank holds and how many bytes are free at its end. The longest sample has 32 KB (E9). Three (24, E9, FD) end inside a
block.

## Start, songs, effects

`Sound_UploadDriver` (40:F0F0) unpacks the program to work RAM and gives it to the boot ROM of the sound CPU block by block (`Sound_SendProgram`). Song 00 brings
18 common samples, which stay. Then the settings go over: output mode, volumes, velocity curve.

`Sound_PlaySong` (C0:1FB7), A = song, $02 = page of the song memory, $04 = options:

1. stops stream, script and effects, and the old song (`SND_STOP_SONG`),
2. unpacks the song to 7F:D100 and sends it: `SND_SONG_PAGE`, three bytes with each `SND_SONG_BYTES`, `SND_SONG_END`,
3. goes through the list of samples: `SND_SAMPLE_BEGIN` with slot and address, blocks of 78 bytes (`SND_SAMPLE_78`), then `SND_SAMPLE_END`,
4. starts the song at the mark in the list, before its last samples are there.

All of it waits for the sound CPU, and the main program stands still. In a run of `portlog.py` the songs 2F, 04, 05 and 06 started 17 to 30 frames after the call, and their last sample was there after 24 to 48.

`Sound_PlayEffect` (C0:2828), A = effect, $00 = pan, finds the record and gives it to `Sound_PlayEffectRecord` (C0:25A6). Two tracks play effects, $0E and
$0F: a free one, $0E first, else one whose effect is not more important. There is one stream and one script at a time.

| Record | |
|---|---|
| `nn FF pp` | effect nn of the sound CPU, priority pp |
| `nn FE pp`, commands, `FF` | the same, and a script that changes it while it plays |
| `nn dd pp ss wwww rr`, events, `FF` | a stream: effect nn plays the ring buffer dd frames after its first bytes; slot ss, sample wwww, rate rr |

The commands of a script move pitch, pan and volume to a goal with a step for each frame, wait, repeat, start the next effect, set the surround bits, and wait until the
note is released (names and lengths: `SCRIPT_WORDS` in `tools/formats/sound/soundrecords.py`; code C0:1C68). The events of a stream:

| Event | |
|---|---|
| `ss wwww rr` (ss below FA) | the next sample, once the one before is over |
| `FE nn` | wait nn frames |
| `FD nn` | wait until track 0 of the song plays pattern nn of its list |
| `FC nn dd` | start effect nn dd frames after the bytes that follow |
| `FB nn`, `FA` | repeat; no record has them. FB stores the place of its own nn, not the one behind it (C0:1BD4): the end of the loop would read nn as an event |

**Who calls.** The machine code of the whole game holds the call `jsl Sound_PlayEffect` 780 times and `jsl Sound_PlaySong` 24 times (search for `22 28 28 C0` and `22 B7 1F C0`).
The effects come mostly from the banks C7 (180), C1 (150), C5 (115), CA (113) and C4 (100). The scripts of the maps (table of commands C4:2E5E) have command 17 for a song (song, page, options),
18 for a fade, 19 for any command of the sound CPU, 38 for an effect (number, pan). The song with voice is started by such a script: song 02 at frame 502 and
effect 127 at frame 2,502 of a run from power-on without a button. The sound test (C0:D0FD and C0:D941) starts both together and then sends `SND_LEAVE_LOOPS` for
all tracks.

## Commands

A command goes over port 0 (2140): bits 0-6 the number, bit 7 turned against the command before (`soundHandshake`, $34). Its values stand in the ports 1 to 3, written first. The
sound CPU answers by turning bit 7 of its own port 0; `Sound_SendCommand` (C0:1F58) waits for the answer to the command *before*, so it does not wait when nothing is under way. Port 0
is read until two reads agree.

What the main CPU reads: port 0: bit 7 the answer, bit 6 and 5 an effect sounds on track $0E and $0F, bit 0 a song plays. Ports 1 to 3: three values that `SND_REPORTS` chooses.

| | Command | Ports 1, 2, 3 |
|---|---|---|
| 00, 28 | `SAMPLE_BYTES`, `SAMPLE_78` | 3 bytes; 78 bytes, with a turn of bit 7 for each three |
| 04, 02 | `SAMPLE_BEGIN`, `SAMPLE_END` | slot, address; none. BEGIN makes the slot a ring buffer (below), END reads the head of the sample |
| 05, 01, 03 | `SONG_PAGE`, `SONG_BYTES`, `SONG_END` | page from $4000; 3 bytes; none |
| 06, 07 | `PLAY_SONG`, `STOP_SONG` | page; none |
| 08 | `FADE_OUT` | bit 0 the song, bit 1 the effects, bit 2 the main volume; step. Nothing happens while no song plays or a fade-out of the song or the effects is under way |
| 09, 0A | `PLAY_FADE_IN`, `RESUME_FADE_IN` | page, what, step; what, step |
| 0B | `OUTPUT_MODE` | 0 stereo, 1 mono, else stereo with the turned phases of the event `surround` |
| 0C | `PLAY_EFFECT` | effect ($FF: stop), track $0E or $0F, pan |
| 0D-10 | `TRACK_VOLUME`, `_PAN`, `_TRANSPOSE`, `_BEND` | tracks 8-15 as bits, tracks 0-7, value |
| 11 | `TEMPO` | factor, $40 is the tempo of the song |
| 12, 13 | `PAUSE`, `RESUME` | effects go on |
| 14, 15 | `CUT_VOLUME`, `FULL_VOLUME` | the song's volume divided by the value; whole |
| 16, 20 | `RANDOM_PITCH`, `RANDOM_NOTES` | on or off; tracks as bits (as before), range |
| 17, 18 | `SAVE_SONG`, `RESTORE_SONG` | the state of the song is put aside in sound memory, and taken back |
| 23, 24 | `READ_SAVED`, `WRITE_SAVED` | the same state to the main CPU and back |
| 19, 1C | `ECHO`, `ECHO_FILTER` | feedback, filter, volume (bit 7 set, or $FF for the feedback: as it is); coefficient, value |
| 1A | `REPORTS` | sources for ports 1 to 3 |
| 1B | `RESET` | back to the boot ROM |
| 1D | `VELOCITY_CURVE` | place 0, 4 ... 32, level; what lies between is filled |
| 1E, 2C | `TRACK_ACTIVE`, `TRACK_SURROUND` | tracks as bits, on or off; the same: left side with turned phase |
| 1F | `VOICE_MIX` | bend and track, volume, pan |
| 21, 25, 26, 2B, 2E | `STREAM_150`, `_102`, `_78`, `_60`, `_30` | that many bytes for the ring buffer |
| 22 | `LEAVE_LOOPS` | tracks as bits: the innermost loop that is running ends with this round |
| 27 | `READ_POSITION` | -> port 1: the pattern in the list of track 0 |
| 29, 2A | `VOLUMES`, `READ_LEVELS` | volume of songs, of effects; -> the levels for the sound test |
| 2D | `EFFECT_CHANGE` | bend, or with bit 7 transposition; volume; pan, with bit 7 for track $0F instead of $0E |

The names in the source begin with `SND_`. While a song is started, the sound CPU takes only the commands that `Host_AllowedWhilePlaying` permits; the others wait.

## Streams

The ring buffer holds a tenth to a quarter of a second. So a voice can last as long as the cartridge has bytes for it, and needs 1.8 KB of sound memory in all.

**Main CPU.** The timer interrupt (C0:0166; five modes in $B0) calls `Sound_Update` once a frame, on maps and in battles at line 16, elsewhere at line 1: while the picture is drawn, not in
the vertical blank. It sends one waiting effect, looks after the event list, and then sends the bytes of this frame. There is no DMA and no HDMA in it: the CPU
writes the ports and waits for the answer after every three bytes. In mode 4 of the interrupt the call comes only every eighth frame, and not at all while $E6 = 2: a stream would stand still there.

| Rate | Bytes each frame | Hz | Ring buffer | Lines of the picture (of 262), mean and longest | Streams, seconds |
|---|---|---|---|---|---|
| 0 | 78 | 8,334 | 104 blocks | 22.5, 33 | 23, 19.6 |
| 1 | 102 | 10,898 | 102 | 29.2, 43 | 47, 42.1 |
| 2 | 150 | 16,026 | 100 | 41.3, 61 | 23, 52.4 |
| 3 | 60 | 6,411 | 100 | 17.8, 37 | 91, 87.3 |
| 4 | 30 | 3,205 | 100 | not used | 0 |

Hz = bytes · 60.0988 / 9 · 16. The lines were measured in runs of the emulator, from the command to the last answer. So a voice takes 7 to 11 % of the main CPU's time, the title song 16 %.

The bytes of a frame go **from the last to the first**, three in the ports 1, 2 and 3. The command itself brings the last three; the routines `Stream_SendTail...` send the others, each group after bit 7 of port 0 has turned;
there are two of each, one that begins with the turn to 1 and one with the turn to 0, without a loop for speed. The sound CPU (`Stream_Receive`) takes port 1, answers, and reads ports 2 and 3 right after
the answer, before the main CPU can write them again. Nothing but the time that the main CPU needs guards this: do not make its side faster.

**Sound CPU.** `SAMPLE_BEGIN` with a slot from $48 on makes a ring buffer of it: start and loop point are the address itself. The slot is then 0 or 1 (its bit 0), the buffers are at $CFA8 and $D354, 940 bytes apart,
and each sample takes the other one. When the end of a group reaches start + $384 (900), the next one goes to the start: after 100, 102 or 104 blocks, whichever is a multiple of the group. The sample has to fit: its last block
of each round carries the end bit with the loop bit, so that the voice jumps back at the same place.

The voice starts `delay` frames after the first bytes (1 to 8, the title song 0), with an effect of the sound CPU whose one note plays slot 0 or 1 at the pitch of the rate. From then on nothing compares the two sides: the sound CPU takes 32,000 / $1000 · pitch values
a second and the main CPU sends that many. The delay is the reserve.

The last block has the end bit alone. The voice stops there, whatever lies behind it in the buffer.

**The title song** is effect $127: 24 pieces at rate 2, 22 different samples in the banks E1-E6 and F1-F3, 54.2 seconds and 488,465 bytes with their heads and with the two that come twice. Each piece waits for a
pattern of song 02 (positions 2 to 25 of track 0), so voice and song stay together although no clock connects them. The effect starts no note. Track 0 of the song does that itself: each of these patterns waits two or three ticks
and plays slot 0 or 1 (`instrument=4D`: from $48 on bit 0 of the number is the slot), tuned a little lower than the rate of the bytes, for each piece by a value of its own. An event is looked at when the piece before is over: a piece that is too long makes the next one late.
The record begins with sample 00, which does not exist: for two frames the first 300 bytes from 00:0009 on, work RAM, go into a ring buffer that nothing plays.

**The other streams** are the effects 0A-10, 62-71, 76 and A3-126, at rates 0, 1 and 3. The code of a battle calls them by number as any other effect; a stream takes the place of one that is not more important.
Seen in battles with the skills $00, $69 and $80: all 346, 167, 295 and 383 blocks of the samples A1, 64, 6E and 82 came into the ring buffer as they are in the ROM, and one voice played slot 0 or 1 at the pitch $58F (A1) or $34E while they came.

One sample (EA) has its end bits after every 100th block, but is sent with rate 1, whose buffer has 102: in each round its voice leaves out two blocks. That is so in the original.

## The program of the sound CPU

Three blocks: tables at $0180-$01E0, the program at $0840-$3F3D, the start at $4000-$4167, which the first song overwrites. `extract` writes it as source to `assets/sound/program/`, from `tools/formats/sound/driver.map`, which has the names and comments.

- Main loop: ticks of the song (timer 0, from the tempo), effects and turning echo 64 times a second (timer 1), the levels, and between the steps `Host_Poll`.
- 16 tracks of 32 bytes at $0200: 0-13 the song, 14 and 15 the effects. 8 voices; tracks take them as they need them, tracks 12 and 13 leave theirs to the effects first.
- Pitch = table of 120 notes, transposition of sample, song and main CPU, tuning (64 is a semitone), bend, vibrato. Volume = volume · expression · fade · main CPU · sample, then velocity through `Velocity_Curve`.
- A song can be put aside with `SAVE_SONG` ($0500-$07FF). C4:5469, C6:AD26 and C6:F68C do that before another song; later the old one is loaded again, taken back and faded in (C4:553A).
- Sound memory: songs from $4000, common samples $6000-$8E82, samples of the song from $8E83, ring buffers $CFA8-$D6FF, echo $D700-$FEFF, directory of samples $FF00.

**Events**, the same for songs and effects:

| Bytes | Text | |
|---|---|---|
| `nn tt gg vv` (nn below 80) | `c5:tt,gg,vv` | note nn (`c0` = 0), tt ticks until the next event, gg ticks sounding, velocity |
| 90 tt | `wait=` | |
| 91, FD | `next`, (none) | end of the pattern |
| 92 / 93 nn | `loop` / `again=` | nn rounds, 0 for ever; two levels |
| 94 tt vv | `bend=` | from $40; 16 is three semitones |
| 95 tt vv | `tempo=` | |
| 96 nn | `instrument=` | sample |
| 97, 98, 99 tt vv | `volume=`, `expression=`, `pan=` | pan 64 is the middle |
| 9A tt vv | `nothing=` | read and forgotten |
| 9B, 9C | `vibrato=`, `vibrato_shape=` | on or off; delay, depth, rate |
| A2 vv | `tuning=` | |
| A3, AA, B0 | `echo=`, `echo_feedback=`, `echo_volume=` | on or off; feedback and filter 0-3; 0-5 |
| AD vv | `surround=` | turned phase: 1 right, 2 left, 3 both |
| AE, B2 | `random_velocity=`, `random_timing=` | on or off |
| AF aa bb | `envelope=` | the two bytes of the sound chip |

A `wait` behind the value (`volume=100,6`) is the byte tt.

**A song** has a head of $50 bytes: 30 numbers of samples (`FE FF` ends them; nothing reads them), $1E bits 0-5 and $1F the tracks that may be transposed, bit 7 of $1E a beat of 48 ticks, $20 the length, $22 the tempo, $23 fifteen heads of 3 bytes (bit 7: the track plays; offset of its list). Then the lists of
patterns, each up to $FFFF, then the patterns. All 80 songs are laid out in that order without a gap, and tracks share patterns.

**A sample** starts with its length in groups of three bytes, transposition, two bytes of envelope, tuning + $40, volume, loop point in bytes; then come the blocks of the sound chip. Its length counts the two bytes of the length itself, but the transfer
begins behind them. So it also sends the two bytes that follow in the ROM. A whole sample goes in blocks of 78 bytes, so up to 77 bytes more of what lies behind it are sent. The next sample lies over all that.

**Lists of samples** (three bytes: number, address in sound memory). FE marks the place where the song starts; its address is the end of the samples, which nothing reads. FF ends the list. Seven songs have an address of their own for one sample, mostly in free memory before $6000.

## Files

`python tools/formats/sound/cli.py extract` writes `assets/sound/`, the build does so when the directory is missing.

| | |
|---|---|
| `songs/NN.txt` | the songs, numbers hexadecimal |
| `sample_lists.txt` | samples of each song, in the order in which they are sent; addresses are calculated, `NN@5CA0` gives one |
| `effects.txt` | records of the main CPU: effects, scripts, streams |
| `program_effects.txt` | effects of the sound CPU |
| `samples/NN.wav`, `NN.blocks` | 16-bit mono with the values the chip decodes; beside it head, loop, shift and filter of each block |
| `program/*.s` | the program |

The head of each module in `tools/formats/sound/` describes its format. An unedited tree gives the bytes of the ROM: 335 ranges (`cli.py verify`; `python tools/build.py --strict-assets`). Of a changed WAV each block that no longer
fits its shift and filter gets the nearest the format can do; the build says how many. A WAV of a stream has to have the rate of its effect; the rate in any other WAV is not looked at, the notes say the pitch. When it replaces another, delete the line `flags`, if there is one.

Changed files go into a build with `python tools/build.py --mod`. What is behind them in the bank moves, and all tables follow. Seen in the emulator: song 06 with `tempo 120` instead of 60 and one note an octave higher starts its
notes in half the time, and the pitch of that note alone is doubled.

**More room.** The banks are full. A build packs the songs of a bank that gets too full as short as possible, the edited ones first; that is worth 65 to 740 bytes in the banks F9 to FF. For more, make the cartridge larger: cut the line of the bank in `db/modules.txt`
at the start of an object and move the second half,

```
python tools/build.py --mod --expand 0x700000 --move sound/samples_e1b.s=60
```

for the line `E1:0000-E2:0000` cut at E1:8000. That was tried with a stream (62) that got 1,000 blocks more: it played from bank 60 in the title song.

The records and lists of bank C0 keep their place as long as both together are no longer than in the ROM; what is `unused` in them can go, that gives 90 bytes. Beyond that the code behind them moves, and the game only runs
when the code map of bank C0 and all calls into it is complete.

## Limits

The build refuses what goes over them.

| | |
|---|---|
| song | 7,808 bytes unpacked (7F:D100-7F:EF7F); with its length below the first sample of its list before $6000, or below $6000 |
| samples of a song | from $8E83 up to $CFA7, together with their heads |
| common samples | from $6000 up to $8E82 |
| program with its effects | below $4000: 194 bytes are free |
| sample | one bank |
| echo | fixed: 5 steps |

The limit of 7,808 bytes is the largest song rounded up ($1E73 to $1E80): no code that is known uses the memory behind it, but that has not been proven.

## Bytes that nothing reads

- Three records of effects (C0:361E, C0:36FE, C0:4405) and three lists of samples (C0:3060, C0:33A7, C0:3482): no entry of the tables has their addresses. They are in the files as `unused`.
- The last two bytes of a song ($49 $01 in all), behind its counted length, and its list of samples.
- The ends of the banks, 1 to 67 bytes each (`filler` in `db/modules/sound/trace.txt`): noise, no pointer leads there.
- `Sound_SendCommandLocked` (C0:1F26) and `Sample_SendTriples` (C0:214E): no call and no table has their addresses (`db/unreferenced.txt`).
- In the program: `Note_HoldEffect` ($1649).

## What is not known

- Nothing is said here about what a sample or a voice says or which spell it belongs to.
- Commands and events that no run has used were read, not heard.
