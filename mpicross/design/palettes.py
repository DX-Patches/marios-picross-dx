"""Palettes for the screens colored per cell, plus the title's DX mark.

They are in DMG shade order (0 lightest .. 3 darkest); the build maps them through each screen's
BGP/OBP. The title and the Easy/Kinoko problem selects are planned per pixel in title.py and selects.py.
"""


# 4 sprite palette slots, duplicated across OBJ 0..3 (OBP0) and 4..7 (OBP1) so each register remaps its own copy
def dup4(p0, p1, p2, p3):
    return [p0, p1, p2, p3, p0, p1, p2, p3]


# gameplay and menu sprites
SPR_CURSOR = ("#ffffff", "#ffd098", "#cc1820", "#181008")  # Mario red, ivory chisel cursor
SPR_MARIO  = ("#ffffff", "#ffd0a0", "#cc1820", "#181008")  # Mario skin, red cap, outline
SPR_BLUE   = ("#ffffff", "#62b4ff", "#1041b4", "#101031")  # Blue hint / water / icon
SPR_GREEN  = ("#ffffff", "#73f662", "#108320", "#082910")  # Yoshi / check / emerald

STD_OBJ = dup4(SPR_CURSOR, SPR_MARIO, SPR_BLUE, SPR_GREEN)

# Tones shared by Course Select, the problem selects (selects.py and SELECT_OBJ), the Time Trial ranking
# and DATA SELECT's icons (dataselect.py).
SAND_LIGHT  = "#f4e4bc"
SAND_BRONZE = "#bc8c50"
SAND_DARK   = "#583418"
SIGN_DARK   = "#68543c"  # the LV grid's dark tone
SIGN_INK    = "#1c140c"
GREEN_LIGHT = "#70d858"
GREEN_DARK  = "#187828"

# Problem Select: palettes 2 and 3 carry the panorama's overflow pixels (extra sprites). In this
# shade order OBP0 $D1 turns them into raw 1, 2, 3 = ink, dark leaves, light leaves (2) and
# cream, bronze, the sign frame's lit edge (3).
SELECT_OBJ = dup4(SPR_CURSOR, SPR_MARIO, (SIGN_INK, GREEN_DARK, GREEN_DARK, GREEN_LIGHT),
                  (SAND_LIGHT, SAND_BRONZE, SAND_BRONZE, SIGN_DARK))
# On the Star course's night sky the chisel (OBP1, palette 4) keeps a visible rim, as the original's
# gray one is; palette 0 stays as it is for the records' black-edged digits.
STAR_OBJ = [(p[:3] + (SIGN_DARK,)) if i == 4 else p for i, p in enumerate(SELECT_OBJ)]


def title_dx_mark_art(line_ends="on"):
    """24x16 DX mark over cells r10..r11, c14..16, straddling the plaque's bottom border.

    Rows 0..7 are OAM sprites over the plaque (0 clear, 1 white, 2 red); rows 8..15 are BG
    (0 paper, 1 white, 2 red, 3 black). The line ends mirror MARIO'S, flipped vertically: "on" turns
    the white line's end pixels red, "above" puts a red cap and a short red line above it.
    """
    art = [
        "........................",
        "........................",
        "........................",
        "........................",
        "...222222...222..222....",
        "...21111112.21122112....",
        "...21122112..211112.....",
        "...21122112..211112.....",
        "33.31133113..311113..333",
        "...31133113..311113.....",
        "...31111113.31133113....",
        "...333333...333..333....",
        "........................",
        "........................",
        "........................",
        "........................",
    ]

    if line_ends == "above":
        art[6] = "22" + art[6][2:21] + "222"
        art[7] = ".2" + art[7][2:21] + "2.."
    elif line_ends == "on":
        art[7] = "22" + art[7][2:21] + "222"

    cmap = {".": 0, "1": 1, "2": 2, "3": 3}
    return [[cmap[ch] for ch in row] for row in art]


# Game Select ($06)
GAME_SELECT_BG = [
    # BG0: teal-jade mosaic, bronze and gold tools
    ("#fffef6", "#e4c274", "#226e78", "#0c222c"),
    ("#ffffff", "#73c5ff", "#1852b4", "#081841"),  # BG1: "HOW TO PLAY" sky-blue plaque
    ("#ffffff", "#7bf662", "#108320", "#082910"),  # BG2: "EASY PICROSS" Yoshi emerald plaque
    ("#ffffff", "#ff7373", "#cc1020", "#290810"),  # BG3: "PICROSS" Mario crimson-red plaque
    ("#fffef6", "#ffde83", "#c56a18", "#311808"),  # BG4: unused
    ("#ffffff", "#d5e6ff", "#39528b", "#101839"),  # BG5: header "GAME SELECT"
    ("#ffffff", "#ffe641", "#c56a18", "#181008"),  # BG6: unused
    ("#ffffff", "#c5c5c5", "#5a5a5a", "#101010"),  # BG7: unused
]

# Course Select ($03/$04): carved sandstone.
COURSE_MENU_BG = [
    ("#fffef6", SAND_LIGHT, SAND_BRONZE, SAND_DARK),    # BG0: sandstone pillars, carvings and arches
    ("#ffffff", "#e4dcc8", SIGN_DARK, SIGN_INK),        # BG1: ivory-stone center column
    ("#ffffff", "#ff6a6a", "#cc1020", "#290810"),       # BG2: KINOKO crimson-red plaque + mushroom
    ("#ffffff", "#ffe048", "#d87000", "#291000"),       # BG3: STAR sunny golden plaque + star
    ("#ffffff", "#cfc8ba", "#8f877a", "#463e34"),       # BG4: STAR plaque while locked: plain carved stone
    ("#ffffff", "#e0d8cc", "#584838", "#18120c"),       # BG5: warm-stone header "COURSE SELECT"
    ("#ffffff", "#ffffff", "#ffffff", "#ffffff"),       # BG6: unused
    ("#ffffff", "#a8d0ff", "#3a6cc8", "#101838"),       # BG7: TIME TRIAL plaque once unlocked
]


# Gameplay ($00 15x15, $01 5x5, $02 Easy 10x10): BG0 is the board, the clue strips and the 5x5
# screen's boxes; BG1's white is the border's light highlight (build.py adds the portrait's
# light, dark and ink to it).
GAMEPLAY_BG = [
    ("#fffef6", "#e8dcc8", "#7c5c3c", "#1c1208"),  # BG0: ivory board, stone grid, espresso chisels
    ("#fff6e6", None, None, None),                 # BG1: the frame's highlight
]

# "Your game has been saved" ($11), on the game's SGB layout. The Time Trial ranking borrows some
# of these.
SAVED_BG = [
    ("#ffffff", "#ffe662", "#e66a00", "#201000"),  # BG0..3 are the game's SGB areas 0..3
    ("#ffffff", "#ff7373", "#cc1020", "#201000"),
    ("#ffffff", "#73c5ff", "#1852c5", "#101841"),
    ("#ffffff", "#7bf662", "#108320", "#082910"),
] + [("#ffffff", "#ffffff", "#ffffff", "#ffffff")] * 4  # unused: SGB layouts have four areas


# DATA SELECT ($05), in shade order: a dark wall with quiet glyphs (its white is the SAVE DATA
# labels), sandstone save plaques, the header, and a gold PICROSS cartouche.
DATA_SELECT_BG = [
    ("#fff8e8", "#7a6650", "#4a3a2a", "#1c140c"),  # BG0: wall and labels
    ("#ffffff", "#dcc08c", "#a87840", "#1c140c"),  # BG1: save plaques, deep enough for the icons' highlights
    ("#ffffff", "#e0d8cc", "#584838", "#18120c"),  # BG2: header "DATA SELECT"
    ("#fff8e8", "#e8c060", "#8c5c24", "#1c140c"),  # BG3: PICROSS cartouche
] + [("#ffffff", "#ffffff", "#ffffff", "#ffffff")] * 4


# The hidden "ERASE ?" screen ($07), on the bronze of DATA SELECT's picked plaque. The game turns its
# background off, which a Game Boy Color ignores: in one color, the last screen's tiles can't show.
ERASE_ALL_BG = [("#a87840",) * 4] * 8


def load_sgb_atfs(rom_bytes):
    """Read Mario's Picross's 45 uncompressed 90-byte SGB ATF maps at 03:$4040."""
    base = 3 * 0x4000 + 0x0040
    atfs = {}
    for sid in range(18):
        chunk = rom_bytes[base + sid * 90 : base + (sid + 1) * 90]
        grid = []
        for r in range(18):
            row = []
            for c in range(20):
                b = chunk[r * 5 + (c // 4)]
                row.append((b >> (6 - 2 * (c % 4))) & 3)
            grid.append(row)
        atfs[sid] = grid
    return atfs


# Time Trial ranking ($0E, $0F) on the game's own SGB layout: sky, desert, palms.
TT_RANKING_BG = [
    SAVED_BG[0],
    ("#ffffff", "#a8dcff", "#5890e0", "#181010"),     # BG1: header, ranking and the sky's dither
    ("#ffffff", SAND_LIGHT, SAND_BRONZE, "#181010"),  # BG2: pyramids, houses, ground (same white as the sky)
    ("#ffffff", GREEN_LIGHT, GREEN_DARK, "#181010"),  # BG3: palms
] + SAVED_BG[4:]


# The message boxes' corner cells hold four colors already, so sprites draw the background pixel just
# outside a corner. The tile is one pixel at the top left, flipped to the corner's side.
CORNER_TILE = 0xF0


def corner_obj(*colors):
    """The menu sprite palettes, with the corner pixels' colors from palette 1 on."""
    return STD_OBJ[:1] + [(color,) * 4 for color in colors] + STD_OBJ[1 + len(colors):]


def corner_sprites(*pixels):
    """OAM entries for corner pixels (x, y, palette)."""
    return [
        (
            y // 8 * 8 + 16,
            x // 8 * 8 + 8,
            CORNER_TILE,
            0x08 | pal | (0x20 if x % 8 else 0) | (0x40 if y % 8 else 0),
        )
        for x, y, pal in pixels
    ]
