; Mario's Picross DX - hooks into original ROM and Bank 0 trampolines ($3250).

INCLUDE "common.inc"
INCLUDE "banks.inc"

SECTION "header CGB flag", ROM0[$0143]
    db $C0                      ; Game Boy Color only

SECTION "header ROM size", ROM0[$0148]
    db $04                      ; 512 KB (32 banks, MBC1)

; Entry $0100..$0103: save boot model A ($11 on CGB/GBA) in B, jump to BootCheck0
SECTION "entry hook", ROM0[$0100]
    ld b, a
    jp BootCheck0

; The game's frame wait (rst $08): ready the shadow OAM for the coming DMA before it halts.
SECTION "frame wait hook", ROM0[$000D]
    jp FrameWait

; The game's busy-wait delay ($0603, about one frame per BC) leaves OAM alone while it runs,
; as during every fade: ready OAM once and hold it until the delay ends.
; The original's inner count, less the hooks' extra cycles per pass.
DEF DELAY_COUNT EQU $06D6 - 3

SECTION "delay start hook", ROM0[$0603]
    call DelayStart

SECTION "delay end hook", ROM0[$060E]
    jp DelayEnd

; Three VRAM writers (and PortraitCopy) mask the VBlank interrupt and write in VBlank themselves; the
; handler then runs as they finish, near LY 0. OAM is readied as they start, so it can go out at once.
SECTION "masked copy hook", ROM0[$054B]
    call MaskedPrep
    ds 3, 0

SECTION "masked writer hook", ROM0[$0A84]
    call MaskedPrep
    ds 3, 0

SECTION "masked writer 2 hook", ROM0[$0CDE]
    call MaskedPrep
    ds 3, 0

; VBlank $02BD: the OAM DMA, as early as the game's own, then the game's VRAM list.
SECTION "vblank oam hook", ROM0[$02BD]
    call VBlankOamTramp
    call ListThenDx

; While the game's sprites use slots 27..39 (the pause menu), the overlays show above LY 47
; from their own OAM page and the game's sprites below it, from a colored copy made here.
SECTION "vblank tail hook", ROM0[VblTail]
    call SnapForSplit

; Gameplay STAT at LY 47: while split, swap the game's sprites in.
SECTION "stat split hook", ROM0[StatSplitLy]
    call StatSplit

; VBlank $02DF..$02EA (12 bytes): skip DMG BGP/OBP0/OBP1 writes (handled at the start of VBlank)
SECTION "vblank pal hook", ROM0[$02DF]
    ld hl, $C332
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    nop

; FadeIn $040D..$0413 (7 bytes): hook every screen transition (C = screen ID $00..$11)
SECTION "fadein hook", ROM0[$040D]
    call FadeInTramp
    nop
    nop
    nop
    nop

; The game fades its hidden "ERASE ?" screen (Up + Left + SELECT at power-on) in with the 15x15
; puzzle's ID, so the screen gets the one ID the game never uses.
SECTION "erase all screen id", ROM0[$1D52]
    db ERASE_ALL

; The game's VBlank-paced VRAM copy ($0538) writes 32 bytes per VBlank with the VBlank
; interrupt off, and its slow loop leaves too little VBlank to recolor after a chunk.
; Copies that write the portrait run here instead, at the same 32 bytes per VBlank.
SECTION "copy start hook", ROM0[$0545]
    call PortraitCopy

; After a cleared puzzle, each select screen's animation starts by clearing and redrawing the sprites,
; with no frame wait after the fade. The original's fade ends late enough for VBlank to come first.
SECTION "select redraw hook", ROMX[$4721], BANK[1]
    call ClearOamForRedraw

SECTION "easy select redraw hook", ROMX[$5529], BANK[1]
    call ClearOamForRedraw

; DATA SELECT's two bar routines, picked and plain, end by queueing the bar for VBlank.
SECTION "picked bar hook", ROMX[$4A54], BANK[2]
    jp BarDrawn

SECTION "plain bar hook", ROMX[$4B9B], BANK[2]
    jp BarDrawn

; Pause, SAVE, YES: the sound that closes the menu, one call for each kind of puzzle screen.
SECTION "easy save sound hook", ROMX[$629B], BANK[1]
    ld l, 2
    call SaveSound

SECTION "time trial save sound hook", ROMX[$6716], BANK[1]
    ld l, 2
    call SaveSound

SECTION "course save sound hook", ROMX[$6DFF], BANK[1]
    ld l, 2
    call SaveSound

; ---- Bank 0 trampolines in the unused $3250..$37FF (1,458 bytes of $00) ----
SECTION "bank 0 trampolines", ROM0[$3250]

BootCheck0:
    ld a, b
    cp $11
    jp z, $0150
    ld a, DX_LOCKOUT_BANK
    ld [rROMB], a
    jp Lockout

; Runs in the game's frame wait, after it clears the VBlank flag: ready OAM now, so the
; VBlank handler only has to start the DMA. The original wait keeps BC and DE.
FrameWait:
    ld hl, wVblFlag
    xor a
    ld [hl], a
    push bc
    push de
    call ReadyOam
    jr c, .wait

    ld hl, wVblFlag
    ; if VBlank came meanwhile, its handler readied OAM itself
    di
    ld a, [hl]
    and a
    jr nz, .late
    inc a
    ld [wDxColored], a
.late:
    ei

.wait:
    pop de
    pop bc
    ld hl, wVblFlag
    jp FrameWaitPoll

; Readies OAM if that can finish before VBlank. Out: carry clear if it did.
ReadyOam:
    ld a, [wDxInitDone]
    cp $A5
    jr nz, .no
    ld a, [wDxScreen]
    cp NUM_PLAY_SCREENS
    ld c, WAIT_LAST_PLAY + 1
    jr c, .limit
    ld c, WAIT_LAST_MENU + 1
.limit:
    ldh a, [rLY]
    cp 144
    jr nc, .go
    cp c
    jr nc, .no

.go:
    ld a, [wCurBank]
    push af
    ld a, DX_ENGINE_BANK
    ld [wCurBank], a
    ld [rROMB], a
    call PrepareOam
    pop af
    ld [wCurBank], a
    ld [rROMB], a
    and a
    ret

.no:
    scf
    ret

DelayStart:
    ld a, [wDxColored]
    cp 2
    jr z, .held
    push bc
    push hl
    ldh a, [rDIV]
    push af

    ld a, [wCurBank]
    push af
    ld a, DX_ENGINE_BANK
    ld [wCurBank], a
    ld [rROMB], a
    call PrepareOam
    pop af
    ld [wCurBank], a
    ld [rROMB], a

    ; shorten this pass by the time PrepareOam took (9 loop passes per DIV tick)
    pop af
    ld c, a
    ldh a, [rDIV]
    sub c
    ld l, a
    ld h, 0
    ld d, h
    ld e, l
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, de

    ld a, LOW(DELAY_COUNT)
    sub l
    ld e, a
    ld a, HIGH(DELAY_COUNT)
    sbc h
    ld d, a
    jr nc, .counted
    ld de, 1

.counted:
    pop hl
    pop bc
    ld a, 2
    ld [wDxColored], a
    ret

.held:
    ld de, DELAY_COUNT
    ret

DelayEnd:
    dec bc
    ld a, b
    or c
    jp nz, $0603
    ld [wDxColored], a
    ret

; Waits for LY < 128 as the writers do, then readies OAM for the handler that runs as they end.
MaskedPrep:
.wait:
    ldh a, [rLY]
    cp $80
    jr nc, .wait

    push bc
    push de
    push hl
    ldh a, [rLCDC]
    add a, a
    jr nc, .not_ready
    call ReadyOam
    ld a, 3
    jr nc, .ready
.not_ready:
    xor a

.ready:
    ld [wDxColored], a
    pop hl
    pop de
    pop bc
    ret

; wDxColored: 0 = not ready (prepare in VBlank), 1 = ready for one DMA, 2 = held through a
; delay, 3 = ready if this VBlank comes as a masked writer unmasks it.
VBlankOamTramp:
    ld a, [wDxColored]
    and a
    jr z, .late
    cp 3
    jr z, .masked
    dec a
    jr nz, .dma

.used:
    ld [wDxColored], a
.dma:
    TRACE_AT 0
    ld a, [wDxSplitNext]
    ld [wDxSplit], a
    and a
    jp z, OamDma
    ld a, HIGH(wDxOamTop)
    jp OamDmaFromA

.masked:
    ; the interrupted PC sits above our return address and the handler's four pushes
    ld hl, sp + 10
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld de, MaskedEnds
    ld b, 4

.find:
    ld a, [de]
    inc de
    cp l
    ld a, [de]
    inc de
    jr nz, .next
    cp h
    jr z, .masked_ok
.next:
    dec b
    jr nz, .find
    xor a
    ld [wDxColored], a
    jr .late

.masked_ok:
    xor a
    jr .used

.late:
IF DEF(TRACE)
    ld hl, sp + 10
    ld a, [hl+]
    ld [$CFF0], a
    ld a, [hl]
    ld [$CFF1], a
    ldh a, [rLY]
    ld [$CFF2], a
    ld a, [$C33A]
    ld [$CFF3], a
ENDC

    ld a, [wCurBank]
    push af
    ld a, DX_ENGINE_BANK
    ld [wCurBank], a
    ld [rROMB], a
    call PrepareOam
    pop af
    ld [wCurBank], a
    ld [rROMB], a
    jr .dma

; where the three masked writers unmask VBlank
MaskedEnds:
    dw $0598, $0AEB, $0D37, PortraitCopyUnmasked

; The game's VBlank VRAM list first, then DX's palette and blink writes.
ListThenDx:
    TRACE_AT 1
    call ListRun
    TRACE_AT 2
    ld a, [wCurBank]
    push af
    ld a, DX_ENGINE_BANK
    ld [wCurBank], a
    ld [rROMB], a
    call VBlankVram
    pop af
    ld [wCurBank], a
    ld [rROMB], a
    TRACE_AT 3
    ret

; Replaces the "ld a, [$C31A]" at the handler's tail; runs while the LY 47 swap is far off.
SnapForSplit:
    ld a, [wDxSplit]
    and a
    jr z, .done
    ld a, [wCurBank]
    push af
    ld a, DX_ENGINE_BANK
    ld [wCurBank], a
    ld [rROMB], a
    call SnapOam
    pop af
    ld [wCurBank], a
    ld [rROMB], a
.done:
    ld a, [$C31A]
    ret

; Replaces the handler's "ld hl, $D80D"; the DMA lands on lines 47..49, which hold no sprites.
StatSplit:
    ld a, [wDxSplit]
    and a
    jr z, .done
    ld a, HIGH(wDxSnap)
    call OamDmaFromA
.done:
    ld hl, $D80D
    ret

; Helper in Bank 0: Bank $10 can't map in DX_PAL_BANK ($11) under its own code, so this copies the 128 bytes.
BlastPalBank0::
    ld a, DX_PAL_BANK
    ld [rROMB], a
    call $4000                  ; WritePal128Fast in DX_PAL_BANK (HL = src)
    ld a, DX_ENGINE_BANK
    ld [rROMB], a
    ret

; Preserves B, C, DE, HL for the original 4-step DMG fade loop at $0414.
FadeInTramp:
    push bc
    push de
    push hl
    ld a, [wCurBank]
    push af
    ld a, DX_ENGINE_BANK
    ld [wCurBank], a
    ld [rROMB], a
    call ApplyScreen
    pop af
    ld [wCurBank], a
    ld [rROMB], a
    pop hl
    pop de
    pop bc
    ret

; Called at $0545 in place of the copy's bank switch: A = source bank, HL = source,
; DE = destination, BC = length; the copy pushed the caller's bank just before.
PortraitCopy:
    ld [rROMB], a
    ld a, [wDxScreen]
    cp NUM_PLAY_SCREENS
    ret nc
    ld a, c
    and 31
    ret nz

    ; only copies that reach the portrait's tiles: DE < $8A00 and DE + BC > PORTRAIT_TILES
    ld a, d
    cp HIGH($8A00)
    ret nc
    push hl
    ld h, d
    ld l, e
    add hl, bc
    ld a, l
    sub LOW(PORTRAIT_TILES + 1)
    ld a, h
    sbc HIGH(PORTRAIT_TILES + 1)
    pop hl
    ret c

    pop af                      ; this routine finishes the copy and returns to its caller

    ; the game's pacing: VBlank interrupt off, one 32-byte chunk per VBlank
    ldh a, [rIE]
    push af
    call MaskedPrep
    ldh a, [rIE]
    res 0, a
    ldh [rIE], a

    ; each chunk's cells are looked up while VBlank is masked, so the game's timing stays the original's
.next_chunk:
    call FindChunkCells

.chunk:
    ldh a, [rLY]
    cp $90
    jr c, .chunk
    ld a, [wShadowLcdc]
    set 4, a
    ldh [rLCDC], a
REPT 32
    ld a, [hl+]
    ld [de], a
    inc de
ENDR

    push bc
    push de
    push hl
    call PortraitChunk
    pop hl
    pop de
    pop bc

    ld a, c
    sub 32
    ld c, a
    jr nc, :+
    dec b
:
    ld a, b
    or c
    jr z, .done

.vbl_end:
    ldh a, [rLY]
    cp $90
    jr nc, .vbl_end
    jp .next_chunk

.done:
    ; as the original: restore LCDC once more and let this VBlank pass before the interrupt
.wait_vbl:
    ldh a, [rLY]
    cp $90
    jr c, .wait_vbl
    ld a, [wShadowLcdc]
    set 4, a
    ldh [rLCDC], a

.wait_out:
    ldh a, [rLY]
    cp $80
    jr nc, .wait_out
    pop af
    ldh [rIE], a

PortraitCopyUnmasked:
    pop af
    ld [wCurBank], a
    ld [rROMB], a
    ret

; HL = tile: rlca / add over its first 14 bytes (rows 0..6; the timer redraws row 7).
TileHash::
    xor a
REPT 14
    rlca
    add a, [hl]
    inc hl
ENDR
    ret

; HL = source, DE = destination of the next 32 bytes: find the plan for each portrait cell in them.
FindChunkCells:
    push bc
    push de
    push hl
    ld b, 2

.tile:
    push bc
    ld a, e
    sub LOW(PORTRAIT_TILES)
    ld c, a
    ld a, d
    sbc HIGH(PORTRAIT_TILES)
    jr c, .next
    cp 2
    jr nc, .next
    ld b, a
    ld a, c
    and $F0
    or b
    swap a
    cp PORTRAIT_CELLS
    jr nc, .next
    ld c, a
    push de
    push hl
    call TileHash
    ld b, a

    ld a, [wCurBank]
    push af
    ld a, DX_ENGINE_BANK
    ld [wCurBank], a
    ld [rROMB], a
    ld a, c
    call PortraitFind
    pop af
    ld [wCurBank], a
    ld [rROMB], a
    pop hl
    pop de

.next:
    pop bc

    ld a, 16
    add a, l
    ld l, a
    jr nc, :+
    inc h
:

    ld a, 16
    add a, e
    ld e, a
    jr nc, :+
    inc d
:

    dec b
    jr nz, .tile

    pop hl
    pop de
    pop bc
    ret

; DE = the copy's next destination: apply the cells in the 32 bytes before it.
PortraitChunk:
    ld a, [wDxScreen]
    cp NUM_PLAY_SCREENS
    ret nc

    ld a, e
    sub LOW(PORTRAIT_TILES + 1)
    ld l, a
    ld a, d
    sbc HIGH(PORTRAIT_TILES + 1)
    ret c
    cp 2
    ret nc
    ld h, a
    ld a, l
    and $F0
    or h
    swap a
    cp PORTRAIT_CELLS
    jr c, .last_ok
    ld a, PORTRAIT_CELLS - 1

.last_ok:
    ld c, a

    ld a, e
    sub LOW(PORTRAIT_TILES + 32)
    ld l, a
    ld a, d
    sbc HIGH(PORTRAIT_TILES + 32)
    ld b, 0
    jr c, .first_ok
    ld h, a
    ld a, l
    and $F0
    or h
    swap a
    ld b, a

.first_ok:
    ld a, c
    cp b
    ret c

.cell:
    push bc
    ld a, b
    call PortraitApply
    pop bc
    ld a, b
    inc b
    cp c
    jr c, .cell
    ret

; A = cell: apply wDxPending to its attribute and overlay slot. Needs VRAM and OAM access.
PortraitApply::
    ld c, a
    add a, a
    add a, a
    add a, LOW(wDxPending)
    ld l, a
    ld h, HIGH(wDxPending)
    ld a, [hl+]
    cp $FF
    ret z
    ld b, a

    ld e, c
    ld d, HIGH(PortraitMap)
    ld a, [de]
    ld e, a
    ld d, $98
    ld a, 1
    ldh [rVBK], a
    ld a, b
    ld [de], a
    xor a
    ldh [rVBK], a

    ld a, c
    add a, LOW(PortraitSlot)
    ld e, a
    ld d, HIGH(PortraitSlot)
    ld a, [de]
    cp $FF
    ret z
    ld e, a
    ld d, HIGH(wDxOamTop)
    ld a, [hl+]
    ld [de], a
    inc e
    ld a, [hl+]
    ld [de], a
    inc e
    ld a, [hl]
    ld [de], a
    inc e

    ld a, c
    add a, LOW(PortraitObjAttr)
    ld c, a
    ld b, HIGH(PortraitObjAttr)
    ld a, [bc]
    ld [de], a

    ; the copy keeps the VBlank interrupt off, so no OAM DMA runs until it ends: write OAM
    ; itself, and the shadow OAM readied for the DMA that follows
    ld a, e
    sub 3
    ld l, a
    ld e, a
    ld h, d
    ld d, HIGH(rOAM)
    ld b, $C0
REPT 4
    ld a, [hl+]
    ld [de], a
    ld c, e
    ld [bc], a
    inc e
ENDR
    ret

; The game's OAM clear ($05B6), 10 lines faster: with it, the redraw takes up to 26 lines.
; Close to VBlank it waits, or a half-drawn list would show for a frame.
ClearOamForRedraw:
    ldh a, [rLY]
    cp 112
    jr nc, ClearOamForRedraw

    ld a, $F0
    ld hl, $C000
.clear:
REPT 8
    ld [hl+], a
ENDR
    bit 0, h
    jr z, .clear

    xor a
    ld [wOamUsed], a
    ret

; The bar's sprites change in the same VBlank as its tiles, so no VBlank may come between the two, nor so
; soon after them that OAM isn't ready. While the screen still loads, LoadDataSelect does this.
BarDrawn:
    ld a, [wDxScreen]
    cp DATA_SELECT
    jr nz, .queue

.wait:
    ldh a, [rLY]
    cp 144
    jr nc, .go
    cp WAIT_LAST_MENU - 8
    jr nc, .wait

.go:
    di
    call .queue
    ld a, [wCurBank]
    push af
    ld a, DX_ENGINE_BANK
    ld [wCurBank], a
    ld [rROMB], a
    call BarQueued
    pop af
    ld [wCurBank], a
    ld [rROMB], a
    ei
    ret

.queue:
    xor a
    ld bc, $C100
    jp ListAdd

; Sound 2, 3. The call masks VBlank for 20 lines; begun late, it would hold VBlank into the next picture,
; whose top lines (the clues) then show the lower half's tiles. Without a wait, VBlank is masked on the same
; cycle as by PlaySound, or the 60 frames the game waits next could start one frame later.
SaveSound:
    ldh a, [rLY]
    sub 144 - 19
    cp 19
    jr c, SaveSound
    ; the callers need no register back, so room on the stack is enough
    add sp, -8
    jp PlaySoundMask
