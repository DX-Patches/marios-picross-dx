#!/usr/bin/env python3
"""Build script for Mario's Picross DX.

Usage:
    python3 mpicross/build.py [path/to/original.gb] [--title sky|skin|sun|white] [--dx-line-ends on|above]
                              [--helmet khaki|red] [--out DIR] [--trace]

Outputs to project-data/mpicross/build/ (or DIR):
    mpicross-dx.gbc, mpicross-dx.ips, mpicross-dx.bps
"""

import hashlib
import json
import pathlib
import subprocess
import sys
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "dx"))
sys.path.insert(0, str(ROOT / "mpicross" / "design"))

import dataselect
import lockout as dxlockout
import pal as dxpal
import palettes as design
import portrait as portraitplan
import selects as selectplan
import title as titleplan
import patchfmt
import rombuild

DEFAULT_ROM = ROOT / "project-data/roms/mpicross/Mario's Picross (USA, Europe) (SGB Enhanced).gb"
SNAP_DIR = ROOT / "project-data/mpicross/snapshots"
BUILD_DIR = ROOT / "project-data/mpicross/build"
SRC_DIR = ROOT / "mpicross/src"
NUM_SCREENS = 18

# the wording and spacing of the Game Boy Gallery and Wave Race notices
LOCKOUT_LINES = ["MARIO'S PICROSS DX", "", "", "THIS GAME ONLY PLAYS", "", "ON A GAME BOY COLOR."]


def capture_title_snap(rom_path):
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    cache = SNAP_DIR / "title_snap.json"
    if cache.exists():
        return json.loads(cache.read_text())

    from pyboy import PyBoy
    pb = PyBoy(str(rom_path), window="null", sound_emulated=False, cgb=False)
    pb.set_emulation_speed(0)
    for _ in range(240):
        pb.tick(1, False)

    snap = {
        "vram": [pb.memory[0x8000 + i] for i in range(0x1800)],
        "bgmap": [pb.memory[0x9800 + i] for i in range(0x400)],
    }

    pb.stop(save=False)
    cache.write_text(json.dumps(snap))
    return snap


def capture_select_snaps():
    """Load the cached VRAM+BGMap snapshots for Course/Easy/Kinoko/Star Select."""
    cache = SNAP_DIR / "select_snaps.json"
    if cache.exists():
        return json.loads(cache.read_text())
    raise SystemExit(f"Missing {cache}; capture select_snaps.json first!")


def capture_screen0b_snap(rom_path):
    """VRAM and map of $0B, the Easy desert with "Get ready to continue your saved game": save an
    Easy puzzle from the pause menu, go back to the title, press START."""
    cache = SNAP_DIR / "screen0b_snap.json"
    if cache.exists():
        return json.loads(cache.read_text())

    from pyboy import PyBoy
    pb = PyBoy(str(rom_path), window="null", sound_emulated=False, cgb=False)
    pb.set_emulation_speed(0)
    steps = [
        "240", "start", "150", "down", "40", "a", "200", "a", "220", "right", "20", "a", "120", "a", "100",
        "start", "60", "a", "60", "up", "30", "a", "500", "a", "500", "start", "400",
    ]

    for st in steps:
        if st.isdigit():
            pb.tick(int(st), False)
        else:
            pb.button_press(st)
            pb.tick(4, False)
            pb.button_release(st)
            pb.tick(8, False)

    snap = {
        "vram": [pb.memory[0x8000 + i] for i in range(0x1800)],
        "bgmap": [pb.memory[0x9800 + i] for i in range(0x400)],
    }

    pb.stop(save=False)
    assert snap["bgmap"][13 * 32 + 15: 13 * 32 + 17] == [0x6F, 0x6D], "not on screen $0B"

    cache.write_text(json.dumps(snap))
    return snap


def capture_title_oam(rom_path):
    """Open-eye OAM layout of the title (the eye is 32 sprites behind the BG)."""
    cache = SNAP_DIR / "title_oam.json"
    if cache.exists():
        return json.loads(cache.read_text())["oam"]

    from pyboy import PyBoy
    pb = PyBoy(str(rom_path), window="null", sound_emulated=False, cgb=False)
    pb.set_emulation_speed(0)
    for _ in range(240):
        pb.tick(1, False)

    oam = [pb.memory[0xFE00 + i] for i in range(160)]
    pb.stop(save=False)

    cache.write_text(json.dumps({"oam": oam}))
    return oam


def make_title_plan(rom_path, option, line_ends):
    return titleplan.TitlePlan(
        capture_title_snap(rom_path), capture_title_oam(rom_path), design.title_dx_mark_art(line_ends),
        titleplan.OPTIONS[option],
    )


def make_game_select_attrs():
    """Game Select ($06): a 2-row button for each entry, the teal-bronze mosaic everywhere else."""
    attrs = [[0] * 20 for _ in range(18)]
    for r in range(18):
        for c in range(20):
            if r <= 1:
                attrs[r][c] = 5  # "GAME SELECT" navy header
            elif 4 <= r <= 5 and 5 <= c <= 14:
                attrs[r][c] = 1  # "HOW TO PLAY" sky blue
            elif 8 <= r <= 9 and 5 <= c <= 14:
                attrs[r][c] = 2  # "EASY PICROSS" Yoshi emerald
            elif 12 <= r <= 13 and 5 <= c <= 14:
                attrs[r][c] = 3  # "PICROSS" Mario crimson
            else:
                attrs[r][c] = 0  # teal-jade mosaic and bronze tools

    return attrs


def make_data_select_attrs():
    """DATA SELECT ($05): a dark wall of quiet glyphs behind the white SAVE DATA labels (BG0),
    sandstone save plaques (BG1, rows 4-5, 8-9, 12-13, cols 3-16; the wall's black is theirs too),
    the header (BG2) and the PICROSS cartouche (BG3)."""
    attrs = [[0] * 20 for _ in range(18)]
    attrs[0] = [2] * 20
    attrs[1] = [2] * 20

    for r in (4, 5, 8, 9, 12, 13):
        for c in range(3, 17):
            attrs[r][c] = 1

    for r in (15, 16):
        for c in range(4, 16):
            attrs[r][c] = 3

    return attrs


def make_course_select_attrs():
    """Course Select ($03, $04): sandstone pillars with the Mario carvings (BG0, the original's light
    and dark, so the light rules above and below each carving stay), the KINOKO and STAR plaques
    (two rows each) and the stone center column."""
    attrs = [[0] * 20 for _ in range(18)]
    for r in range(18):
        for c in range(20):
            if r <= 1:
                attrs[r][c] = 5  # header "COURSE SELECT"
            elif c <= 4 or c >= 15:
                attrs[r][c] = 0
            elif 5 <= r <= 6 and 5 <= c <= 14:
                attrs[r][c] = 2  # KINOKO plaque and mushroom
            elif 9 <= r <= 10 and 5 <= c <= 14:
                attrs[r][c] = 3  # STAR plaque; CourseLocks in engine.asm turns it to BG4 while locked
            else:
                attrs[r][c] = 1  # stone center column

    return attrs


def make_gameplay_attrs(sid):
    """Gameplay $00 (15x15), $01 (5x5 and How to Play), $02 (Easy 10x10), from the game's maps.

    BG1 frames the screen (on $02 also the brick wall and frieze); BG0 holds the clue strips, the board
    and the 5x5 boxes, which the game draws as one bitmap. Row 0 cols 1..4 are the helmet's top (BG7);
    rows 1..5 cols 1..6 are the portrait and timer (PortraitAll sets rows 1..4).
    """
    attrs = [[0] * 20 for _ in range(18)]
    for r in range(18):
        attrs[r][0] = attrs[r][19] = 1

    attrs[0] = [1] + [portraitplan.BG_PAL["KHAKI"]] * 4 + [1] * 15

    for r in range(1, 6):
        for c in range(1, 7):
            attrs[r][c] = portraitplan.BG_PAL["WHITE"]

    if sid == 0x02:
        for r in range(1, 14):
            for c in range(15, 19):
                attrs[r][c] = 1
        for r in range(14, 18):
            attrs[r] = [1] * 20

    return attrs


def pad_32x18(grid20x18):
    out = bytearray()
    for row in grid20x18:
        out.extend(row)
        out.extend([row[-1]] * 12)
    return bytes(out)


def pal_5step_bytes(bg_pals, obj_pals, bgp_normal, obp0_normal, obp1_normal):
    """Five 128-byte palette sets (640 bytes): normal (remapped through the screen's native BGP, OBP0
    and OBP1), two fades toward white, full white, then a fade toward black."""

    def remap(p, reg):
        cols = [dxpal.rgb555(c) for c in p]
        return [cols[(reg >> (2 * i)) & 3] for i in range(4)]

    base_bg = [remap(p, bgp_normal) for p in bg_pals]
    base_obj = [remap(p, obp0_normal) for p in obj_pals[:4]] + [remap(p, obp1_normal) for p in obj_pals[4:]]

    steps = [(True, 0), (True, 1), (True, 2), (True, 3), (False, 2)]
    out = bytearray()
    for toward_white, level in steps:
        for pals in (base_bg, base_obj):
            for p in pals:
                for c in p:
                    v = dxpal.fade(c, toward_white, level)
                    out += bytes((v & 0xFF, v >> 8))
    assert len(out) == 5 * 128
    return bytes(out)


def parse_args(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("rom", nargs="?", default=str(DEFAULT_ROM))
    ap.add_argument("--title", default=titleplan.FAVORITE, choices=sorted(titleplan.OPTIONS))
    ap.add_argument("--dx-line-ends", default="on", choices=("on", "above"))
    ap.add_argument("--helmet", default="khaki", choices=sorted(portraitplan.HELMETS))
    ap.add_argument("--out", default=str(BUILD_DIR))
    ap.add_argument("--trace", action="store_true", help="log VBlank LYs at $CFD0 (timing checks only)")
    return ap.parse_args(argv)


def main():
    global BUILD_DIR
    args = parse_args(sys.argv[1:])
    rom_path = pathlib.Path(args.rom)
    BUILD_DIR = pathlib.Path(args.out).resolve()
    orig_rom = rom_path.read_bytes()
    if len(orig_rom) != 262144:
        raise SystemExit(f"Expected 262144-byte Mario's Picross ROM, got {len(orig_rom)}")

    select_snaps = capture_select_snaps()
    sgb_atfs = design.load_sgb_atfs(orig_rom)

    tp = make_title_plan(rom_path, args.title, args.dx_line_ends)
    title_attrs = tp.attrs
    title_b1_tiles = sorted(tp.b1_tiles + tp.obj_b1_tiles)
    title_stamps = tp.stamps

    easy = selectplan.SelectPlan(select_snaps["easy_select"], selectplan.EASY_ZONES, selectplan.EASY_SPRITES)
    kinoko = selectplan.SelectPlan(select_snaps["kinoko_select"], selectplan.kinoko_zones, selectplan.KINOKO_SPRITES)
    # $0B: the Easy desert under the continue / all-solved message; its row 13 holds a pyramid tip
    easy_0b = selectplan.SelectPlan(capture_screen0b_snap(rom_path), selectplan.EASY_ZONES,
                                    selectplan.EASY_SPRITES, locked_rows=13)
    star = selectplan.SelectPlan(select_snaps["star_course_select"], selectplan.star_zones, selectplan.STAR_SPRITES,
                                 base=selectplan.NIGHT_SAND)

    art_rom = portraitplan.clear_chins(portraitplan.fill_tufts(orig_rom))
    face = portraitplan.Portrait(art_rom, args.helmet)

    def with_portrait(bg):
        pals = list(bg)
        for i, pal in face.bg_palettes().items():
            pals[i] = pal
        return pals

    def play_bg(sid):
        # the border shares the portrait's light, dark and ink, so the helmet's top row can sit on it;
        # $02's border has a white line through the helmet's cells, so it takes the helmet's color
        line = face.khaki if sid == 0x02 else design.GAMEPLAY_BG[1][0]
        bg = [design.GAMEPLAY_BG[0], (line, portraitplan.LIGHT, portraitplan.DARK, portraitplan.INK)]
        return with_portrait(bg + [design.GAMEPLAY_BG[0]] * 6)

    play_obj = list(design.STD_OBJ)
    for i, pal in face.obj_palettes().items():
        play_obj[i] = pal

    play = dict(obj=play_obj, spr="SprTbl_Play", b1_tiles=face.b1_tiles())

    corner_tile = [(0x8000 + design.CORNER_TILE * 16, bytes((0x80, 0)) + bytes(14))]

    screens = {}
    for sid in range(NUM_SCREENS):
        if sid == 0x10:  # Title Screen
            screens[sid] = dict(
                bg=tp.bg_pals, obj=tp.obj_pals, spr="SprTbl_Title", bgp=0xE4, obp=(0xE4, 0xE4),
                b1_tiles=title_b1_tiles, attrs=title_attrs, stamps=title_stamps, extras=tp.extra_oam,
            )
        elif sid == 0x06:  # Game Select (HOW TO PLAY / EASY PICROSS / PICROSS)
            screens[sid] = dict(
                bg=design.GAME_SELECT_BG, obj=design.STD_OBJ, spr="SprTbl_Zero",
                attrs=make_game_select_attrs(),
            )
        elif sid in (0x03, 0x04):  # Course Select (KINOKO / STAR / TIME TRIAL)
            screens[sid] = dict(
                bg=design.COURSE_MENU_BG, obj=design.STD_OBJ, spr="SprTbl_Zero",
                attrs=make_course_select_attrs(),
            )
        elif sid in (0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D):
            # Easy / Kinoko / Star select; $0B-$0D are their continue and all-solved views
            plan = {0x08: easy, 0x0A: star, 0x0B: easy_0b, 0x0D: star}.get(sid, kinoko)
            screens[sid] = dict(
                bg=plan.packed.pals, obj=design.STAR_OBJ if plan is star else design.SELECT_OBJ,
                spr="SprTbl_Zero", bgp=0xE4,
                b1_tiles=sorted(plan.packed.b1_tiles + plan.obj_tiles), attrs=plan.packed.attrs,
                stamps=plan.packed.stamps, extras=plan.extra_oam,
            )
        elif sid < 3:  # gameplay: $00 15x15 (Kinoko, Star, Time Trial, Easy 7-8), $01 5x5, $02 Easy 10x10
            screens[sid] = dict(bg=play_bg(sid), attrs=make_gameplay_attrs(sid), **play)
        elif sid == 0x05:  # DATA SELECT: the three save files
            screens[sid] = dict(
                bg=dataselect.BG, obj=dataselect.OBJ, spr="SprTbl_Zero", attrs=None,
            )
        elif sid == 0x0E:  # Time Trial ranking
            screens[sid] = dict(
                bg=design.TT_RANKING_BG, obj=design.STD_OBJ, spr="SprTbl_Zero",
                attrs=sgb_atfs[sid],
            )
        elif sid == 0x0F:  # its continue view: the sky's light dither at the box's top corners
            screens[sid] = dict(
                bg=design.TT_RANKING_BG, obj=design.corner_obj(design.TT_RANKING_BG[1][1]), spr="SprTbl_Zero",
                attrs=sgb_atfs[sid], b1_tiles=corner_tile,
                extras=design.corner_sprites((8, 24, 1), (151, 24, 1)),
            )
        elif sid == 0x11:  # "Your game has been saved": the checker at the box's corners
            screens[sid] = dict(
                bg=design.SAVED_BG, obj=design.corner_obj(design.SAVED_BG[3][2], design.SAVED_BG[3][1]),
                spr="SprTbl_Zero", attrs=sgb_atfs[sid], b1_tiles=corner_tile,
                extras=design.corner_sprites((143, 24, 1), (16, 24, 2), (16, 95, 2)),
            )
        else:  # $07, the hidden "ERASE ?" screen (see hooks.asm)
            screens[sid] = dict(
                bg=design.ERASE_ALL_BG, obj=design.STD_OBJ, spr="SprTbl_Zero",
                attrs=[[0] * 20 for _ in range(18)],
            )

    gen_dir = BUILD_DIR / "gen"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "banks.inc").write_text(f"DEF NUM_SCREENS EQU {NUM_SCREENS}\n")

    (gen_dir / "lockout_data.inc").write_text(dxlockout.data(LOCKOUT_LINES))
    (gen_dir / "lockout.asm").write_text(
        'INCLUDE "common.inc"\n'
        'SECTION "lockout", ROMX[$4000], BANK[DX_LOCKOUT_BANK]\n'
        'INCLUDE "lockout.inc"\n'
        'EXPORT Lockout\n'
    )

    # screen_data.inc goes in Bank $10
    sd = []
    sd.append("ScreenTable:")
    for sid in range(NUM_SCREENS):
        sd.append(f"    dw ScreenRec_{sid:02X}")
    sd.append("")

    emitted = {}

    def emit_list(prefix, sid, items, fmt):
        if not items:
            return "0"
        key = (prefix, repr(items))
        if key in emitted:
            return emitted[key]

        lbl = emitted[key] = f"{prefix}_{sid:02X}"
        sd.append(f"{lbl}:")
        sd.append(f"    db {len(items)}")
        for item in items:
            sd.extend(fmt(item))
        return lbl

    labels = {}
    for sid in range(NUM_SCREENS):
        sc = screens[sid]
        labels[sid] = (
            emit_list("B1Tiles", sid, sc.get("b1_tiles", []),
                      lambda t: [f"    dw ${t[0]:04X}", rombuild.db(t[1])]),
            emit_list("Stamps", sid, sc.get("stamps", []),
                      lambda t: [f"    dw ${t[0]:04X}", f"    db ${t[1]:02X}"]),
            emit_list("Extras", sid, sc.get("extras", []),
                      lambda t: [f"    db {t[0]}, {t[1]}, ${t[2]:02X}, ${t[3]:02X}"]),
        )

        assert len(sc.get("extras", [])) <= selectplan.MAX_EXTRAS, "extra sprites only have slots 27..39"

    # portrait tiles 137..159: a count, then 5 * (hash, attr, y, x, tile) each; see PortraitFind in engine.asm
    records = face.records()
    sd.append("PortraitCells:")
    for addr, slot, entries in records:
        sd.append(f"    db {len(entries)}")
        for h, pal, y, x, tile in entries:
            sd.append(f"    db ${h:02X}, ${pal:02X}, {y}, {x}, ${tile:02X}")
        sd.append(f"    ds {5 * (5 - len(entries))}, 0")

    for lbl, col in (("TitleBlinkOpen", 1), ("TitleBlinkHalf", 2), ("TitleBlinkShut", 3)):
        sd.append(f"{lbl}:")
        sd.append(f"    db {len(tp.blink)}")
        for entry in tp.blink:
            sd.append(f"    dw ${entry[0]:04X}")
            sd.append(f"    db ${entry[col]:02X}")

    # pal_bank.asm (Bank $11): unrolled WritePal128Fast at $4000, then the deduplicated 5-step palettes
    pal_lines = [
        'INCLUDE "common.inc"',
        'SECTION "pal bank", ROMX[$4000], BANK[DX_PAL_BANK]',
        "WritePal128Fast:",
        "    ld a, $80",
        "    ldh [rBCPS], a",
        "    ld c, LOW(rBCPD)",
        "    ld b, 8",
        ".bg:",
        "    REPT 8",
        "    ld a, [hl+]",
        "    ldh [c], a",
        "    ENDR",
        "    dec b",
        "    jr nz, .bg",
        "    ld a, $80",
        "    ldh [rOCPS], a",
        "    ld c, LOW(rOCPD)",
        "    ld b, 8",
        ".obj:",
        "    REPT 8",
        "    ld a, [hl+]",
        "    ldh [c], a",
        "    ENDR",
        "    dec b",
        "    jr nz, .obj",
        "    ret",
        "",
    ]

    pal_cache = {}
    rle_cache = {}
    for sid in range(NUM_SCREENS):
        s = screens[sid]
        # Palettes in the game's shade order go through its BGP ($E1, or $E4 on the title);
        # per-pixel plans give palettes in raw tile-index order, so they take $E4.
        obp0, obp1 = s.get("obp", (0xD1, 0xE1))
        pb = pal_5step_bytes(s["bg"], s["obj"], s.get("bgp", 0xE1), obp0, obp1)
        if pb not in pal_cache:
            plbl = f"Pal_{sid:02X}"
            pal_cache[pb] = plbl
            pal_lines.append(f"{plbl}::")
            pal_lines.append(rombuild.db(pb))
        else:
            plbl = pal_cache[pb]

        rb = rombuild.rle(pad_32x18(s["attrs"])) if s["attrs"] else None
        if rb is None:
            rlbl = "0"
        elif rb not in rle_cache:
            rlbl = f"Attr_{sid:02X}"
            rle_cache[rb] = rlbl
            sd.append(f"{rlbl}:")
            sd.append(rombuild.db(rb))
        else:
            rlbl = rle_cache[rb]

        b1_lbl, st_lbl, ex_lbl = labels[sid]
        sd.append(f"ScreenRec_{sid:02X}:")
        sd.append(f"    dw {plbl}")
        sd.append(f"    db HIGH({s['spr']})")
        sd.append(f"    dw {b1_lbl}")
        sd.append(f"    dw {rlbl}")
        sd.append(f"    dw {st_lbl}")
        sd.append(f"    dw {ex_lbl}")

    (gen_dir / "pal_bank.asm").write_text("\n".join(pal_lines))

    # page-aligned in Bank 0's free space, for the per-chunk apply in hooks.asm
    sd.append('\nSECTION "portrait tables", ROM0[$3700]')
    sd.append("PortraitMap::")
    sd.append(rombuild.db(bytes(addr & 0xFF for addr, _, _ in records)))

    sd.append('SECTION "portrait slots", ROM0[$3720]')
    sd.append("PortraitSlot::")
    sd.append(rombuild.db(bytes(slot * 4 if slot else 0xFF for _, slot, _ in records)))

    sd.append('SECTION "portrait obj attrs", ROM0[$3740]')
    sd.append("PortraitObjAttr::")
    sd.append(rombuild.db(bytes(face.oam_attrs())))

    # DATA SELECT: three DMA sources, each a multiple of 16 bytes, then small tables that share a page
    ds = dataselect.DataSelect(orig_rom)
    star_first, star_tiles = ds.star_block()
    sd.append(f"\nDEF STAR_TILES_AT EQU ${0x9000 + star_first * 16:04X}")

    sd.append('SECTION "data select tiles", ROMX[$6800], BANK[DX_ENGINE_BANK]')
    for lbl, data in (
        ("BarSpriteTiles", ds.sprite_tiles),
        ("BarAttrMap", pad_32x18(make_data_select_attrs())),
        ("StarTiles", star_tiles),
    ):
        sd.append(f"{lbl}:")
        sd.append(rombuild.db(data) + ".end:")

    sd.append('SECTION "data select bars", ROMX[$7400], BANK[DX_ENGINE_BANK]')
    sd.append("BarStates:")
    for key, icons, tiles in dataselect.states():
        sd.append(rombuild.db(bytes([key, icons, *tiles])))
    sd.append("BarCells:")
    for row in dataselect.cells():
        sd.append(rombuild.db(bytes(row)))
    sd.append("BarOam:")
    sd.append(rombuild.db(dataselect.wram()) + ".end:")

    sd.append('\nSECTION "dx tables", ROMX[$7C00], BANK[DX_ENGINE_BANK]')
    sd.append("SprTbl_Zero:")
    sd.append(rombuild.db(bytes([0] * 256)))

    sd.append("AttrFix:")
    # the game never sets bits 0..3, so an attribute with the bank bit is already ours
    sd.append(rombuild.db(bytes(a if a & 0x08 else (a & 0xF0) | (4 if a & 0x10 else 0) for a in range(256))))

    sd.append("SprTbl_Title:")
    sd.append(rombuild.db(bytes(tp.spr_table)))

    sd.append("SprTbl_Play:")
    sprite_pal = {t: 1 for t in range(128, 133)} | {
        portraitplan.SWEAT_TILE: portraitplan.SWEAT_PAL - 4,
        portraitplan.MOUTH_TILE: portraitplan.MOUTH_PAL,
    }
    sd.append(rombuild.db(bytes(sprite_pal.get(t, 0) for t in range(256))))

    (gen_dir / "screen_data.inc").write_text("\n".join(sd))

    inc_flags = ["-I", str(SRC_DIR), "-I", str(gen_dir), "-I", str(ROOT / "tools" / "dx")]
    if args.trace:
        inc_flags += ["-D", "TRACE"]
    objs = []
    for src in (SRC_DIR / "hooks.asm", SRC_DIR / "engine.asm", gen_dir / "pal_bank.asm", gen_dir / "lockout.asm"):
        obj = gen_dir / (src.stem + ".o")
        subprocess.run(["rgbasm", *inc_flags, "-o", str(obj), str(src)], check=True)
        objs.append(obj)

    base_512 = gen_dir / "base512.gb"
    base_512.write_bytes(art_rom + bytes(524288 - len(art_rom)))
    out_rom = BUILD_DIR / "mpicross-dx.gbc"
    subprocess.run(
        [
            "rgblink",
            "-O", str(base_512),
            "-m", str(BUILD_DIR / "mpicross-dx.map"),
            "-o", str(out_rom),
            *(str(o) for o in objs),
        ],
        check=True,
    )

    built = bytearray(out_rom.read_bytes())
    rombuild.fix_checksums(built)
    built_bytes = bytes(built)
    out_rom.write_bytes(built_bytes)

    ips_bytes = patchfmt.ips(orig_rom, built_bytes)
    bps_bytes = patchfmt.bps(orig_rom, built_bytes)
    (BUILD_DIR / "mpicross-dx.ips").write_bytes(ips_bytes)
    (BUILD_DIR / "mpicross-dx.bps").write_bytes(bps_bytes)
    assert patchfmt.apply_ips(orig_rom, ips_bytes) == built_bytes, "IPS mismatch!"
    assert patchfmt.apply_bps(orig_rom, bps_bytes) == built_bytes, "BPS mismatch!"

    crc = zlib.crc32(built_bytes) & 0xFFFFFFFF
    sha1 = hashlib.sha1(built_bytes).hexdigest()
    print(f"Built {out_rom}: {len(built_bytes)} B, CRC32={crc:08X}, SHA1={sha1}")
    print(f"  IPS: {len(ips_bytes)} B (verified)  BPS: {len(bps_bytes)} B (verified)")


if __name__ == "__main__":
    main()
