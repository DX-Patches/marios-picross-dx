; Mario's Picross DX - the CGB color engine (Bank $10).
; The 128-byte palette upload from DX_PAL_BANK ($11) is unrolled (about 2.8 scanlines) and runs
; right at VBlank entry, so it fits in VBlank.

INCLUDE "common.inc"
INCLUDE "banks.inc"

SECTION "dx engine", ROMX[$4000], BANK[DX_ENGINE_BANK]

; ApplyScreen's loop from DATA SELECT's first own slot; up here so that other screens load in the same time.
HideBars:
    ld l, BAR_SLOT * 4 + 3
    ld b, 40 - BAR_SLOT
    jr ApplyScreen.hide_ours

ApplyScreen::
    ld a, c
    cp NUM_SCREENS
    jr c, .id_ok
    xor a
.id_ok:
    ld hl, wDxScreen
    ld c, [hl]
    ld [hl], a
    ld a, $A5
    ld [wDxInitDone], a
    xor a
    ld [wDxBlink], a
    ld [wDxColored], a
    ld [wDxSplitNext], a
    ld [wDxSplit], a
    ; drop the previous screen's extra sprites and portrait overlays (VBlank can still run while
    ; we wait for LCD off); only ours carry the VRAM bank bit
    ld [wDxExtraLo], a
    ld [wDxExtraHi], a
    ld hl, $C000 + PORTRAIT_SLOT * 4 + 3
    ld b, 40 - PORTRAIT_SLOT
    ld a, c
    cp DATA_SELECT
    jr z, HideBars
.hide_ours:
    bit 3, [hl]
    jr z, .not_ours
    ld [hl], 0                  ; no longer ours: PlayOverlays puts the overlays back
    ld a, l
    sub 3
    ld l, a
    ld [hl], 0
    add a, 3
    ld l, a
.not_ours:
    ld a, l
    add a, 4
    ld l, a
    dec b
    jr nz, .hide_ours

    ldh a, [rLCDC]
    ld [wDxSavedLcdc], a
    bit 7, a
    jr z, .lcd_off
    call LcdOff
.lcd_off:
    ; leaving the title (its table is still set): the next screen's first frames keep the title's
    ; flags, so drop its bank bits. VBlank would put them back before LCD off.
    ld a, [wDxSprHi]
    cp HIGH(SprTbl_Title)
    jr nz, .bank0_done
    ld hl, $C003
    ld b, PORTRAIT_SLOT
.bank0:
    res 3, [hl]
    ld a, l
    add a, 4
    ld l, a
    dec b
    jr nz, .bank0
.bank0_done:

    ld a, [wDxScreen]
    ld l, a
    ld h, 0
    add hl, hl
    ld de, ScreenTable
    add hl, de
    ld a, [hl+]
    ld h, [hl]
    ld l, a

    ; ScreenRecord:
    ;   +0: dw pal_ptr          (5 fade steps * 128B in DX_PAL_BANK)
    ;   +2: db spr_hi           (high byte of page-aligned 256B OAM table in Bank $10)
    ;   +3: dw bank1_tiles_ptr  (0 = none)
    ;   +5: dw attr_rle_ptr     (RLE 32x18 BG attr map into $9800; 0 = DATA SELECT, LoadDataSelect)
    ;   +7: dw stamps_ptr       (0 = none)
    ;   +9: dw extras_ptr       (0 = none: db count, then 4-byte OAM entries for slots 40 - count .. 39)
    ld a, [hl+]
    ld [wDxPalLo], a
    ld a, [hl+]
    ld [wDxPalHi], a
    ld a, [hl+]
    ld [wDxSprHi], a

    ; 1. Bank-1 tile overlays
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    push hl
    ld a, d
    or e
    jr z, .skip_tiles

    ld h, d
    ld l, e
    ld a, 1
    ldh [rVBK], a
    ld a, [hl+]
    ld b, a
    and a
    jr z, .tiles_done
.tile_loop:
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
REPT 16
    ld a, [hl+]
    ld [de], a
    inc e
ENDR
    dec b
    jr nz, .tile_loop
.tiles_done:
    xor a
    ldh [rVBK], a
.skip_tiles:

    ; 2. BG attribute map (RLE into $9800 in VBK=1)
    pop hl
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    push hl
    ld a, d
    or e
    jr z, .data_select
    ld a, 1
    ldh [rVBK], a
    ld hl, $9800
    call RleDecomp
    xor a
    ldh [rVBK], a
.attr_done:

    ; 3. Optional Bank-0 tilemap stamps, then the screen's extra sprite list
    pop hl
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    ld [wDxExtraLo], a
    ld a, [hl]
    ld [wDxExtraHi], a

    ld a, d
    or e
    jr z, .skip_stamps

    ld h, d
    ld l, e
    ld a, [hl+]
    ld b, a
    and a
    jr z, .skip_stamps
.stamp_loop:
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    ld [de], a
    dec b
    jr nz, .stamp_loop
.skip_stamps:

    ld a, [wDxScreen]
    cp NUM_PLAY_SCREENS
    call c, PortraitAll
    ld a, [wDxScreen]
    cp $03
    call z, CourseLocks
    ld a, [wDxScreen]
    cp $04
    call z, CourseLocks

    ; Upload palettes immediately while LCD is off, and arm VBlank force flag
    call UploadPalettesFast
    ld a, 1
    ld [wDxForcePal], a

    ld a, [wDxSavedLcdc]
    ld [wShadowLcdc], a
    bit 7, a
    ret z
    ldh [rLCDC], a
    ret
.data_select:
    call LoadDataSelect
    jr .attr_done

; ============================================================================
; PrepareOam - color the shadow OAM and add DX's own sprites, ready for the next OAM DMA.
; DelayStart takes its time off every fade, so a cycle more or less here can move a screen's first frames.
; ============================================================================
ColorTitle:
    call TitleColor
    jp CopyExtras

ColorPlay:
    jp PlayOverlays

PrepareOam::
    ld a, [wDxInitDone]
    cp $A5
    ret nz
    ld a, [wDxScreen]
    cp $10
    jr z, ColorTitle
    cp NUM_PLAY_SCREENS
    jr c, ColorPlay
    cp DATA_SELECT
    jp z, DataSelectOam
    call ColorOAM
    ; and on into CopyExtras

; The screen's extra sprites go in the last slots, 40 - count .. 39.
CopyExtras:
    ld hl, wDxExtraLo
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    or d
    ret z

    ld a, [de]
    inc de
    add a, a
    add a, a
    ld b, a
    cpl
    inc a
    add a, LOW($C000 + 40 * 4)
    ld l, a
    ld h, HIGH($C000)

.copy:
    ld a, [de]
    inc de
    ld [hl+], a
    dec b
    jr nz, .copy
    ret

; The portrait overlays take slots 27..39, which the game leaves empty in play. The pause
; menu fills them: then the screen splits at LY 47, the overlays above from wDxOamTop and the
; game's sprites below from a copy SnapOam colors in VBlank.
PlayOverlays:
    ; still in place since the last time: every slot carries the VRAM bank bit
    ld h, $C0
    ld l, PORTRAIT_SLOT * 4 + 3
    ld a, [hl]
FOR N, PORTRAIT_SLOT + 1, 40
    ld l, N * 4 + 3
    and [hl]
ENDR
    bit 3, a
    jr nz, .ours

    ; usually the game's own $F0 fill: then the overlays just go back in
FOR N, PORTRAIT_SLOT, 40
    ld a, [$C000 + N * 4]
    dec a
    cp 159
    jr c, .look
ENDR

    call CopyOverlays
.ours:
    xor a
    ld [wDxSplitNext], a
    jp ColorOAMLow

.look:
    ld hl, $C000 + PORTRAIT_SLOT * 4
    ld d, 40 - PORTRAIT_SLOT
.scan:
    ld a, [hl]
    dec a
    cp 159
    jr nc, .next                ; hidden
    inc l
    inc l
    inc l
    bit 3, [hl]                 ; only ours carry the VRAM bank bit
    jr z, .split                ; one of the game's own shows
    dec l
    dec l
    dec l
.next:
    ld a, l
    add a, 4
    ld l, a
    dec d
    jr nz, .scan
    call CopyOverlays
    jr .ours
.split:
    ld a, 1
    ld [wDxSplitNext], a
    ret

CopyOverlays:
    ld hl, $C000 + PORTRAIT_SLOT * 4
    ld de, wDxOverlay
REPT (40 - PORTRAIT_SLOT) * 4
    ld a, [de]
    inc e
    ld [hl+], a
ENDR
    ret

; While split: color all 40 of the game's sprites and copy them for the DMA at LY 47.
SnapOam::
    call ColorOAM
    ld hl, $C000
    ld de, wDxSnap
REPT 160
    ld a, [hl+]
    ld [de], a
    inc e
ENDR
    ret

; VBlank, after the game's VRAM list: palettes, then the title's blink swap.
VBlankVram::
    ld a, [wDxInitDone]
    cp $A5
    ret nz
    call SyncPalettesVBlank
    ld a, [wDxScreen]
    cp $10
    ret nz
    jp TitleBlink

; Mario's right eye white is painted into Bank-1 BG tiles under the eye sprites; as he winks,
; those cells switch to tiles with only the half-shut eye's white, then to tiles without any.
TitleBlink:
    ldh a, [rLY]
    cp 144
    ret c
    cp 150
    ret nc

    ld a, [$C002]
    and $60                     ; tile numbers go up by $20 per frame of the wink
    swap a
    rrca
    ld hl, wDxBlink
    ld c, [hl]
    cp c
    ret z

    ld [hl], a
    ld b, a
    ; only touch the map while it still holds the last state's first tile
    ld a, c
    call .cells
    inc hl
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [de]
    cp [hl]
    ret nz

    ld a, b
    call .cells
    ld a, [hl+]
    ld b, a

.swap:
    ld e, [hl]
    inc hl
    ld d, [hl]
    inc hl
    ld a, [hl+]
    ld [de], a
    dec b
    jr nz, .swap
    ret

; A = state: HL = its cells.
.cells:
    add a, a
    ld hl, .states
    add a, l
    ld l, a
    jr nc, :+
    inc h
:
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ret
.states:
    dw TitleBlinkOpen, TitleBlinkHalf, TitleBlinkShut

; SyncPalettesVBlank - reload the palettes when the game's BGP changed, if VBlank has room.
SyncPalettesVBlank::
    ld a, [wDisableVbl]
    and a
    ret nz
    ld a, [wDxForcePal]
    and a
    jr nz, .forced
    ld a, [wShadowBgp]
    ld b, a
    ld a, [wDxLastBgp]
    cp b
    ret z
    jp .reload
.cells:
    xor a
    ld [wDxForcePal], a
    jp ClearCells
.forced:
    cp 2
    jr z, .cells
.reload:
    ; a late VBlank can't fit 128 palette bytes: leave it for the next frame
    ldh a, [rLY]
    cp 144
    ret c
    cp 149
    ret nc
    xor a
    ld [wDxForcePal], a
    ; and on into UploadPalettesFast

; ============================================================================
; UploadPalettesFast - maps wShadowBgp to a fade step 0..4 and copies its 128 bytes via Bank 0.
; Steps in DX_PAL_BANK (5 * 128 bytes per screen):
;   0: normal ($E4 or $E1)
;   1: fade 1 ($90 / $91 / $94 / $A4 / $A0)
;   2: fade 2 ($40 / $41 / $50 / $54)
;   3: white  ($00)
;   4: dark   ($FF)
; ============================================================================
UploadPalettesFast:
    ld a, [wShadowBgp]
    ld [wDxLastBgp], a
    call BgpToStep

    ; HL = wDxPal + A * 128
    rrca
    ld c, a
    and $80
    ld e, a
    ld a, c
    and $07
    ld d, a
    ld a, [wDxPalLo]
    add a, e
    ld l, a
    ld a, [wDxPalHi]
    adc a, d
    ld h, a
    jp BlastPalBank0

BgpToStep:
    cp $E4
    jr z, .s0
    cp $E1
    jr z, .s0
    cp $00
    jr z, .s3
    cp $FF
    jr z, .s4
    cp $40
    jr z, .s2
    cp $41
    jr z, .s2
    cp $50
    jr z, .s2
    cp $90
    jr z, .s1
    cp $91
    jr z, .s1
    cp $94
    jr z, .s1
    cp $A4
    jr z, .s1
    cp $A0
    jr z, .s1

    ; any other value goes by its top two bits: 0x = step 2, 10 = step 1, 11 = step 0
    bit 7, a
    jr z, .s2
    bit 6, a
    jr z, .s1

.s0:
    xor a
    ret
.s1:
    ld a, 1
    ret
.s2:
    ld a, 2
    ret
.s3:
    ld a, 3
    ret
.s4:
    ld a, 4
    ret

; The title's 32 eye sprites always fill slots 0..31 with the same flags, so their whole
; attribute byte comes from the tile table (which also drops the game's behind-BG flag).
TitleColor:
    ld hl, $C002
    ld a, HIGH(SprTbl_Title)
    ld d, a
    ld b, 32
.loop:
    ld e, [hl]
    inc l
    ld a, [de]
    ld [hl+], a
    inc l
    inc l
    dec b
    jr nz, .loop
    ret

; ============================================================================
; ColorOAM - attr = AttrFix[attr] | SprTbl[tile]: AttrFix keeps the game's flags and moves
; OBP1 sprites to palettes 4..7; SprTbl adds the tile's palette and VRAM bank. Unrolled.
; Gameplay colors slots 0..26 first, and 27..39 only when the game uses them.
; ============================================================================
ColorOAM::
    call ColorOAMHigh
ColorOAMLow:
    ld a, [wDxSprHi]
    ld d, a
    ld b, HIGH(AttrFix)
    ld h, $C0
FOR N, PORTRAIT_SLOT - 1, -1, -1
    ld l, N * 4 + 2
    ld e, [hl]
    inc l
    ld c, [hl]
    ld a, [bc]
    ld c, a
    ld a, [de]
    or c
    ld [hl], a
ENDR
    ret

ColorOAMHigh:
    ld a, [wDxSprHi]
    ld d, a
    ld b, HIGH(AttrFix)
    ld h, $C0
FOR N, 39, PORTRAIT_SLOT - 1, -1
    ld l, N * 4 + 2
    ld e, [hl]
    inc l
    ld c, [hl]
    ld a, [bc]
    ld c, a
    ld a, [de]
    or c
    ld [hl], a
ENDR
    ret

; Course Select: STAR stays plain stone until unlocked, and TIME TRIAL gets its plaque
; color once the game draws it. The game sets wCourses while loading the screen.
CourseLocks:
    ld a, [wCourses]
    and a
    ld b, 4
    jr z, .star
    ld b, 3
.star:
    ld hl, $9800 + 9 * 32 + 5
    call .plaque

    ld a, [wCourses]
    cp 2
    ld b, 1
    jr c, .trial
    ld b, 7
.trial:
    ld hl, $9800 + 13 * 32 + 5

.plaque:
    ld a, 1
    ldh [rVBK], a
    ld c, 2
.row:
    ld e, 10
.cell:
    ld a, b
    ld [hl+], a
    dec e
    jr nz, .cell
    ld a, l
    add a, 32 - 10
    ld l, a
    jr nc, :+
    inc h
:
    dec c
    jr nz, .row
    xor a
    ldh [rVBK], a
    ret

; ============================================================================
; Gameplay portrait. The game's own tiles stay; each cell's palette and overlay sprite come
; from the record whose hash matches the tile it holds. Records: a count, then 5 * (hash, attr, y, x, tile).
; ============================================================================

; With the LCD off: match every cell to the tile it holds now and apply it.
PortraitAll:
    ld hl, wDxOamTop
    ld b, 40 * 4
    xor a
.clear:
    ld [hl+], a
    dec b
    jr nz, .clear

.cell:
    push af
    ld l, a
    ld h, 0
REPT 4
    add hl, hl
ENDR
    ld de, PORTRAIT_TILES
    add hl, de
    call TileHash
    ld b, a
    pop af
    push af
    call PortraitFind
    pop af
    push af
    call PortraitApply
    pop af
    inc a
    cp PORTRAIT_CELLS
    jr nz, .cell

    ; a VBlank while ApplyScreen waited for LCD off may have copied the old overlays
    jp CopyOverlays

; A = cell, B = hash: copy the matching (attr, y, x, tile) into wDxPending, or mark it unknown.
PortraitFind::
    push af
    ld l, a
    ld h, 0
    ld d, h
    ld e, l
    add hl, hl
    add hl, hl
    add hl, de
    ld d, h
    ld e, l
    add hl, hl
    add hl, hl
    add hl, de
    ld e, a
    ld d, 0
    add hl, de

    ld de, PortraitCells
    add hl, de
    pop af
    add a, a
    add a, a
    add a, LOW(wDxPending)
    ld e, a
    ld d, HIGH(wDxPending)
    ld a, [hl+]
    ld c, a

.try:
    ld a, [hl+]
    cp b
    jr z, .found
    inc hl
    inc hl
    inc hl
    inc hl
    dec c
    jr nz, .try

    ld a, $FF
    ld [de], a
    ret

.found:
REPT 4
    ld a, [hl+]
    ld [de], a
    inc e
ENDR
    ret

; ============================================================================
; DATA SELECT ($05). Sprites are 8x16 here: the bars' own, and the game's letters from Bank-1 pairs.
; ============================================================================

; General DMA with the LCD off: \1 = source, \2 = VRAM destination, \3 = bytes.
MACRO VRAM_DMA
    ld a, HIGH(\1)
    ldh [rHDMA1], a
    ld a, LOW(\1)
    ldh [rHDMA2], a
    ld a, HIGH(\2)
    ldh [rHDMA3], a
    ld a, LOW(\2)
    ldh [rHDMA4], a
    ld a, (\3) / 16 - 1
    ldh [rHDMA5], a
ENDM

; With the LCD off, once the game has drawn the bars.
LoadDataSelect:
    ld a, 1
    ldh [rVBK], a
    VRAM_DMA BarAttrMap, $9800, BarAttrMap.end - BarAttrMap
    VRAM_DMA BarSpriteTiles, $8000, BarSpriteTiles.end - BarSpriteTiles
    VRAM_DMA StarTiles, STAR_TILES_AT, StarTiles.end - StarTiles
    xor a
    ldh [rVBK], a

    ld hl, wDxSavedLcdc
    set 2, [hl]                 ; 8x16 sprites; the next screen sets its own LCDC

    ld hl, BarOam
    ld de, wDxBarOam
    ld b, BarOam.end - BarOam
.wram:
    ld a, [hl+]
    ld [de], a
    inc e
    dec b
    jr nz, .wram

FOR N, NUM_BARS
    ld e, N
    ld a, [$9883 + N * $80]
    ld b, a
    ld a, [$988B + N * $80]
    add a, b
    call SetBar
    ld de, $9883 + N * $80
    call nz, FillCells
ENDR
    ret

; HL = a row of BarCells, DE = the map at column 3 of a bar.
FillCells:
    ld a, 1
    ldh [rVBK], a
    ld b, 10
.cell:
    ld a, [hl+]
    ld [de], a
    set 5, e                    ; the row below
    ld [de], a
    res 5, e
    inc e
    dec b
    jr nz, .cell
    xor a
    ldh [rVBK], a
    ret

; VBlank: an erased file's icon cells take the bar's own palette. The bar's tiles went out just before.
ClearCells:
    ld a, [wDxGoneCells]
    ld l, a
    ld a, [wDxGoneCells + 1]
    ld h, a

    ld a, 1
    ldh [rVBK], a
REPT 10
    ld [hl+], a
ENDR
    ld bc, 32 - 10
    add hl, bc
REPT 10
    ld [hl+], a
ENDR

    xor a
    ldh [rVBK], a
    ret

; The game has just queued the bar at $C100: map address, tile count, tiles from column 3.
BarQueued::
    ld a, [$C101]
    rlca
    ld a, [$C100]
    rla
    sub LOW($98 * 2 + 1)        ; $9883, $9903, $9983: 0..2
    ld e, a

    ld a, [$C103]
    ld b, a
    ld a, [$C10B]
    add a, b
    call SetBar
    ret z

    ; on this screen icons can only go: the file was erased
    ld a, [$C101]
    ld [wDxGoneCells], a
    ld a, [$C100]
    ld [wDxGoneCells + 1], a

    ld a, 2
    ld [wDxForcePal], a
    ret

; E = bar, A = its look (see BarStates): gives its sprites their tiles for the next DMA.
; Out: Z if its icon cells stay as they are, else HL = their new row of BarCells.
SetBar:
    ld b, a
    ld hl, BarStates
.find:
    ld a, [hl]
    cp b
    jr z, .found
    and a
    jr z, .found                ; the last one stands for every other look
    ld a, l
    add a, 2 + BAR_SPRITES
    ld l, a
    jr .find

.found:
    inc l
    ld a, [hl+]
    ld c, a

    ld d, HIGH(wDxBarIcons)
    push de
    ld a, e
    swap a
    add a, a
    add a, LOW(wDxBarOam) + 2
    ld e, a

    ld b, BAR_SPRITES
.tile:
    ld a, [hl+]
    ld [de], a
    ld d, $C0                   ; and in shadow OAM, which DataSelectOam may leave as it is
    ld [de], a
    ld d, HIGH(wDxBarOam)
    inc e
    inc e
    inc e
    inc e
    dec b
    jr nz, .tile

    pop de
    ld a, LOW(wDxBarIcons)
    add a, e
    ld e, a
    ld a, [de]
    cp c
    ret z

    ld a, c
    ld [de], a
    add a, a
    ld b, a
    add a, a
    add a, a
    add a, b
    add a, LOW(BarCells)
    ld l, a
    ld h, HIGH(BarCells)
    or h                        ; NZ
    ret

; PrepareOam's part here: the game's letters turn to their Bank-1 pairs, then the bars' sprites.
DataSelectOam:
    ld hl, $C003
.letter:
    ld a, [hl]
    cp $F0                      ; the game's fill: no letters from here on
    jr z, .bars
    and a
    jr nz, .next                ; done already
    ld a, $08
    ld [hl-], a
    sla [hl]
    inc l
.next:
    ld a, l
    add a, 4
    ld l, a
    cp BAR_SLOT * 4
    jr c, .letter

.bars:
    ld a, [wShadowBgp]
    cp $E1
    jr z, .menu
    ; DelayStart takes the time spent here off the fade. The fade-in ends only just before the VBlank
    ; that the menu's first frame wait must catch, so take a little more than ColorOAM would.
    ld b, 107
.pad:
    dec b
    jr nz, .pad
    jr .copy

.menu:
    ; the game clears them from the first to the last: with both still ours, all are
    ld a, [$C000 + BAR_SLOT * 4 + 3]
    ld b, a
    ld a, [$C000 + 39 * 4 + 3]
    and b
    bit 3, a
    ret nz

.copy:
    ld hl, $C000 + BAR_SLOT * 4
    ld de, wDxBarOam
REPT NUM_BARS * BAR_SPRITES * 4
    ld a, [de]
    inc e
    ld [hl+], a
ENDR
    ret

; DE = RLE data, HL = destination.
RleDecomp:
.next:
    ld a, [de]
    inc de
    and a
    ret z
    bit 7, a
    jr nz, .lit
    ld b, a
    ld a, [de]
    inc de
.run:
    ld [hl+], a
    dec b
    jr nz, .run
    jr .next
.lit:
    and $7F
    ld b, a
.copy:
    ld a, [de]
    inc de
    ld [hl+], a
    dec b
    jr nz, .copy
    jr .next

INCLUDE "screen_data.inc"
