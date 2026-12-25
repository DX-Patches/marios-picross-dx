"""Problem Select color plans (Easy $08, Kinoko $09/$0C, Star $0A).

Rows 0..13 (header, record plaque, LV grid) are palette-only because the game redraws them; the
panorama below (rows 14..17) is colored per pixel by object, so one tone keeps one color across cells.
Raw tile indexes on these screens show as BGP $E1: 0 light gray, 1 white, 2 dark gray, 3 black.
"""

import cellplan
from palettes import GREEN_DARK, GREEN_LIGHT, SAND_BRONZE, SAND_DARK, SAND_LIGHT, SIGN_DARK, SIGN_INK as INK
from rombuild import tile_bytes
from title import bg_addr, tile_px

WHITE = "#ffffff"
RED = "#cc1020"
CORAL = "#ff6a6a"

# Rows the game redraws (header, records, LV grid, the continue-game dialog) stay palette-only,
# all on one palette so whatever the game draws there keeps the same colors.
# Raw 0 in these rows is only the pyramid's tip on the Easy screen, so it takes the sand tone.
GRID = {0: SAND_LIGHT, 1: WHITE, 2: SIGN_DARK, 3: INK}
FLOOR = {0: SAND_LIGHT, 1: "#fffef6", 2: SAND_BRONZE, 3: SAND_DARK}

SAND = {0: SAND_LIGHT, 1: WHITE, 2: SAND_BRONZE, 3: SAND_DARK}
CANOPY = {0: GREEN_LIGHT, 1: WHITE, 2: GREEN_DARK, 3: INK}
TRUNKS = {0: SAND_LIGHT, 1: WHITE, 2: SAND_BRONZE, 3: INK}  # outlined in ink, as the canopies are
# The sign's frame is dark gray on top/left and black right/bottom, so the board reads as lit
# from the top left; its letters cast cream shadows.
SIGN = {0: SAND_LIGHT, 1: WHITE, 2: SIGN_DARK, 3: INK}
YOSHI = {0: GREEN_LIGHT, 1: WHITE, 2: GREEN_DARK, 3: INK}
CAP = {0: CORAL, 1: WHITE, 2: RED, 3: INK}
# The mushroom's stem and the bricks under each sign share cells, so they
# share one warm set: cream light tone, bronze, ink.
WARM = {0: SAND_LIGHT, 1: WHITE, 2: SAND_BRONZE, 3: INK}
# Easy Yoshi: green legs, spikes orange with red shading
SPIKES = {0: "#ff4400", 1: WHITE, 2: RED, 3: INK}


def screen_grid(snap):
    g = [[0] * 160 for _ in range(144)]
    for r in range(18):
        for c in range(20):
            px = tile_px(snap["vram"], bg_addr(snap["bgmap"][r * 32 + c]))
            for y in range(8):
                for x in range(8):
                    g[r * 8 + y][c * 8 + x] = px[y][x]
    return g


def in_rect(x, y, rects):
    if isinstance(rects, (set, frozenset)):
        return (x, y) in rects
    return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, x1, y0, y1 in rects)


def enclosed(g, seed, box, wall=2):
    """Pixels 4-connected to seed inside box without crossing the wall index (a badge's outline)."""
    from collections import deque

    x0, x1, y0, y1 = box
    out = {seed}
    q = deque([seed])
    while q:
        x, y = q.popleft()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if x0 <= n[0] <= x1 and y0 <= n[1] <= y1 and n not in out and g[n[1]][n[0]] != wall:
                out.add(n)
                q.append(n)

    return frozenset(out)


# Object zones (x0, x1, y0, y1), first match wins; anything else in the panorama is sand/sky.
EASY_ZONES = [
    ("frame", [(101, 157, 114, 114), (101, 101, 114, 132), (156, 157, 114, 132), (101, 157, 132, 132)]),
    ("spikes", [(117, 117, 127, 127), (116, 118, 128, 130)]),
    ("shin", [(111, 111, 128, 128), (114, 114, 128, 128)]),
    ("yoshi", [(102, 115, 128, 131)]),
    ("warm", [(102, 124, 128, 131), (101, 159, 133, 135)]),
    ("yoshi", [(102, 124, 115, 127)]),
    ("sign", [(102, 156, 115, 131)]),
    ("canopy", [(32, 57, 112, 127)]),
    ("trunks", [(32, 57, 128, 135)]),
]


def mushroom_cap(g):
    """The cap up to its black right outline; the shadow pixels beside it belong to the sign."""
    cap = set()
    for y in range(115, 126):
        right = max((x for x in range(105, 122) if g[y][x] == 3), default=None)
        if right is not None:
            cap.update((x, y) for x in range(105, right + 1))
    return frozenset(cap)


def mushroom_outline(g):
    """The left edge (dark gray in the original) mirrors the black right outline and is colored black."""
    return frozenset((x, y) for y in range(116, 131) for x in range(106, 114) if g[y][x] == 2 and g[y][227 - x] == 3)


def kinoko_zones(g):
    return [
        ("frame", [(104, 155, 114, 114), (104, 104, 114, 135), (155, 155, 114, 132), (104, 155, 132, 132)]),
        ("warm", [(156, 159, 104, 135)]),
        ("outline", mushroom_outline(g)),
        ("cap", mushroom_cap(g)),
        ("warm", [(105, 124, 126, 131), (104, 159, 133, 135)]),
        ("sign", [(105, 155, 115, 131)]),
        # the canopies hang three rows into the trunks' cells
        ("canopy", [(0, 23, 112, 130), (64, 79, 112, 130), (96, 103, 112, 130)]),
        ("trunks", [(0, 23, 131, 135), (64, 73, 131, 135), (96, 103, 131, 135)]),
    ]


# Star course: a night sky (black) behind a sand temple, palms, and a gold star on the sign.
GOLD = "#ffe048"
AMBER = "#f0a020"
NIGHT_SAND = {0: SAND_LIGHT, 1: WHITE, 2: SAND_BRONZE, 3: INK}
STAR = {0: AMBER, 1: GOLD, 2: INK, 3: INK}
POST = {0: SAND_LIGHT, 1: WHITE, 2: SIGN_DARK, 3: INK}


def star_zones(g):
    return [
        ("star", enclosed(g, (107, 124), (97, 118, 115, 131))),
        ("frame", [(96, 159, 114, 114), (96, 96, 114, 131)]),
        ("sign", [(96, 159, 115, 131)]),
        ("post", [(96, 159, 132, 135)]),
        ("canopy", [(0, 15, 116, 125), (88, 95, 118, 125)]),  # night palms; trunks take the sand
    ]


ZONE_COLORS = {
    "frame": SIGN,
    "yoshi": YOSHI,
    "spikes": SPIKES,
    "sign": SIGN,
    "canopy": CANOPY,
    "trunks": TRUNKS,
    "cap": CAP,
    "warm": WARM,
    "star": STAR,
    "post": POST,
    "outline": {2: INK},
    "shin": {2: GREEN_LIGHT},
}


# Pixels a cell has no room for are drawn by sprites, with the BG under them left white. Forced boxes:
# (x0, x1, y0, y1) and the raw indexes that move; other cells over four colors give up their
# least-used color that SPRITE_COLORS can draw (OBJ palette, raw index; see palettes.SELECT_OBJ).
EASY_SPRITES = [((104, 119, 112, 113), (0,))]  # pyramid base behind Yoshi's head
KINOKO_SPRITES = [
    ((109, 120, 126, 127), (0, 2)),  # mushroom stem top, in the cap's cells; its black left edge stays BG
    # the canopies' lowest leaves, in the trunks' cells
    ((0, 23, 128, 130), (0, 2)),
    ((64, 79, 128, 130), (0, 2)),
    ((96, 103, 128, 130), (0, 2)),
]
STAR_SPRITES = [((96, 159, 132, 135), (0, 2))]  # the sign's posts: the star fills the BG cells' palettes
SPRITE_COLORS = {
    SAND_LIGHT: (3, 1), SAND_BRONZE: (3, 2), SIGN_DARK: (3, 3),
    INK: (2, 1), GREEN_DARK: (2, 2), GREEN_LIGHT: (2, 3),
}
SPRITE_TILE_BASE = 0xF0
MAX_EXTRAS = 13  # slots 27..39; the game uses at most slots 0..19 on these screens


class SelectPlan:
    """locked_rows: rows the game draws over (palette-only); the panorama below is per pixel."""

    def __init__(self, snap, zones, sprites=(), base=SAND, locked_rows=14):
        g = screen_grid(snap)
        if callable(zones):
            zones = zones(g)

        color = [[None] * 160 for _ in range(144)]
        for y in range(144):
            for x in range(160):
                v = g[y][x]
                if y < locked_rows * 8:
                    m = GRID
                elif y >= 136:
                    m = FLOOR
                else:
                    m = base
                    for name, rects in zones:
                        if in_rect(x, y, rects):
                            m = ZONE_COLORS[name]
                            break
                color[y][x] = m[v]

        boxes = {}

        def move(x, y):
            pal, raw = SPRITE_COLORS[color[y][x]]
            boxes.setdefault((y // 8, x // 8, pal), {})[(x % 8, y % 8)] = raw
            color[y][x] = WHITE

        for (x0, x1, y0, y1), raws in sprites:
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    if g[y][x] in raws:
                        move(x, y)

        for r in range(locked_rows, 18):
            for c in range(20):
                cell = [(c * 8 + x, r * 8 + y) for y in range(8) for x in range(8)]
                while len({color[y][x] for x, y in cell}) > 4:
                    count = {}
                    for x, y in cell:
                        if color[y][x] in SPRITE_COLORS:
                            count[color[y][x]] = count.get(color[y][x], 0) + 1
                    # the sign's lit edge first: it keeps the badge's cells on the badge's palette
                    least = min(count, key=lambda col: (col != SIGN_DARK, count[col], col))
                    for x, y in cell:
                        if color[y][x] == least:
                            move(x, y)

        self.obj_tiles = []
        self.extra_oam = []
        for n, ((r, c, pal), pix) in enumerate(sorted(boxes.items())):
            px = [[pix.get((x, y), 0) for x in range(8)] for y in range(8)]
            tile = SPRITE_TILE_BASE + n
            self.obj_tiles.append((0x8000 + tile * 16, tile_bytes(px)))
            self.extra_oam.append((r * 8 + 16, c * 8 + 8, tile, 0x08 | pal))
        assert len(self.extra_oam) <= MAX_EXTRAS, f"{len(self.extra_oam)} extra sprites"

        locked = [(r, c) for r in range(locked_rows) for c in range(20)]
        self.packed = cellplan.Packed(color, g, locked=locked, fresh_base=0x00, locked_map=GRID)
