"""Pack a per-pixel color plan into CGB BG palettes, attributes and Bank-1 tiles.

Each 8x8 cell may use at most 4 colors, and cells share at most 8 palettes. A cell whose original tile
already shows its colors through its palette keeps that tile; any other cell gets a fresh Bank-1 tile.
Locked cells (ones the game redraws later) work through their palette alone.
"""

from rombuild import tile_bytes


class Packed:
    def __init__(self, color, base, locked=(), solid=lambda c: c, fresh_base=0x00, fill="#ffffff", locked_map=None):
        """locked_map: the colors of indexes 0..3 in locked cells, for shades the game draws there later."""
        self.color, self.base, self.solid = color, base, solid
        self.locked = set(locked)
        self.locked_map = locked_map

        self.pals = self._palettes(fill)
        self.attrs = [[0] * 20 for _ in range(18)]
        self.cell_pal = {}
        self.b1_tiles = []
        self.stamps = []

        fresh = fresh_base
        for r in range(18):
            for c in range(20):
                cell = self.cell(r, c)
                orig = [[base[r * 8 + y][c * 8 + x] for x in range(8)] for y in range(8)]
                pi = self._pick(r, c, cell, orig)
                p = self.pals[pi]
                idx = [
                    [o if p[o] == solid(v) else p.index(solid(v)) for v, o in zip(vr, orow)]
                    for vr, orow in zip(cell, orig)
                ]

                self.attrs[r][c] = pi
                self.cell_pal[(r, c)] = pi
                if idx == orig:
                    continue
                assert (r, c) not in self.locked, f"locked cell {(r, c)} needs new indexes"
                self.attrs[r][c] |= 0x08
                self.b1_tiles.append((0x9000 + fresh * 16, tile_bytes(idx)))
                self.stamps.append((0x9800 + r * 32 + c, fresh))
                fresh += 1

        self.next_fresh = fresh
        assert fresh <= 0x80, "Bank-1 BG tiles overflow"

    def cell(self, r, c):
        return [[self.color[r * 8 + y][c * 8 + x] for x in range(8)] for y in range(8)]

    def _needs(self, r, c):
        return frozenset(self.solid(v) for row in self.cell(r, c) for v in row)

    def _fixed(self, r, c):
        """Palette slots a cell pins down by its original indexes."""
        slots = [None] * 4
        for y in range(8):
            for x in range(8):
                i = self.base[r * 8 + y][c * 8 + x]
                col = self.solid(self.color[r * 8 + y][c * 8 + x])
                assert slots[i] in (None, col), f"locked cell {(r, c)}: index {i} needs two colors"
                slots[i] = col
        return slots

    def _palettes(self, fill):
        pals = []
        for r, c in sorted(self.locked):
            want = self._fixed(r, c)
            if self.locked_map:
                want = [self.solid(self.locked_map[i]) if col is None else col for i, col in enumerate(want)]
            for p in pals:
                if all(a is None or b is None or a == b for a, b in zip(p, want)):
                    for i, col in enumerate(want):
                        if col is not None:
                            p[i] = col
                    break
            else:
                pals.append(want)

        self.locked_pals = set(range(len(pals)))
        sets = {}
        for r in range(18):
            for c in range(20):
                if (r, c) not in self.locked:
                    sets.setdefault(self._needs(r, c), (r, c))

        for s in sorted(sets, key=lambda s: (-len(s), sorted(s))):
            assert len(s) <= 4, f"cell {sets[s]} needs {len(s)} colors"
            if any(s <= set(p) - {None} for p in pals):
                continue

            room = [p for p in pals if len((set(p) - {None}) | s) <= 4]
            if room:
                p = min(room, key=lambda p: len(s - set(p)))
                for col in sorted(s - set(p)):
                    p[p.index(None)] = col
                continue

            r, c = sets[s]
            p = [None] * 4
            for y in range(8):
                for x in range(8):
                    col = self.solid(self.color[r * 8 + y][c * 8 + x])
                    i = self.base[r * 8 + y][c * 8 + x]
                    if p[i] is None and col not in p:
                        p[i] = col
            for col in sorted(s - set(p)):
                p[p.index(None)] = col
            pals.append(p)

        assert len(pals) <= 8, f"plan needs {len(pals)} BG palettes"
        return [[col or fill for col in p] for p in pals] + [[fill] * 4] * (8 - len(pals))

    def _pick(self, r, c, cell, orig):
        need = self._needs(r, c)
        fits = [i for i, p in enumerate(self.pals) if need <= set(p)]
        if (r, c) in self.locked:
            # the game may draw other tiles here later, so stay on the palettes built for these rows
            fits = [i for i in fits if i in self.locked_pals]

        assert fits, f"no palette for cell {(r, c)}"
        for i in fits:
            p = self.pals[i]
            if all(p[orig[y][x]] == self.solid(cell[y][x]) for y in range(8) for x in range(8)):
                return i

        assert (r, c) not in self.locked, f"locked cell {(r, c)} has no matching palette"
        return fits[0]
