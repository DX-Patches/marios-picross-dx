"""DATA SELECT ($05): the three icons of a save file's bar in their own colors.

Each icon has a BG palette; white, ink and the icon's two colors come from it. The bar's own two tones inside an
icon's cells and the mushroom's stem are 8x16 sprites, one a column and layer, so a file takes eight.
"""

import palettes
from rombuild import tile_bytes

BAR = palettes.DATA_SELECT_BG[1]
YOSHI = (palettes.GREEN_LIGHT, palettes.GREEN_DARK)
CAP = ("#ff6a6a", "#cc1020")
STEM = (palettes.SAND_LIGHT, palettes.SAND_BRONZE)
STAR = ("#ffe048", "#f0a020")

# which pixels are the icon's: y Yoshi, c cap, s stem, t star; the others keep the bar's colors
PICKED = {
    "yoshi": [
        "................",
        "......yy.yyy....",
        "...........yy...",
        "............y...",
        "..yyyyy.........",
        ".y.y.yyyyyyyy...",
        ".yyyyyyyyyyyyyy.",
        ".yyyyyyyyy.yyyy.",
        ".yyyyyyyy....yy.",
        "..yyyyyy.y...yy.",
        "........yyy.yy..",
        ".....yy....yy...",
        "........y.yy....",
        "........y..y....",
        "................",
        "................",
    ],
    "mushroom": [
        "................",
        ".....c.cccc.....",
        "...c...cccc.c...",
        "..c...cccccc.c..",
        "..ccccccccccc...",
        ".cccccc...ccccc.",
        ".cccccc...ccccc.",
        "....ccc...cccc..",
        "...ccccccccccc..",
        ".ccc........ccc.",
        "....ss.ss.ss....",
        "...ss......ss...",
        "...ss......ss...",
        "....ss....ss....",
        "................",
        "................",
    ],
    "star": [
        "................",
        ".......tt.......",
        ".......tt.......",
        "......tttt......",
        "......tttt......",
        ".....tttttt.....",
        ".ttttt.tt.ttttt.",
        "..tttt.tt.tttt..",
        "...ttt.tt.ttt...",
        "....tttttttt....",
        "...tttttttttt...",
        "...tttttttttt...",
        "..ttttt..ttttt..",
        "..ttt......ttt..",
        ".tt..........tt.",
        "................",
    ],
}

PLAIN = {
    "yoshi": [
        "......yy.yyy....",
        ".....yyyyyyyy...",
        ".....y..y..yyy..",
        "..yyyyy.yy..yy..",
        ".yyyyyyyyy..yy..",
        "yyyyyyyyyyyyyyy.",
        "yyyyyyyyyyyyyyyy",
        "yyyyyyyyyyyyyyyy",
        "yyyyyyyyyy...yyy",
        ".yyyyyyyyy...yyy",
        "..yyyyyyyyy.yyy.",
        "....yyy....yyy..",
        ".....yyyy.yyy...",
        ".......yy..yy...",
        "................",
        "................",
    ],
    "mushroom": [
        ".....cccccc.....",
        "...cc..cccccc...",
        "..cc...cccc.cc..",
        ".cc...cccccc.cc.",
        ".cccccccccccc.c.",
        "ccccccc...cccccc",
        "ccccccc...cccccc",
        "c...ccc...cccc.c",
        "c..ccccccccccc.c",
        "cccccccccccccccc",
        ".cccssssssssccc.",
        "..sss.s..s.sss..",
        "..sss......sss..",
        "...sss....sss...",
        "....ssssssss....",
        "................",
    ],
    "star": [
        ".......tt.......",
        "......tttt......",
        "......tttt......",
        ".....tttttt.....",
        ".....tttttt.....",
        "tttttttttttttttt",
        "tttttttttttttttt",
        ".tttttttttttttt.",
        "..tttttttttttt..",
        "...tttttttttt...",
        "..tttttttttttt..",
        "..tttttttttttt..",
        ".tttttttttttttt.",
        ".tttttt..tttttt.",
        "ttttt......ttttt",
        "................",
    ],
}

COLUMN = {"yoshi": 3, "mushroom": 9, "star": 11}
# an icon's top left tile, plain and picked; its lower row is $10 further on
FIRST_TILE = {"yoshi": (0x4B, 0x6B), "mushroom": (0x21, 0x29), "star": (0x25, 0x2D)}
ICON_BG = 4  # Yoshi, mushroom and star take BG palettes 4..6
BAR_OBJ, STEM_OBJ = 1, 2

BG = palettes.DATA_SELECT_BG[:ICON_BG] + [
    (BAR[0], *YOSHI, BAR[3]),
    (BAR[0], *CAP, BAR[3]),
    (BAR[0], *STAR, BAR[3]),
    palettes.DATA_SELECT_BG[7],
]
# in this order OBP0 $D1 shows raw 1 and 2 as the lighter and the darker one
OBJ = [palettes.STD_OBJ[0], (BAR[1], BAR[2]) * 2, STEM * 2] + palettes.STD_OBJ[3:]

# sprite columns of a file, in slot order: icon, column in it, layer ("." the bar, "s" the stem)
SPRITES = [(icon, col, ".") for icon in COLUMN for col in (0, 1)] + [("mushroom", col, "s") for col in (0, 1)]
BAR_ROWS = (4, 8, 12)

# Bank 1 sprite tiles, in 8x16 pairs. The game's letters are 8x8: tile t moves to pair 2t, its lower half empty.
GAME_LETTERS = (0x00, 0x01, 0x02, 0x04, 0x0A, 0x0B, 0x0D, 0x0E, 0x11, 0x12, 0x2A, 0x2B)  # A OK B CANCEL ERASE ? arrow
BLANK_PAIR = 0x5E
PLAIN_PAIRS, PICKED_PAIRS = 0x60, 0x70

SHADE = (1, 0, 2, 3)  # the game's raw index to its shade under BGP $E1, and back


class DataSelect:
    def __init__(self, rom):
        sprites, tiles = 0x0B * 0x4000 + 0x1000, 0x09 * 0x4000 + 0x1800 + 0x800
        self.rom_tile = lambda n: rom[tiles + n * 16:tiles + n * 16 + 16]

        self.sprite_tiles = bytearray(0x80 * 16)
        for t in GAME_LETTERS:
            self.sprite_tiles[t * 32:t * 32 + 16] = rom[sprites + t * 16:sprites + t * 16 + 16]

        self.star_tiles = {}
        for state, masks, pairs in ((0, PLAIN, PLAIN_PAIRS), (1, PICKED, PICKED_PAIRS)):
            for i, (icon, col, layer) in enumerate(SPRITES):
                self._sprite(FIRST_TILE[icon][state] + col, masks[icon], col, layer, pairs + 2 * i)
            for col in (0, 1):
                self._star(FIRST_TILE["star"][state] + col, masks["star"], col)

    def _shades(self, first, y):
        t = self.rom_tile(first + (y // 8) * 0x10)
        lo, hi = t[y % 8 * 2], t[y % 8 * 2 + 1]
        return [SHADE[(lo >> (7 - x) & 1) | (hi >> (7 - x) & 1) << 1] for x in range(8)]

    def _sprite(self, first, mask, col, layer, pair):
        """The layer's light and dark pixels of one column, as raw 1 and 2."""
        px = [
            [
                s if s in (1, 2) and mask[y][col * 8 + x] == layer else 0
                for x, s in enumerate(self._shades(first, y))
            ]
            for y in range(16)
        ]
        self.sprite_tiles[pair * 16:pair * 16 + 32] = tile_bytes(px)

    def _star(self, first, mask, col):
        """The star is yellow where the game has it white, amber where it has the bar's tones."""
        px = [
            [
                SHADE[{0: 1, 1: 2, 2: 2, 3: 3}[s] if mask[y][col * 8 + x] == "t" else s]
                for x, s in enumerate(self._shades(first, y))
            ]
            for y in range(16)
        ]
        self.star_tiles[first] = tile_bytes(px[:8])
        self.star_tiles[first + 0x10] = tile_bytes(px[8:])

    def star_block(self):
        """(first tile, tiles) of one run that holds every star tile."""
        first, last = min(self.star_tiles), max(self.star_tiles)
        return first, b"".join(self.star_tiles.get(n, bytes(16)) for n in range(first, last + 1))


def wram():
    """What wDxBarOam and wDxBarIcons start as: the sprites of all three files showing nothing yet, and no icons."""
    out = bytearray()
    for row in BAR_ROWS:
        for icon, col, layer in SPRITES:
            out += bytes((
                row * 8 + 16,
                (COLUMN[icon] + col) * 8 + 8,
                BLANK_PAIR,
                0x08 | (BAR_OBJ if layer == "." else STEM_OBJ),
            ))
    return bytes(out) + bytes(len(BAR_ROWS))


def states():
    """(sum of the map's tiles in columns 3 and 11, row of cells(), the eight sprite tiles) for each look of a bar."""
    yoshi, star, blank = FIRST_TILE["yoshi"], FIRST_TILE["star"], (0x4A, 0x6A)
    out = []
    for picked, pairs in ((1, PICKED_PAIRS), (0, PLAIN_PAIRS)):
        tiles = [pairs + 2 * i for i in range(len(SPRITES))]
        out.append((yoshi[picked] + star[picked], 2, tiles))
        out.append((
            yoshi[picked] + blank[picked],
            1,
            [BLANK_PAIR if icon == "star" else t for (icon, _, _), t in zip(SPRITES, tiles)],
        ))

    # any other sum is NEW GAME
    out.append((0, 0, [BLANK_PAIR] * len(SPRITES)))
    return out


def cells():
    """Attributes of columns 3..12 of a bar: NEW GAME, one icon beside Yoshi, both."""
    rows = []
    for icons in (0, 2, 3):
        row = [1] * 10
        for i, (icon, col) in enumerate(list(COLUMN.items())[:icons]):
            row[col - 3] = row[col - 2] = ICON_BG + i | (0x08 if icon == "star" else 0)
        rows.append(row)
    return rows
