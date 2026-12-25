"""Title screen color plan for Mario's Picross DX.

Every pixel gets a color by what it belongs to (paper, eye whites, nose, ink, logo), then the 8x8 cells
are packed into 8 CGB palettes, with fresh Bank-1 tiles where a cell's indexes must change.
"""

from collections import deque

import cellplan
from rombuild import tile_bytes

W, H = 160, 144

WHITE = "#ffffff"
INK = "#181010"
IRIS = "#184ac5"
YELLOW = "#ffe641"
COBALT = "#2041a4"
NAVY = "#101841"
RED = "#cc1020"


def blend(a, b, t):
    """a mixed toward b by t (0..1), as a hex color."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


# "paper" is the screen behind the logo, which is also Mario's skin around his features.
# "ghost" and "aa_dark" stand in for the original's light and dark gray edge pixels on the paper.
OPTIONS = {
    "sky": dict(paper="#a8dcff", nose="#ffd0a0", nose_sh="#f4a878", nose_rim="#c86c40", ghost="#6c98c8"),
    "skin": dict(paper="#ffd4a8", nose="#ffd4a8", nose_sh="#f0a478", nose_rim="#b86034", ghost="#c08868"),
    "sun": dict(paper="#ffe68c", nose="#ffc8a0", nose_sh="#f4a070", nose_rim="#c06838", ghost="#c0a070"),
    "white": dict(paper="#fffef6", nose="#ffd0a0", nose_sh="#f4a878", nose_rim="#c86c40", ghost="#a8a8b8"),
}
for _o in OPTIONS.values():
    _o["aa_dark"] = blend(_o["paper"], INK, 0.65)
FAVORITE = "skin"
RWHITE = "rwhite"  # right eye white: painted on the BG under the eye sprites, swapped as he blinks
OPEN, HALF, SHUT = 0x00, 0x20, 0x40  # what each frame of the blink adds to the eye sprites' tile numbers
# In the half-shut frame white shows in the catchlight and beside the iris; the outline has two gaps.
HALF_SEEDS = ((70, 33), (80, 44))
HALF_GAPS = ((85, 43), (79, 49))

DX_SPRITE_TILES = (0x96, 0x97, 0x98)
PATCH_SPRITE_TILE = 0x99
EYE_FIX_TILE = 0x1D  # open-eye tile with one pixel over the logo; its Bank-1 copy drops it
# Eye tiles whose catchlight has one dark gray edge pixel (x, y); their Bank-1 copies draw it as soft outline.
GLINT_TILES = {0x12: (66, 39), 0x32: (70, 32)}
FRESH_BG_BASE = 0x00  # Bank-1 BG tiles for remapped cells ($9000 up, signed addressing)

# Cell (7,2) needs one color too many: the box's white line there is drawn by a white sprite.
PATCH_CELL = (7, 2)
# These cells hold skin, eye white, iris and ink, so sprites draw the left eye's soft outline there.
EDGE_CELLS = ((0, 3), (1, 6))
EDGE_SPRITE_TILE = 0x9A
# Up to two more cells may hand a color to a sprite to keep the BG within 8 palettes
# (the game uses OAM slots 0..31; the DX top half, the patch and the edges take six of the rest).
RESCUE_SLOTS = 2
RESCUE_TILE = 0x9C


def tile_px(vram, addr):
    return [
        [((vram[addr + y * 2] >> (7 - x)) & 1) | (((vram[addr + y * 2 + 1] >> (7 - x)) & 1) << 1) for x in range(8)]
        for y in range(8)
    ]


def bg_addr(tid):
    """Offset from $8000 of a BG tile under LCDC bit 4 = 0 (signed tiles at $8800)."""
    return 0x1000 + tid * 16 if tid < 128 else 0x800 + (tid - 128) * 16


def regions(grid):
    lab = [[-1] * W for _ in range(H)]
    count = 0
    for y in range(H):
        for x in range(W):
            if grid[y][x] or lab[y][x] >= 0:
                continue
            q = deque([(x, y)])
            lab[y][x] = count
            while q:
                cx, cy = q.popleft()
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < W and 0 <= ny < H and not grid[ny][nx] and lab[ny][nx] < 0:
                        lab[ny][nx] = count
                        q.append((nx, ny))
            count += 1

    return lab


def component(grid, seed, any_ink=False, diagonal=True):
    """Pixels connected to the seed that share its index (or any nonzero index)."""
    v = grid[seed[1]][seed[0]]
    same = (lambda u: u != 0) if any_ink else (lambda u: u == v)
    steps = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if diagonal or not (dx and dy)]

    seen = {seed}
    q = deque([seed])
    while q:
        cx, cy = q.popleft()
        for dx, dy in steps:
            n = (cx + dx, cy + dy)
            if 0 <= n[0] < W and 0 <= n[1] < H and n not in seen and same(grid[n[1]][n[0]]):
                seen.add(n)
                q.append(n)

    return seen


class TitlePlan:
    def __init__(self, snap, oam, dx_art, option):
        self.vram, self.bgmap = snap["vram"], snap["bgmap"]
        self.opt = option
        self.dx_art = dx_art

        self.bg = [[0] * W for _ in range(H)]
        for r in range(18):
            for c in range(20):
                px = tile_px(self.vram, bg_addr(self.bgmap[r * 32 + c]))
                for y in range(8):
                    for x in range(8):
                        self.bg[r * 8 + y][c * 8 + x] = px[y][x]

        self.eye = [
            (o[0] - 16, o[1] - 8, o[2])
            for o in (oam[n * 4 : n * 4 + 4] for n in range(40))
            if 0 < o[0] < 160
        ]

        self.spr = [[0] * W for _ in range(H)]
        for sy, sx, t in self.eye:
            px = tile_px(self.vram, t * 16)
            for y in range(8):
                for x in range(8):
                    if px[y][x]:
                        self.spr[sy + y][sx + x] = px[y][x]

        self.color = self._color_bg()
        self._fit_palettes()
        self._solve()
        self._sprites()

    def _color_bg(self):
        bg, spr, o = self.bg, self.spr, self.opt
        comp = [[spr[y][x] or bg[y][x] for x in range(W)] for y in range(H)]
        lab = regions(comp)

        rid = lambda p: lab[p[1]][p[0]]
        paper = {rid((W - 1, H - 1)), rid((0, 0))}
        left_white = {rid((31, 0)), rid((36, 17))}
        right_white = {rid((80, 20)), rid((64, 35))}
        nose = {rid((23, 26))}
        assert len(paper | left_white | right_white | nose) == 7, "title region seeds merged"

        rim = component(bg, (20, 24))
        crescent = component(bg, (18, 28))
        plaque = component(bg, (40, 62), diagonal=False)

        on_paper = lambda x, y: any(
            lab[ny][nx] in paper for ny in range(max(y - 1, 0), y + 2) for nx in range(x - 1, x + 2)
        )
        in_glint = lambda x, y: 33 <= x <= 39 and 17 <= y <= 22  # the left eye's catchlight and its soft edge

        out = [[None] * W for _ in range(H)]
        for y in range(H):
            for x in range(W):
                v = bg[y][x]
                in_box = 22 <= x <= 136 and 56 <= y <= 87
                if v == 0:
                    g = lab[y][x]
                    if comp[y][x] or g in paper or y >= 96:
                        col = o["paper"]
                    elif g in left_white:
                        col = WHITE
                    elif g in right_white:
                        col = RWHITE
                    elif g in nose:
                        col = o["nose"]
                    else:
                        col = WHITE
                elif y >= 96:
                    col = (
                        INK if v == 3
                        else (o["ghost"], o["paper"]) if v == 1
                        else (o["aa_dark"], INK)
                    )
                elif v == 1:
                    if y < 24 and x < 64:
                        col = (o["ghost"], o["paper"] if on_paper(x, y) else WHITE)
                    elif in_box:
                        col = YELLOW
                    elif (x, y) in crescent:
                        col = o["nose_sh"]
                    elif 8 <= x <= 62 and 24 <= y <= 61:
                        col = (o["nose_sh"], o["nose_rim"])
                    else:
                        col = (o["ghost"], o["paper"])
                elif v == 2:
                    if in_glint(x, y):
                        col = o["ghost"]
                    elif y < 24 and x < 64:
                        col = IRIS
                    elif (x, y) in rim:
                        col = o["nose_rim"]
                    elif 56 <= y <= 60 and 24 <= x <= 79 and (x, y) not in plaque:
                        col = RED  # a gap inside a MARIO'S letter takes the letter's lower outline color
                    elif in_box:
                        col = COBALT
                    else:
                        col = (o["aa_dark"], INK)
                elif 56 <= y <= 63 and 24 <= x <= 79:
                    col = RED
                elif 56 <= y <= 87 and 24 <= x <= 135:
                    col = NAVY
                else:
                    col = INK
                out[y][x] = col

        # DX mark: r10 keeps the plaque (its white line parted) under the sprite half; r11 is the BG half.
        for mc in range(3):
            c = 14 + mc
            for y in range(8):
                for x in range(8):
                    gx = mc * 8 + x
                    v = bg[80 + y][c * 8 + x]
                    if y == 7 and v == 0 and 1 <= gx <= 21:
                        v = 3 if gx in (1, 21) else 2
                    out[80 + y][c * 8 + x] = (WHITE, YELLOW, COBALT, NAVY)[v]
                    out[88 + y][c * 8 + x] = (o["paper"], WHITE, RED, INK)[self.dx_art[8 + y][gx]]

        # The box's white line in the patch cell comes from a sprite; the BG under it takes the black beside it.
        r, c = PATCH_CELL
        self.patch_px = []
        for y in range(8):
            for x in range(8):
                if out[r * 8 + y][c * 8 + x] == WHITE:
                    self.patch_px.append((x, y))
                    out[r * 8 + y][c * 8 + x] = INK

        self.edge_px = {}
        for r, c in EDGE_CELLS:
            self.edge_px[(r, c)] = soft = [
                (x, y) for y in range(8) for x in range(8) if isinstance(out[r * 8 + y][c * 8 + x], tuple)
            ]
            for x, y in soft:
                out[r * 8 + y][c * 8 + x] = out[r * 8 + y][c * 8 + x][1]

        return self._settle(out)

    def _settle(self, out):
        """Pick one color per soft-edge choice in each cell so that every cell fits 4 colors."""
        from itertools import product

        self.choices = {}  # (x, y) -> (choice tuple, picked index), for _fit_palettes
        for r in range(18):
            for c in range(20):
                cells = [(r * 8 + y, c * 8 + x) for y in range(8) for x in range(8)]
                fixed = {self._solid(out[y][x]) for y, x in cells if not isinstance(out[y][x], tuple)}
                choices = sorted({out[y][x] for y, x in cells if isinstance(out[y][x], tuple)})

                best = None
                for pick in product(*choices):
                    used = fixed | set(pick)
                    cost = (len(used) > 4, sum(ch.index(p) for ch, p in zip(choices, pick)))
                    if best is None or cost < best[0]:
                        best = (cost, dict(zip(choices, pick)))

                assert not best[0][0], f"title cell {(r, c)} needs more than 4 colors"

                for y, x in cells:
                    if isinstance(out[y][x], tuple):
                        ch = out[y][x]
                        out[y][x] = best[1][ch]
                        self.choices[(x, y)] = (ch, ch.index(out[y][x]))

        return out

    def _fits(self):
        try:
            cellplan.Packed(self.color, self.bg, solid=self._solid, fresh_base=FRESH_BG_BASE)
        except AssertionError as err:
            if "BG palettes" not in str(err):
                raise
            return False
        return True

    def _cell_sets(self):
        """Each cell's colors, and how many cells use each set."""
        from collections import Counter

        cells = {
            (r, c): frozenset(self._solid(v) for row in self._cell(r, c) for v in row)
            for r in range(18) for c in range(20)
        }
        return cells, Counter(cells.values())

    def _fit_palettes(self):
        """If the cells need more than 8 palettes, one color of one cell moves to a sprite when that is
        enough. Otherwise the rarest color set gives way, over and over: its soft edges take their
        fallback tone, or one of its colors moves to a sprite (RESCUE_SLOTS)."""
        self.rescue = []
        if self._fits():
            return

        cells, uses = self._cell_sets()
        for rc in sorted(rc for rc, st in cells.items() if uses[st] == 1):
            for col in sorted(cells[rc] - {WHITE}):
                before = [row[:] for row in self.color]
                self._rescue(rc, col, cells[rc] - {col})
                if self._fits():
                    return
                self.color = before
                self.rescue.pop()

        while not self._fits():
            cells, uses = self._cell_sets()
            maximal = {st for st in uses if not any(st < other for other in uses)}
            for st in sorted(maximal, key=lambda st: (uses[st], sorted(st))):
                group = [rc for rc, cs in cells.items() if cs == st]
                soft = [
                    (x, y)
                    for r, c in group for y in range(r * 8, r * 8 + 8) for x in range(c * 8, c * 8 + 8)
                    if (x, y) in self.choices and self.choices[(x, y)][1] + 1 < len(self.choices[(x, y)][0])
                ]
                if soft:
                    for x, y in soft:
                        ch, i = self.choices[(x, y)]
                        self.choices[(x, y)] = (ch, i + 1)
                        self.color[y][x] = ch[i + 1]
                    break
                if len(group) == 1 and len(self.rescue) < RESCUE_SLOTS and self._rescue_one(group[0], st, maximal):
                    break
            else:
                raise AssertionError("title needs more than 8 BG palettes")

    def _rescue_one(self, rc, st, maximal):
        """Move the least-used color of cell rc to a sprite if the rest fits another set."""
        cell = [self._solid(v) for row in self._cell(*rc) for v in row]
        options = [
            (cell.count(col), col) for col in st - {WHITE}
            if any(st - {col} <= other for other in maximal if other != st)
        ]
        if not options:
            return False
        _, col = min(options)
        self._rescue(rc, col, st - {col})
        return True

    def _rescue(self, rc, col, rest):
        """Move one color of cell rc to a sprite, with the cell's main other color under it."""
        r, c = rc
        px = {
            (c * 8 + x, r * 8 + y): self._solid(self.color[r * 8 + y][c * 8 + x])
            for y in range(8) for x in range(8)
        }
        fill = max(sorted(rest), key=lambda k: sum(v == k for v in px.values()))
        moved = [p for p, v in px.items() if v == col]
        for x, y in moved:
            self.color[y][x] = fill
        self.rescue.append((r, c, col, moved))

    @staticmethod
    def _solid(col):
        return WHITE if col == RWHITE else col

    def _cell(self, r, c):
        return [[self.color[r * 8 + y][c * 8 + x] for x in range(8)] for y in range(8)]

    def _solve(self):
        packed = cellplan.Packed(self.color, self.bg, solid=self._solid, fresh_base=FRESH_BG_BASE)
        self.bg_pals = packed.pals
        self.attrs = packed.attrs
        self.b1_tiles = packed.b1_tiles
        self.stamps = packed.stamps

        self.blink = []  # per eye cell: map address, then its open, half-shut and shut tile
        fresh = packed.next_fresh
        stamped = {addr: tid for addr, tid in packed.stamps}
        half_white = self._half_white()

        for r in range(18):
            for c in range(20):
                cell = self._cell(r, c)
                if not any(v == RWHITE for row in cell for v in row):
                    continue

                p = self.bg_pals[packed.cell_pal[(r, c)]]
                addr = 0x9800 + r * 32 + c
                shut = [[p.index(self.opt["paper"] if v == RWHITE else self._solid(v)) for v in row] for row in cell]
                half = [
                    [p.index(WHITE) if (c * 8 + x, r * 8 + y) in half_white else shut[y][x] for x in range(8)]
                    for y in range(8)
                ]

                half_white -= {(c * 8 + x, r * 8 + y) for y in range(8) for x in range(8)}
                tiles = [stamped[addr]]
                for px in (half, shut):
                    if px is shut and half == shut:
                        tiles.append(tiles[-1])
                        continue
                    self.b1_tiles.append((0x9000 + fresh * 16, tile_bytes(px)))
                    tiles.append(fresh)
                    fresh += 1
                self.blink.append((addr, *tiles))

        assert not half_white, "half-shut white outside the eye's cells"
        assert fresh <= 0x80, "title Bank-1 BG tiles overflow"

    def _eye_layer(self, frame):
        """The eye sprites' pixels in one frame of the blink."""
        layer = [[0] * W for _ in range(H)]
        for sy, sx, t in self.eye:
            px = tile_px(self.vram, ((t & 0x1F) | frame) * 16)
            for y in range(8):
                for x in range(8):
                    if px[y][x]:
                        layer[sy + y][sx + x] = px[y][x]
        return layer

    def _half_white(self):
        """The pixels of the half-shut eye that stay white."""
        layer = self._eye_layer(HALF)
        out = set(HALF_SEEDS)
        q = deque(HALF_SEEDS)
        while q:
            cx, cy = q.popleft()
            for n in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if n not in out and n not in HALF_GAPS and not layer[n[1]][n[0]]:
                    out.add(n)
                    q.append(n)
            assert len(out) < 70, "the half-shut eye's white leaks"

        return out

    def _sprites(self):
        """Per-tile OBJ palettes for the eye, plus the DX top half and the patch sprite."""
        o = self.opt
        self.obj_pals = [
            [WHITE, o["ghost"], IRIS, INK],  # 0: eye (raw 1 is the outline's soft edge)
            [WHITE, WHITE, RED, INK],  # 1: DX top half, patch
            [WHITE, o["ghost"], o["aa_dark"], INK],  # 2: eyebrow, with its soft dark edge
        ] + [[WHITE, WHITE, WHITE, INK]] * 5

        self.spr_table = [0] * 256
        for frame in (OPEN, HALF, SHUT):
            layer = self._eye_layer(frame)
            # the brow in this frame: its black body and dark gray edge, not the lid arcs
            dark = [[v if v >= 2 else 0 for v in row] for row in layer]
            brow = component(dark, (100, 20), any_ink=True)
            for sy, sx, t in self.eye:
                tile = (t & 0x1F) | frame
                px = tile_px(self.vram, tile * 16)
                pix = [(sx + x, sy + y, px[y][x]) for y in range(8) for x in range(8) if px[y][x]]
                in_brow = any((x, y) in brow for x, y, v in pix)
                iris = any(v == 2 and (x, y) not in brow for x, y, v in pix)
                assert not (in_brow and iris), f"eye tile {tile:02X} mixes brow and iris"
                self.spr_table[tile] = 2 if in_brow else 0  # the whole attribute: drops the behind-BG flag

        self.spr_table[EYE_FIX_TILE] |= 0x08
        fix = [row[:] for row in tile_px(self.vram, EYE_FIX_TILE * 16)]
        sy, sx = next((y, x) for y, x, t in self.eye if t == EYE_FIX_TILE)
        for y in range(8):
            for x in range(8):
                if fix[y][x] and self.bg[sy + y][sx + x]:
                    fix[y][x] = 0
        self.obj_b1_tiles = [(EYE_FIX_TILE * 16 + 0x8000, tile_bytes(fix))]

        for tile, (x, y) in GLINT_TILES.items():
            sy, sx = next((y, x) for y, x, t in self.eye if t == tile & 0x1F)
            glint = tile_px(self.vram, tile * 16)
            assert glint[y - sy][x - sx] == 2
            glint[y - sy][x - sx] = 1
            self.obj_b1_tiles.append((tile * 16 + 0x8000, tile_bytes(glint)))
            self.spr_table[tile] |= 0x08

        for mc, t in enumerate(DX_SPRITE_TILES):
            px = [self.dx_art[y][mc * 8 : mc * 8 + 8] for y in range(8)]
            self.obj_b1_tiles.append((0x8000 + t * 16, tile_bytes(px)))

        patch = [[0] * 8 for _ in range(8)]
        for x, y in self.patch_px:
            patch[y][x] = 1
        self.obj_b1_tiles.append((0x8000 + PATCH_SPRITE_TILE * 16, tile_bytes(patch)))

        r, c = PATCH_CELL
        # OAM entries (y, x, tile, attr): DX top half over r10 c14..16, then the patch sprite.
        self.extra_oam = [(16 + 80, 8 + 112 + mc * 8, t, 0x09) for mc, t in enumerate(DX_SPRITE_TILES)]
        self.extra_oam.append((16 + r * 8, 8 + c * 8, PATCH_SPRITE_TILE, 0x09))

        for k, ((r, c), soft) in enumerate(self.edge_px.items()):
            data = [[int((x, y) in soft) for x in range(8)] for y in range(8)]
            self.obj_b1_tiles.append((0x8000 + (EDGE_SPRITE_TILE + k) * 16, tile_bytes(data)))
            self.extra_oam.append((16 + r * 8, 8 + c * 8, EDGE_SPRITE_TILE + k, 0x08))

        for k, (r, c, col, moved) in enumerate(self.rescue):
            tile, pal = RESCUE_TILE + k, 3 + k
            self.obj_pals[pal] = [WHITE, col, col, col]
            data = [[0] * 8 for _ in range(8)]
            for x, y in moved:
                data[y - r * 8][x - c * 8] = 1
            self.obj_b1_tiles.append((0x8000 + tile * 16, tile_bytes(data)))
            self.extra_oam.append((16 + r * 8, 8 + c * 8, tile, 0x08 | pal))
