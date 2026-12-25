"""How the persons and the player of a map go, done once more from the rules of docs/actor.md; used by actorview.py walk.

A Walk keeps its own copy of the 48 records. From one frame to the next it gets only what comes from outside: the buttons, the flags, the random
numbers, and what scripts have changed in the records between two frames. Everything else follows from the frame before, so a fault stays and grows.
The records of kinds that are not done here (all but the player, $0C, and the persons, $0D), and records on slopes and stairs, are taken from the game.
"""
RECORD, RECORDS, PLAYER = 80, 48, 4
KIND, XF, X, YF, Y, HEIGHT, POSE, DRAW, STEP, MOVE, COVER, NUMBER, DIRECTION, STEPS, SPEED = 0, 1, 2, 4, 5, 7, 12, 13, 14, 15, 16, 17, 20, 23, 25
WALK, WAIT, STATE, FOLLOWS, ASIDE, MOVING, TARGET_X, TARGET_Y, GROUND, ANIMATION, ANIMATION_STEP, ANIMATION_WAIT, TURN, FLOAT_TIME = \
    0x1D, 0x1F, 0x21, 0x23, 0x35, 0x36, 0x39, 0x3B, 0x3D, 0x48, 0x49, 0x4A, 0x4B, 0x4C
AWAY, SHADOW, STANDS, PUSHED, ASIDE_BIT = 4, 0x10, 0x20, 0x40, 0x80                                             # drawFlags
MOVES, TO_PLACE, MIRROR, CENTRE_X, CENTRE_Y, HALF = 1, 2, 4, 8, 0x10, 0x40                                          # stepFlags
UPPER, NOT, THROUGH, POSE_SET, FLOATS, ANIMATED = 1, 2, 0x10, 0x20, 0x40, 0x80                                  # moveFlags
NO_WALLS, THROUGH_3 = 2, 8                                                                                      # coverFlags
SLOPES = range(5, 12)
COMPARED = ((XF, 3, "x"), (YF, 3, "y"), (DIRECTION, 1, "direction"), (MOVING, 1, "moving"), (GROUND, 1, "ground"), (WALK, 1, "step of the walk"),
            (WAIT, 1, "wait"), (STATE, 1, "state"), (POSE, 1, "pose"), (ASIDE, 1, "pushed to"), (STEP, 1, "stepFlags"), (HEIGHT, 1, "height"), (ANIMATION, 3, "animation"))


class HandedOver(Exception):
    """The game does something here that is not done in this file."""


class Walk:
    def __init__(self, tables, records, outside):
        """tables: Person_StepFrames, Object_FloatHeights, Animations, Animation_Steps as bytes."""
        self.t, self.r = tables, bytearray(records)
        self.take_player(outside)

    def take_player(self, o):
        """The cells of the player's step that are kept from frame to frame, from the game."""
        self.centre = [o["centre_x"] << 8 | o["moved_x"], o["centre_y"] << 8 | o["moved_y"]]
        self.left, self.step, self.held = o["left"], o["step"], o["held"]

    # -- the records
    def b(self, n, f):
        return self.r[RECORD * n + f]

    def put(self, n, f, v):
        self.r[RECORD * n + f] = v & 0xFF

    def w(self, n, f):
        return int.from_bytes(self.r[RECORD * n + f:][:2], "little")

    def put_w(self, n, f, v):
        self.r[RECORD * n + f:RECORD * n + f + 2] = (v & 0xFFFF).to_bytes(2, "little")

    def add(self, n, f, v):
        """Adds to a place with its fraction, 24 bits."""
        at = RECORD * n + f
        self.r[at:at + 3] = (int.from_bytes(self.r[at:at + 3], "little") + v & 0xFFFFFF).to_bytes(3, "little")

    def set_bits(self, n, f, on=0, off=0):
        self.put(n, f, self.b(n, f) & ~off | on)

    # -- a frame
    def frame(self, o, after):
        """o: what comes from outside; after: the records of the game at the end of the frame, for what is not done here. Returns {slot: why taken}."""
        self.o, taken = o, {}
        self.solid = [n for n in range(PLAYER, RECORDS) if 0x0C <= self.b(n, KIND) < 0x13 and not self.b(n, HEIGHT)]
        self.camera = [o["camera_x"], o["camera_y"]]
        at = RECORD * PLAYER
        keep = bytes(self.r[at:at + RECORD])
        try:
            self.control()
        except HandedOver as e:
            self.r[at:at + RECORD] = keep             # whom the player pushed stays pushed
            self.take_player(o["end"])
            taken[PLAYER] = str(e)
        self.r[:RECORD * PLAYER] = after[:RECORD * PLAYER]
        for n, turned in o["let_go"].items():             # Window_Close, called in the records before the persons
            self.r[RECORD * n + DIRECTION] = turned
            self.r[RECORD * n + POSE] = 4 * turned + 1
            self.r[RECORD * n + MOVE] &= 0xFD
        for n in range(PLAYER, RECORDS):
            at, kind = RECORD * n, after[RECORD * n]
            before = bytes(self.r[at:at + RECORD])
            if n in taken or kind != self.b(n, KIND) or kind not in (0x0C, 0x0D) or (kind == 0x0C) != (n == PLAYER):
                self.r[at:at + RECORD] = after[at:at + RECORD]
                if kind in (0x0C, 0x0D):
                    taken.setdefault(n, "it was made or changed in the frame")
                continue
            try:
                (self.player if kind == 0x0C else self.person)(n)
            except HandedOver as e:
                self.r[at:at + RECORD] = after[at:at + RECORD]
                taken[n] = str(e)
                continue
            fields = {k for f, size, _w in COMPARED for k in range(f, f + size)} | {DRAW, STEP, MOVE, HEIGHT, ANIMATION, ANIMATION_STEP, ANIMATION_WAIT}
            for k in range(RECORD):                       # what is not followed: priorities, place of the tiles
                if k not in fields and before[k] == self.r[at + k]:
                    self.r[at + k] = after[at + k]
            self.set_bits(n, STEP, on=after[at + STEP] & MIRROR, off=MIRROR)
        return taken

    # -- the ground
    def kind_of(self, column, row):
        return self.o["kinds"][self.o["width"] * row + column & 0xFFF] & 0x7F

    def ahead(self, n):
        x, y, d = self.w(n, X), self.w(n, Y), self.b(n, DIRECTION)
        if d > 3:
            raise HandedOver("a direction above 3")
        x, y = ((x, y - 8), (x + 16, y), (x, y + 16), (x - 8, y))[d]
        return (x & 0xFFFF) >> 3, (y & 0xFFFF) >> 3, d

    def beyond(self, x8, y8):
        c, r = x8 >> 1 & 0xFF, y8 >> 1 & 0xFF
        return c & 0x80 or c >= self.o["width"] or r - 1 & 0x80 or r >= self.o["height"]

    def closed(self, n):
        """Person_CheckGround."""
        x8, y8, d = self.ahead(n)
        if self.b(n, COVER) & NO_WALLS:
            return False
        if self.beyond(x8, y8):
            return True
        if self.b(n, MOVE) & THROUGH:
            return False
        first, level = 0x20 if self.b(n, STEPS) in (2, 3) else 0x1F, 0x0E + (self.b(n, MOVE) & UPPER)
        cells = [(x8 >> 1, y8 >> 1)]
        if not d & 1 and x8 & 1:
            cells.append((cells[0][0] + 1, cells[0][1]))
        if d & 1 and y8 & 1:
            cells.append((cells[0][0], cells[0][1] + 1))
        return any(k >= first or k == level for k in (self.kind_of(*c) for c in cells))

    def player_closed(self, n):
        """Player_CheckGround: (closed, which of two cells is, x and y in steps of 8 pixels)."""
        x8, y8, d = self.ahead(n)
        if self.beyond(x8, y8):
            return True, 0, x8, y8
        free, level = 0x22 if self.b(n, HEIGHT) else 0, 0x0E + (self.b(n, MOVE) & UPPER)

        def shut(c, r):
            k = self.kind_of(c, r)
            return k != free and (k >= 0x20 or k == level)
        c, r = x8 >> 1, y8 >> 1
        first = shut(c, r)
        if not x8 & 1 and not y8 & 1:
            return first, 0, x8, y8
        if x8 & 1 and not d & 1:
            y8, c = y8 & ~1, c + 1
        if y8 & 1 and d & 1:
            x8, r = x8 & ~1, r + 1
        second = shut(c, r)
        return first or second, 0 if first and second else 1 if first else 2, x8, y8

    def in_way(self, n):
        """Person_FindInWay: the slot of the one in the way, or None."""
        d, x, y = self.b(n, DIRECTION), self.w(n, X), self.w(n, Y)
        if d & 1 and self.b(n, GROUND) in range(5, 11):
            raise HandedOver("a slope")
        if d > 3:
            raise HandedOver("a direction above 3")
        ax, ay = ((x, y - 8), (x + 8, y), (x, y + 8), (x - 8, y))[d]
        ax, ay = ax & 0xFFFF, ay & 0xFFFF
        for m in self.solid:
            mx, my = self.w(m, X), self.w(m, Y)
            if m == n or m != PLAYER and (mx, my) == (x, y):
                continue
            if (ax + 16 & 0xFFFF) <= mx or (mx + 16 & 0xFFFF) <= ax:
                continue
            if my >= (ay + 16 & 0xFFFF) or (my + 15 & 0xFFFF) < ay:
                continue
            return None if self.b(n, COVER) & THROUGH_3 and self.b(m, STEPS) == 3 else m
        return None

    def on_ground(self, n):
        """Ground_ActOnObject and the same for the player, as far as it moves someone."""
        if n != PLAYER and self.b(n, HEIGHT) >= 0x20:
            return None
        c, r = (self.w(n, X) + 8 & 0xFFFF) >> 4, (self.w(n, Y) + 8 & 0xFFFF) >> 4
        if n != PLAYER and (c >= self.o["width"] or r >= self.o["height"]):
            return None
        k = self.kind_of(c, r)
        if k >= 0x1F:
            return None
        if k in SLOPES or self.b(n, GROUND) in SLOPES:
            raise HandedOver("a slope or stairs")
        if k in (0x0C, 0x0D):
            self.set_bits(n, MOVE, on=k & 1, off=1)
        self.put(n, GROUND, k)
        return c, r, k

    # -- the player
    def control(self):
        """Player_Control with Map_MovePlayer and Map_PlaceCamera, as far as they move the player."""
        o, n = self.o, PLAYER
        if o["window"] & 0x14:
            raise HandedOver("a script holds the player")
        if o["scene"] & 4:
            return
        if self.b(n, KIND) != 0x0C:
            raise HandedOver("no player")
        buttons, new = o["buttons"] & ~o["ignored"] & 0xFFFF, False
        if not o["script"] & 4:
            if not o["script"] & 1 and o["window"] & 3:
                self.held = buttons
                self.on_ground(n)
                return
            new = not self.left
        if o["pressed"] & (o["yes"] | o["menu"]):
            raise HandedOver("a button for yes or the menu")
        if new:
            self.held = buttons
            if buttons & 0xF00:
                self.left = 8
                high = buttons >> 8
                for bit, off, d in ((8, 0xFC, 0), (4, 0xFC, 2), (2, 0xF3, 3), (1, 0xF3, 1)):
                    if high & bit:
                        high &= off
                        break
                self.put(n, DIRECTION, d)
                buttons = high << 8 | buttons & 0xFF
                self.step = self.held = buttons
                m, free = self.in_way(n), False
                if m is not None:
                    if self.b(m, STEPS) in (1, 3) and self.b(m, GROUND) not in range(5, 11):
                        if not self.b(m, DRAW) & 0x80:
                            self.put(m, ASIDE, d ^ 1)
                        self.set_bits(m, DRAW, on=PUSHED)
                else:
                    shut, which, x8, y8 = self.player_closed(n)
                    free = not shut
                    if shut and which and x8 & 1:
                        buttons |= which << 8
                        self.step, free = buttons, True
                    elif shut and which and y8 & 1:
                        buttons |= which << 10
                        self.step, free = buttons, True
                if not free:
                    self.left, buttons = 0, buttons & 0xF0FF
                self.put(n, MOVING, 1)
        else:
            buttons = self.step
        speed = [o["speed_x"], o["speed_y"]]
        if self.b(n, STEP) & HALF:
            speed = [v >> 1 for v in speed]
        elif o["fast"]:
            speed = [v << 1 for v in speed]
        if not o["script"] & 4:
            at = self.on_ground(n)
            if at and at[2] == 0x13:
                speed = self.slow(at, buttons, speed)
        if self.b(n, DRAW) & STANDS:
            self.held = buttons
            return
        if buttons & 0xF00:
            self.left = self.left - (speed[0] >> 8) & 0xFF
            y, x, bottom, right = self.w(n, Y), self.w(n, X), 16 * o["height"] - 0x70, 16 * o["width"] - 0x80
            if buttons & 0x800:
                self.go(n, YF, 1, CENTRE_Y, 0x81 <= y <= bottom, -speed[1])
            elif buttons & 0x400:
                self.go(n, YF, 1, CENTRE_Y, 0x80 <= y < bottom, speed[1])
            if buttons & 0x200:
                self.go(n, XF, 0, CENTRE_X, 0x71 <= x <= right, -speed[0])
            elif buttons & 0x100:
                self.go(n, XF, 0, CENTRE_X, 0x70 <= x < right, speed[0])

    def go(self, n, field, axis, bit, middle, by):
        """The player stays in the middle and the ground goes, or the other way round."""
        if middle:
            self.set_bits(n, STEP, on=bit)
            self.centre[axis] = self.centre[axis] + by & 0xFFFFFF
        else:
            self.set_bits(n, STEP, off=bit)
            self.add(n, field, by)

    def slow(self, at, buttons, speed):
        """Ground_HalveSpeed. Where y divides by 16 the game comes to the shifts with 8-bit A: they halve only the fraction."""
        if self.w(PLAYER, Y) + 8 & 15:
            return [v >> 1 for v in speed]
        if buttons & 0xC00:
            k = self.kind_of(at[0], at[1] + (-1 if buttons & 0x800 else 1))
            if k >= 0x20 or k == 0x13:
                return [v & 0xFF00 | (v & 0xFF) >> 1 for v in speed]
        return speed

    def player(self, n):
        """Player_Run."""
        o = self.o
        if not o["script"] & 1 and o["window"] & 3:
            self.held &= 0xF0FF
        for bit, field, axis in ((CENTRE_X, X, 0), (CENTRE_Y, Y, 1)):
            if self.b(n, STEP) & bit:
                self.put_w(n, field, self.centre[axis] >> 8)
        move = self.b(n, MOVE)
        if move & POSE_SET:
            return
        if move & FLOATS:
            if self.w(n, FLOAT_TIME):
                raise HandedOver("the player floats for a time")
            self.floats(n)
            return
        self.put(n, WAIT, self.b(n, WAIT) + 1)
        if self.b(n, WAIT) >= (3 if o["fast"] else 6):
            self.put(n, WAIT, 0)
            self.put(n, WALK, self.b(n, WALK) + 1 & 3)
        if not self.held & 0xF00:
            self.put(n, WALK, 1)
        d = self.b(n, DIRECTION)
        if self.b(n, STEP) & HALF:
            d = self.b(n, ASIDE)
        elif self.b(n, GROUND) == 0x13:
            self.put(n, POSE, 0x20 + (self.b(n, WALK) >> 1 & 1))
            return
        self.put(n, POSE, (d & 3) * 4 + self.b(n, WALK))

    def floats(self, n):
        k = self.o["frame"] & 31
        self.put(n, HEIGHT, self.t["Object_FloatHeights"][k])
        self.put(n, POSE, 2 * self.b(n, DIRECTION) + 0x10 + (k >= 16))

    # -- a person
    def person(self, n):
        """Person_Run."""
        if not self.b(n, MOVE) & NOT and not self.b(n, DRAW) & STANDS:
            self.put(n, MOVING, 0)
            if self.b(n, DRAW) & ASIDE_BIT:
                self.aside(n)
            else:
                kind = self.b(n, STEPS)
                if kind > 3:
                    raise HandedOver("steps %d" % kind)
                (lambda _n: None, self.wander, self.to_target, self.follow)[kind](n)
            if self.b(n, STEP) & MOVES:
                if self.b(n, WAIT):
                    self.put(n, WAIT, self.b(n, WAIT) - 1)
                else:
                    k = (self.w(n, SPEED) * 4 & 0xFFFF) >> 8
                    if not 1 <= k <= len(self.t["Person_StepFrames"]):
                        raise HandedOver("a speed outside the table")
                    self.put(n, WAIT, self.t["Person_StepFrames"][k - 1])
                    self.put(n, WALK, self.b(n, WALK) + 1 & 3)
        self.on_ground(n)
        self.set_bits(n, STEP, off=MOVES)
        x, y = self.w(n, X) - self.camera[0], self.w(n, Y) - self.b(n, HEIGHT) - self.camera[1]
        if (x + 0x20 & 0xFFFF) >= 0x120 or (y + 0x30 & 0xFFFF) >= 0x120:
            self.set_bits(n, DRAW, on=AWAY, off=PUSHED)
            return
        self.pose(n)
        self.set_bits(n, DRAW, off=AWAY | PUSHED)

    def pose(self, n):
        if self.b(n, MOVE) & ANIMATED:
            if self.b(n, ANIMATION_WAIT):
                self.put(n, ANIMATION_WAIT, self.b(n, ANIMATION_WAIT) - 1)
                return
            start = int.from_bytes(self.t["Animations"][2 * self.b(n, ANIMATION):][:2], "little")
            at = start + 4 * self.b(n, ANIMATION_STEP)
            pose, much = (int.from_bytes(self.t["Animation_Steps"][at + k:at + k + 2], "little") for k in (0, 2))
            if pose == 0xFFFE:
                self.put(n, ANIMATION_STEP, much)
                return
            if pose != 0xFFFF:
                self.put(n, ANIMATION_WAIT, much)
                self.put(n, POSE, pose)
                self.put(n, ANIMATION_STEP, self.b(n, ANIMATION_STEP) + 1)
                return
            much &= 0xFF
            if much < 0x80:
                self.put(n, DIRECTION, much)
                self.put(n, POSE, (much + self.b(n, TURN) & 3) * 4 + 1)
                much = 0
            self.put(n, ANIMATION, much)
            self.put(n, WALK, 1)
            self.set_bits(n, MOVE, off=ANIMATED)
        if self.b(n, MOVE) & FLOATS:
            self.floats(n)
        elif self.b(n, STEPS) and self.b(n, ANIMATION) != 0xFF:
            self.put(n, POSE, (self.b(n, DIRECTION) + self.b(n, TURN) & 3) * 4 + self.b(n, WALK))

    def by_speed(self, n):
        d, v = self.b(n, DIRECTION), self.w(n, SPEED)
        if d > 3:
            raise HandedOver("a direction above 3")
        self.add(n, XF if d & 1 else YF, v if d in (1, 2) else -v)

    def aside(self, n):
        """Person_StepAside."""
        d = self.b(n, ASIDE)
        if not self.w(n, X if d & 1 else Y) & 7:
            if not self.b(n, DRAW) & PUSHED:
                self.set_bits(n, DRAW, off=PUSHED | ASIDE_BIT)
                self.put(n, STATE, 0)
                return
            self.set_bits(n, DRAW, off=PUSHED)
            if self.closed(n) or self.in_way(n) is not None:
                self.set_bits(n, STEP, on=MOVES)
                if not self.o["frame"] & 15:
                    self.put(n, ASIDE, d + 1 & 3)
                    self.put(n, DIRECTION, d + 1 & 3)
                return
        self.set_bits(n, STEP, on=MOVES)
        self.put(n, MOVING, 1)
        self.put(n, DIRECTION, d)
        self.put_w(n, X if d & 1 else Y, self.w(n, X if d & 1 else Y) + (1 if d in (1, 2) else -1))

    def wander(self, n):
        """Person_StepWander."""
        if not self.w(n, X if self.b(n, DIRECTION) & 1 else Y) & 7:
            choose = not self.b(n, STATE)
            if not choose:
                self.put(n, STATE, self.b(n, STATE) - 1)
                if self.b(n, DRAW) & PUSHED:
                    self.set_bits(n, DRAW, on=ASIDE_BIT, off=PUSHED)
                    self.put(n, DIRECTION, self.b(n, ASIDE))
                    return
                if self.closed(n) or self.in_way(n) is not None:
                    if self.o["frame"] & 31:
                        return
                    choose = True
            if choose:
                got = self.o["random"].get(n)
                if not got:
                    raise AssertionError("the game drew no random number here")
                self.put(n, STATE, got[0] & 0x3F)
                self.put(n, DIRECTION, got[1] & 3)
                return
        self.set_bits(n, STEP, on=MOVES)
        self.put(n, MOVING, 1)
        self.by_speed(n)

    def to_target(self, n):
        """Person_StepToTarget."""
        if not self.b(n, STEP) & TO_PLACE:
            return
        if not self.w(n, X) & 7 and not self.w(n, Y) & 7:
            state = self.b(n, STATE)
            if state > 3:
                raise HandedOver("a state above 3")
            if (self.first_x, self.first_y, self.round_x, self.round_y)[state](n):
                self.put(n, MOVING, 3)
                return
            m = None if self.o["window"] & 4 else self.in_way(n)
            if m is not None:
                self.set_bits(n, STEP, on=MOVES)
                if m != PLAYER and self.b(n, STEPS) == 2 and self.b(m, STEPS) == 1 and self.b(m, GROUND) not in range(5, 11):
                    if not self.b(m, DRAW) & 0x80:
                        self.put(m, DIRECTION, self.b(n, DIRECTION) ^ 1)
                        self.put(m, ASIDE, self.b(n, DIRECTION) ^ 1)
                    self.set_bits(m, DRAW, on=PUSHED)
                self.put(n, MOVING, 3)
                return
        self.set_bits(n, STEP, on=MOVES)
        self.put(n, MOVING, 1)
        self.by_speed(n)

    def away(self, n):
        """How far the target is, and the directions there along x and y."""
        dx, dy = self.w(n, X) - self.w(n, TARGET_X) & 0xFFFF, self.w(n, Y) - self.w(n, TARGET_Y) & 0xFFFF
        return dx, dy, 1 if dx & 0x8000 else 3, 2 if dy & 0x8000 else 0

    def go_round(self, n, state):
        self.put(n, STATE, state)
        self.put(n, DIRECTION, self.b(n, DIRECTION) + 1 & 3)
        return True

    def along(self, n, other, my_way, other_way, other_state, round_mine, round_other):
        self.put(n, DIRECTION, my_way)
        if not self.closed(n):
            return False
        if not other:
            return self.go_round(n, round_other)
        self.put(n, DIRECTION, other_way)
        if self.closed(n):
            return self.go_round(n, round_mine)
        self.put(n, STATE, other_state)
        return True

    def first_x(self, n):
        dx, dy, wx, wy = self.away(n)
        if not dx and not dy:
            self.set_bits(n, STEP, off=TO_PLACE)
            return True
        if not dx:
            if self.b(n, GROUND) in range(5, 11):
                return self.go_round(n, 2)
            self.put(n, STATE, 1)
            return True
        return self.along(n, dy, wx, wy, 1, 2, 3)

    def first_y(self, n):
        dx, dy, wx, wy = self.away(n)
        if not dx and not dy:
            self.set_bits(n, STEP, off=TO_PLACE)
            return True
        if not dy:
            self.put(n, STATE, 0)
            return True
        return self.along(n, dx, wy, wx, 0, 3, 2)

    def round_(self, n, way, then):
        d = self.b(n, DIRECTION)
        self.put(n, DIRECTION, way)
        shut = self.closed(n)
        self.put(n, DIRECTION, d)
        if not shut:
            self.put(n, STATE, then)
            return True
        if self.closed(n):
            self.put(n, DIRECTION, d + 2 & 3)
        return False

    def round_x(self, n):
        return False if self.b(n, GROUND) in range(5, 11) else self.round_(n, self.away(n)[3], 1)

    def round_y(self, n):
        return self.round_(n, self.away(n)[2], 0)

    def follow(self, n):
        """Person_StepFollow."""
        if self.b(n, DRAW) & PUSHED and not self.w(n, X) & 7 and not self.w(n, Y) & 7:
            self.set_bits(n, DRAW, on=ASIDE_BIT, off=PUSHED)
            self.put(n, DIRECTION, self.b(n, ASIDE))
            return
        self.set_bits(n, STEP, on=TO_PLACE)
        if self.b(n, FOLLOWS) != self.b(n, NUMBER):
            m = (self.o["numbers"][self.b(n, FOLLOWS)] - 0x2000) // RECORD
            if not 0 <= m < RECORDS:
                raise HandedOver("it follows nobody")
            self.put_w(n, TARGET_X, self.w(m, X) & 0xFFF8)
            self.put_w(n, TARGET_Y, self.w(m, Y) & 0xFFF8)
        self.to_target(n)
