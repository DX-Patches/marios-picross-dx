"""Mario's gameplay portrait: one material per cell's white on the game's own tiles, per pose.

Where a cell's whites hold two materials, an overlay sprite paints the smaller set.
"""

from collections import Counter, deque

from rombuild import tile_bytes

# (bank, address) of each pose's 512-byte block: sprite tiles 128..136, then BG tiles 137..159
POSES = {
    "normal": (0x06, 0x4800),
    "worried": (0x08, 0x5800),
    "thumbs": (0x08, 0x5A00),
    "helmet": (0x08, 0x5C00),
    "howto": (0x07, 0x4800),  # How to Play's talking face
}
TILE_IDS = [
    [137, 138, 139, 140, 141, 126],
    [142, 143, 144, 145, 146, 147],
    [148, 149, 150, 151, 152, 153],
    [154, 155, 156, 157, 158, 159],
]
MAP_ROW, MAP_COL = 1, 1
W, H = 48, 32
ART_H = 30  # rows 30..31 are the timer box's top edge

# white regions (4-connected, in scan order) that are helmet/shirt or glove/eyes; the rest is skin
KHAKI_REGIONS = {
    "normal": {0, 1, 2, 3, 4, 6, 7, 10, 12, 16, 17, 18, 31},
    "worried": {0, 1, 2, 3, 4, 7, 8, 9, 11, 15, 16, 17, 30},
    "thumbs": {0, 1, 2, 3, 4, 6, 8, 9, 14, 15},
    "helmet": {0, 1, 2, 3, 4, 5, 7, 9, 10},
    "howto": {0, 1, 2, 3, 4, 6, 9, 10, 16, 17},
}
# the low left fist around the chisel is his right glove, not shirt: normal 27-30, 33; worried 26-29, 32.
# The chisel tip is steel: normal 21, 23-25; worried 20, 22-24.
WHITE_REGIONS = {
    "normal": {13, 14, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 32, 33, 34},
    "worried": {12, 13, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 31, 32, 33},
    "thumbs": {10, 11, 12, 13},
    "helmet": {11, 13, 14, 15, 16},
    "howto": {11, 12, 14},
}
# the far eye: a white catchlight where the original has light gray, and tan beside it where it has dark gray
PAINTED = {pose: {(26, 12): "WHITE", (27, 11): "TAN"} for pose in ("normal", "worried", "howto")}
# time up's cheek needs an overlay in (3,0), which has no slot; (3,3)'s tile arrives one chunk later
CELL_CARRIED = {("helmet", (3, 0)): (3, 3)}

INK = "#181010"
DARK = "#7c4c2c"
LIGHT = "#e0b078"
HELMETS = {"khaki": "#f8d050", "red": "#e83828"}
SKIN = "#ffd0a0"
WHITE = "#ffffff"

BG_PAL = {"WHITE": 2, "SKIN": 6, "KHAKI": 7}  # BG2 also colors the timer box under the portrait
OVERLAY_INDEX = {"SKIN": 1, "KHAKI": 2, "TAN": 2, "WHITE": 3}
LID_PAL, OVERLAY_PAL = 5, 6
# the sweat drops under 3:00 (OBP1 tile $74) in Picross 2 DX's sweat-puff blue; its white and ink match
# palette 4, because the pause menu's U shares the tile index
SWEAT_TILE, SWEAT_PAL = 0x74, 7
SWEAT = ("#ffffff", "#b0c0d8", "#b0c0d8", "#181008")
# the talking mouth (OBP0 tile $7F): skin chin and lower lip, red tongue. OBJ3 is free in play.
MOUTH_TILE, MOUTH_PAL = 0x7F, 3
TONGUE = "#6a0011"
MOUTH_TILE_ROM = tuple(bank * 0x4000 + 0x07F0 for bank in (0x06, 0x07, 0x08))
# the tile's shading on the chin and lower lip shares the tongue's index; these pixels (x, y) become skin
CHIN_PX = ((1, 2), (0, 4), (0, 5), (1, 5), (5, 5))
# the backdrop-colored gap inside the hair tuft by his ear is filled solid dark brown in every face;
# time up (helmet) draws the tuft lower, the others at (10, 16)
TUFT_SEEDS = {"helmet": (11, 25)}
# near-copies of four faces (28 of 32 tiles equal) that other puzzle screens load; their tufts need the fill too
TUFT_COPIES = {
    (0x08, 0x4800): "normal",
    (0x06, 0x7000): "worried",
    (0x06, 0x7200): "thumbs",
    (0x06, 0x7400): "helmet",
}
FIRST_SLOT = 27  # the game's gameplay sprites stay in slots 0..26
# no game sprite uses OBJ2 in play; under OBP0 its index 2 is tan, so a cell with tan details takes it instead
TAN_PAL = 2
HASH_BYTES = 14  # rows 0..6; the timer redraws row 7 of the bottom row


def tile_hash(data):
    """rlca / add over rows 0..6, as the engine computes it."""
    h = 0
    for b in data[:HASH_BYTES]:
        h = ((((h << 1) | (h >> 7)) & 0xFF) + b) & 0xFF
    return h


def tile_px(data):
    return [
        [((data[2 * y] >> (7 - x)) & 1) | (((data[2 * y + 1] >> (7 - x)) & 1) << 1) for x in range(8)]
        for y in range(8)
    ]


def pose_tiles(rom, pose):
    bank, addr = POSES[pose]
    base = bank * 0x4000 + addr - 0x4000
    return {t: rom[base + (t - 128) * 16: base + (t - 127) * 16] for t in range(128, 160)}


def pose_grid(tiles):
    g = [[0] * W for _ in range(H)]
    for r, row in enumerate(TILE_IDS):
        for c, t in enumerate(row):
            if t < 128:
                continue
            px = tile_px(tiles[t])
            for y in range(8):
                g[r * 8 + y][c * 8:c * 8 + 8] = px[y]
    return g


def fill_tufts(rom):
    """The ROM with each face's tuft gap drawn dark (shade 2), in its own pose block."""
    rom = bytearray(rom)
    blocks = [(pose, where) for pose, where in POSES.items()] + [(pose, where) for where, pose in TUFT_COPIES.items()]

    for pose, (bank, addr) in blocks:
        base = bank * 0x4000 + addr - 0x4000
        g = pose_grid({t: rom[base + (t - 128) * 16: base + (t - 127) * 16] for t in range(128, 160)})
        x0, y0 = TUFT_SEEDS.get(pose, (10, 16))
        if g[y0][x0] != 0:
            continue

        gap, q = {(x0, y0)}, deque([(x0, y0)])
        while q:
            cx, cy = q.popleft()
            for n in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if 0 <= n[0] < W and 0 <= n[1] < ART_H and g[n[1]][n[0]] == 0 and n not in gap:
                    gap.add(n)
                    q.append(n)

        assert len(gap) < 16, f"{pose}: tuft gap leaks ({len(gap)} px)"

        for x, y in gap:
            g[y][x] = 2
        for r, c in {(y // 8, x // 8) for x, y in gap}:
            t = TILE_IDS[r][c]
            rom[base + (t - 128) * 16: base + (t - 127) * 16] = tile_bytes(
                [g[r * 8 + y][c * 8:c * 8 + 8] for y in range(8)]
            )

    return bytes(rom)


def clear_chins(rom):
    """The ROM with the talking mouth's chin shading drawn as skin, so only the tongue is red."""
    rom = bytearray(rom)
    for base in MOUTH_TILE_ROM:
        px = tile_px(rom[base:base + 16])
        for x, y in CHIN_PX:
            assert px[y][x] == 2
            px[y][x] = 1
        rom[base:base + 16] = tile_bytes(px)
    return bytes(rom)


def white_regions(g):
    label = {}
    count = 0
    for y in range(ART_H):
        for x in range(W):
            if g[y][x] != 1 or (x, y) in label:
                continue

            q = deque([(x, y)])
            label[(x, y)] = count
            while q:
                cx, cy = q.popleft()
                for n in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= n[0] < W and 0 <= n[1] < ART_H and g[n[1]][n[0]] == 1 and n not in label:
                        label[n] = count
                        q.append(n)

            count += 1

    return label


def materials(pose, g):
    """Material of every white pixel, keyed by (x, y)."""
    label = white_regions(g)
    out = {}
    for (x, y), r in label.items():
        if r in KHAKI_REGIONS[pose]:
            out[(x, y)] = "KHAKI"
        elif r in WHITE_REGIONS[pose]:
            out[(x, y)] = "WHITE"
        else:
            out[(x, y)] = "SKIN"

    out.update(PAINTED.get(pose, {}))
    return out


class Portrait:
    def __init__(self, rom, helmet="khaki"):
        self.khaki = HELMETS[helmet]
        self.poses = {}
        for pose in POSES:
            tiles = pose_tiles(rom, pose)
            g = pose_grid(tiles)
            self.poses[pose] = (tiles, g, materials(pose, g))

        self.cells = [(r, c) for r in range(4) for c in range(6) if TILE_IDS[r][c] >= 128]

        self.plan = {}  # (pose, cell) -> (bg palette, overlay tile pixels or None)
        first = {}
        for pose, (tiles, g, mat) in self.poses.items():
            for cell in self.cells:
                # a tile shared with an earlier pose keeps that pose's plan
                key = (cell, bytes(tiles[TILE_IDS[cell[0]][cell[1]]][:HASH_BYTES]))
                first.setdefault(key, self._cell_plan(g, mat, cell))
                self.plan[(pose, cell)] = first[key]

        tan = {(y // 8, x // 8) for px in PAINTED.values() for (x, y), m in px.items() if m == "TAN"}
        for (pose, cell), (_, ov) in self.plan.items():
            if cell in tan and ov:
                mat = self.poses[pose][2]
                assert all(
                    mat.get((cell[1] * 8 + x, cell[0] * 8 + y)) != "KHAKI"
                    for y in range(8) for x in range(8) if ov[y][x]
                ), f"{cell}: khaki and tan in one overlay"

        self.obj_pal = {cell: TAN_PAL if cell in tan else OVERLAY_PAL for cell in self.cells}

        self.carry = {}  # (pose, carrier cell) -> (cell it paints, overlay tile pixels)
        for (pose, cell), carrier in CELL_CARRIED.items():
            assert self.plan[(pose, carrier)][1] is None
            self.carry[(pose, carrier)] = (cell, self.plan[(pose, cell)][1])

        need = sorted(
            {key[1] for key, (_, ov) in self.plan.items() if ov and key not in CELL_CARRIED}
            | {c for _, c in self.carry}
        )
        assert len(need) <= 40 - FIRST_SLOT, f"overlay cells {need}, only {40 - FIRST_SLOT} slots"
        self.slot = {cell: FIRST_SLOT + i for i, cell in enumerate(need)}

        self.overlay_tiles = []
        self.overlay_id = {}
        for key in sorted(self.plan, key=lambda k: (k[1], list(POSES).index(k[0]))):
            ov = self.plan[key][1]
            if ov is None:
                continue
            data = tile_bytes(ov)
            if data not in self.overlay_id:
                self.overlay_id[data] = len(self.overlay_tiles)
                self.overlay_tiles.append(data)

        assert len(self.overlay_tiles) <= 64

    @staticmethod
    def _cell_plan(g, mat, cell):
        r, c = cell
        pix = [(x, y) for y in range(r * 8, r * 8 + 8) for x in range(c * 8, c * 8 + 8) if g[y][x] == 1]
        count = Counter(mat[p] for p in pix if p in mat)
        painted = [(x, y) for (x, y) in mat if g[y][x] != 1 and (y // 8, x // 8) == cell]

        main = count.most_common(1)[0][0] if count else "WHITE"
        over = None
        if len(count) > 1 or painted:
            over = [[0] * 8 for _ in range(8)]
            for (x, y) in pix + painted:
                m = mat.get((x, y))
                if m and (m != main or (x, y) in painted):
                    over[y - r * 8][x - c * 8] = OVERLAY_INDEX[m]

        return BG_PAL[main], over

    def bg_palettes(self):
        """Gameplay BG2, BG6 and BG7 in the game's shade order (white index first, BGP $E1)."""
        return {
            BG_PAL[m]: (col, LIGHT, DARK, INK)
            for m, col in (("WHITE", WHITE), ("SKIN", SKIN), ("KHAKI", self.khaki))
        }

    def obj_palettes(self):
        """OBJ5 colors the game's eyelid sprites as skin; OBJ6 is the overlay set (OBP1 $E1)."""
        return {
            LID_PAL: (SKIN, LIGHT, DARK, INK),
            OVERLAY_PAL: (SKIN, LIGHT, self.khaki, WHITE),
            SWEAT_PAL: SWEAT,
            TAN_PAL: (SKIN, LIGHT, LIGHT, WHITE),
            MOUTH_PAL: (SKIN, TONGUE, TONGUE, INK),
        }

    def oam_attrs(self):
        """Per cell, its overlay sprite's attribute: VRAM bank 1 and OBJ6, or OBJ2 where it paints tan."""
        return [0x08 | self.obj_pal[cell] for cell in self.cells]

    def b1_tiles(self):
        return [(0x8000 + i * 16, data) for i, data in enumerate(self.overlay_tiles)]

    def records(self):
        """Per cell: map address, OAM slot (0 = none), then 1 to 5 (hash, attr, y, x, tile)."""
        out = []
        for cell in self.cells:
            r, c = cell
            seen = {}
            for pose, (tiles, g, mat) in self.poses.items():
                t = TILE_IDS[r][c]
                h = tile_hash(tiles[t])
                pal, ov = self.plan[(pose, cell)]

                if (pose, cell) in self.carry:
                    (tr, tc), px = self.carry[(pose, cell)]
                    entry = (h, pal, (MAP_ROW + tr) * 8 + 16, (MAP_COL + tc) * 8 + 8, self.overlay_id[tile_bytes(px)])
                elif ov is None:
                    entry = (h, pal, 0, 0, 0)
                else:
                    entry = (h, pal, (MAP_ROW + r) * 8 + 16, (MAP_COL + c) * 8 + 8, self.overlay_id[tile_bytes(ov)])

                key = bytes(tiles[t][:HASH_BYTES])
                if key in seen:
                    assert seen[key] == entry, f"cell {cell}: same tile, different plan in {pose}"
                    continue
                assert h not in {e[0] for e in seen.values()}, f"cell {cell}: hash collision in {pose}"
                seen[key] = entry

            entries = list(seen.values())
            assert len(entries) <= 5
            addr = 0x9800 + (MAP_ROW + r) * 32 + MAP_COL + c
            out.append((addr, self.slot.get(cell, 0), entries))
        return out
