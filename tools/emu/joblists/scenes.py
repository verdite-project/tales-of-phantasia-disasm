"""The jobs for the scenes written in code (docs/scene.md). make.py writes them as scenes.jsonl.

A line of PLAYS: number of the scene | map | steps | what must have run.

Map: one whose own events start the scene, or the first map with walls for a scene that no event starts. "+NN" in front of it: the world map begins its own event NN
(the cell afterNaming of the scripts), and that starts the scene; then the world map, the place, and in a flight the height and the angle. Steps: S the command $0F with the number, a number: frames to wait, x and a number: so many frames more, because the scene holds the script, 1=3: the variable r1 becomes 3, res=2: `result`.
Behind the steps: an address that is executed only when the scene has got as far as it says there; more than one with commas. The routine of the scene is always asked for.
"""
TABLE = 0x049A4D                        # C4:9A4D, a word for each scene
CELLS = {"res": 7, "1": 8, "2": 9, "3": 10, "4": 11}

PLAYS = """
0    | 0157 | S 60                    |
1    | 0038 | S 120 | C4:3F6E     the door is open
2    | 0032 | S 200 | 
3    | 00FA | S 40                    | C4:4058
4    | 0002 | 4=0 S 420 4=3 240       | C4:4277,C4:42A6     the star turns, eight sparks
4b   | 0002 | 4=0 S 60 4=1 400 x300 | C4:420A     the star has grown over the picture
5    | 0001 | S 200                   | C4:47A6
6    | 010D | S 300                   | C4:467A
7    | 0013 | S 200                   |
8    | 0013 | S 600                   | C4:4CCA     lightning
9    | 0013 | S 300                   |
10   | 0021 | S 200                   | C4:47A6
11   | 0021 | S 200                   | C4:47A6
12   | 0013 | S 600                   | C4:4EE5     lightning
13   | 0030 | S 60                    |
14   | 0030 | S 200                   | C4:5126
15   | 0030 | S 420                   | C4:51E2
16   | 0030 | S 420                   | C4:52DA
17   | 0072 | 2=255 S 700             | C4:5518
18   | 00A8 | S 30                    |
19   | 0038 | S 700                   | C4:58E3
20   | 0038 | 4=0 S 60 4=1 500 x200 | C4:5D5A
21   | 00A8 | S 500                   | C4:6169
22   | 0038 | S 200                   |
23   | +47 0401 180 240 255 0 | 1500         | C4:8A00     the script goes on
24   | 0002 | S 200                   | C4:800F
25   | 0002 | S 100                   |
26   | 0038 | S 60                    |
27   | 0038 | 4=0 S 60 4=1 1100 4=6 200 4=7 600 4=10 300 | C4:6646,C4:66DF,C4:6553
28   | +01 0400 48 161 | 400          | C4:6E47
29   | 0002 | S 30                    |
30   | 0002 | S 30                    |
31   | 0038 | 4=0 S 200 4=12 200 4=13 400 | C4:7103,C4:71DB     the pillar falls, all is over
32   | 0038 | S 200 | 
33   | 0038 | S 400                   | C4:748F
34   | 0064 | S 300                   | C4:47A6
35   | 0064 | S 300                   |
36   | 0059 | S 60                    |
37   | 0090 | S 200                   |
38   | 0002 | S 420                   | C4:816B
39   | 01FC | S 300                   | C4:F849
40   | 005D | S 200 | 
41   | 005D | S 60                    | C4:823C
42   | 0013 | S 30                    |
43   | 0090 | S 60                    |
44   | 0090 | S 400                   | C4:83C0
45   | 0072 | S 200                   |
46   | 01FC | S 60                    |
47   | 0082 | 4=0 S 100 4=1 200       | C4:84B2
48   | 0002 | S 300                   | C6:00DC
49   | +02 0400 180 240 255 0 | 300         |
50   | +02 0400 180 240 255 0 | 600         | CA:90F0
51   | 0002 | 4=0 S 400               | C4:8D0A,C4:92AF     the name of the game is there
51b  | 0002 | 4=1 S 100               | C4:8DE5
51c  | 0002 | 4=2 S 100               | C4:8E6B
51d  | 0002 | 4=3 S 100               | C4:8E8A
51e  | 0002 | 4=4 S 100               | C4:8EAA
51f  | 0002 | 4=5 S 100               | C4:8ED9
51g  | 0002 | 4=6 S 100               | C4:8EFF
51h  | 0002 | 4=7 S 100               | C4:8FB0
51i  | 0002 | 4=8 S 100               | C4:8FD6
52   | 0002 | 4=1 S 60 S52 100        |
53   | 0004 | S 1500                  |
54   | 0033 | S 100                   |
55   | 011F | 4=0 S 200               | C4:AF23
56   | 0000 | S 300                   | C4:A120
57   | 0137 | S 200                   |
58   | +03 0400 0 0 | 2400            | C4:97B6
59   | 00C9 | S 200                   |
60   | 0137 | S 500                   | C4:6169
61   | 00C9 | S 30                    |
62   | 00C9 | S 60                    |
63   | 0002 | S 100                   |
64   | 00FA | S 500                   | C4:9DA4
65   | 0097 | S 60                    |
66   | 0038 | S 60                    |
67   | 014B | S 60                    |
68   | 0002 | S 300                   | C4:A22E
69   | 0002 | S 300                   | C4:A22E
70   | 00FA | S 200                   |
71   | 00ED | S 300                   |
72   | 0114 | S 900 | C4:A3B0
73   | 00A8 | S 60                    |
74   | 00A8 | S 700                   | C4:A5F0,C4:A63A
75   | 009E | 4=0 S 500               | C4:A8B3
76   | 0097 | S 200                   |
77   | 0097 | S 500                   | C4:AC73
78   | 005D | S 60                    |
79   | 014B | S 60                    |
80   | +04 0401 184 83 0 0 | 200          |
81   | 0072 | 4=0 S 100 4=1 500 4=3 60 | C4:B1F5
82   | 0072 | S 500                   |
83   | 00ED | 4=0 S 100 4=1 200       | C4:B4DE
84   | 0097 | S 60                    |
85   | 015C | S 100                   |
86   | 0097 | S 1200 | C4:B867
87   | 00A8 | S 200                   | C4:B94A
88   | 00A8 | S 100                   | C4:47A6
89   | 0021 | S 60                    |
90   | 0002 | 4=0 S 500 4=2 60        | C4:BB13
91   | 0002 | S 900                   | C4:BC72
92   | 0013 | 4=0 S 200 4=1 700       | C4:BE3C
93   | 01C9 | S 200                   |
94   | 00ED | S 1500                  | C4:C242
95   | 00ED | S 200                   |
96   | 0137 | S 300                   | C4:C340
97   | 0002 | S 600                   |
98   | 0033 | S 60                    |
99   | 0002 | 4=0 S 300 4=1 300 x600 | C4:C912
100  | 00ED | S 300                   |
101  | 00ED | 4=0 S 100 4=1 30        | C4:4058
102  | 00ED | S 100 S102 200          |
103  | +06 0400 0 0 | 1200            | C4:D4FF,C4:D5D6,C4:D828     it goes on with scene 104
104  | +07 0400 56 162 112 16 | 600          | C4:D828
105  | 0137 | S 300                   | C4:D8DE
106  | 01B8 | S 1200                  | C4:DBBB
107  | 01B8 | S 500                   | C4:DDFA
108  | 01C9 | S 400                   | C4:DEE4
109  | 01B8 | S 400                   |
110  | 01C9 | S 400                   | C4:E08E
111  | 014B | 4=0 S 100 4=1 100       | C4:E147
112  | 0114 | S 100 4=1 200 4=2 60    | C4:E380
113  | 005D | S 60                    |
114  | 0038 | 4=0 S 30 4=1 30 4=2 30 4=3 60 | C4:E50D
115  | 0033 | S 100                   |
116  | 010D | S 300                   |
117  | 01C9 | S 100                   |
118  | 01C9 | S 700                   | C4:EB34
119  | 01C9 | S 100 4=1 60            | C4:EB9A
120  | 01C9 | S 300                   | C4:ECA4
121  | 0013 | S 300 3=1 60            | C4:ED68
122  | 0038 | S 100                   |
123  | 0021 | S 300 4=1 60            | C4:EEBA
124  | 0021 | S 200                   | C4:F04A
125  | 0073 | S 60                    |
126  | 016A | S 60                    |
127  | 00ED | res=48 1=161 S 900      |
128  | 01B8 | S 400                   | C4:F144
129  | 00ED | S 60                    |
130  | +11 0401 51 145 100 0 | 1200         | C4:F3A8,C4:F4DD
131  | 0038 | S 60                    |
132  | +12 0400 56 161 176 32 | 500          | C4:F687
133  | 0028 | 4=3 S 30                |
134  | 00FA | S 60                    |
135  | 01B8 | S 60                    |
136  | 00ED | S 700                   | C4:F9EE
137  | 0002 | S 60                    |
138  | 0081 | res=3 S 30              |
139  | 01FC | S 100                   | C4:4419
140  | 0038 | S 200                   |
141  | 00FA | S 60                    |
"""


def number(n):
    """An operand of the script commands"""
    return bytes((0, n)) if n < 256 else b"\x01" + n.to_bytes(2, "little")


def steps(words, scene):
    out, frames = b"", 0
    for w in words.split():
        if w[0] == "S":
            out += bytes((0x0F, 0, int(w[1:] or scene)))
        elif "=" in w:
            cell, value = w.split("=")
            out += bytes((1, 0xC1, CELLS[cell])) + number(int(value)) + b"\xFF"
        elif w[0] == "x":
            frames += int(w[1:])
        else:
            frames += int(w)
            out += b"\x13" + number(int(w))
    return out, frames


def jobs(job, rom, entries):
    """entries: {map: [(x, y, direction)]}"""
    for line in PLAYS.strip().split("\n"):
        name, where, words, must = (p.strip() for p in line.split("|"))
        scene = int(name.rstrip("bcdefghi"))
        routine = rom[TABLE + 2 * scene] | rom[TABLE + 2 * scene + 1] << 8
        require = [{"exec": "C4:%04X" % routine}] + [{"exec": a} for a in must.split(" ")[0].split(",") if a]
        if where[0] == "+":
            event, m, x, y, *flight = where[1:].split()
            cells = [(25, int(event, 16))] + ([(24, 1), (21, int(flight[0])), (22, int(flight[1]))] if flight else [])
            action = {"script": "".join("01C0%02X00%02XFF" % c for c in cells), "warp": m, "at": [int(x), int(y)], "face": 0}
            frames = 200 + int(words)
        else:
            x, y, face = entries.get(int(where, 16), [(12, 12, 2)])[0]
            script, frames = steps(words, scene)
            action = {"warp": where, "at": [x, y], "face": face & 3, "then": script.hex().upper()}
            frames += 200
            require.insert(0, {"map": where})
        yield job("scene_%03d%s" % (scene, name[len(str(scene)):]), action, frames, require)
