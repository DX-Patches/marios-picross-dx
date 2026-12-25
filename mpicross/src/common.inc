; Mario's Picross DX - shared constants and WRAM layout.

DEF rVBK    EQU $FF4F
DEF rLCDC   EQU $FF40
DEF rDIV    EQU $FF04
DEF rLY     EQU $FF44
DEF rIE     EQU $FFFF
DEF rHDMA1  EQU $FF51
DEF rHDMA2  EQU $FF52
DEF rHDMA3  EQU $FF53
DEF rHDMA4  EQU $FF54
DEF rHDMA5  EQU $FF55
DEF rBCPS   EQU $FF68
DEF rBCPD   EQU $FF69
DEF rOCPS   EQU $FF6A
DEF rOCPD   EQU $FF6B

DEF rROMB   EQU $2000

; Original ROM addresses & WRAM
DEF wOamUsed      EQU $C311  ; bytes of shadow OAM the game's sprites have filled this pass
DEF wCurBank      EQU $C312
DEF wShadowLcdc   EQU $C32E
DEF wShadowBgp    EQU $C32F
DEF wDisableVbl   EQU $C33E
DEF wCourses      EQU $D63B  ; Course Select: 0 = Kinoko only, 1 = Star open, 2 = Time Trial too
DEF PlaySound     EQU $03B6  ; A, C = what to play; masks VBlank until the driver is done
DEF PlaySoundMask EQU $03BB  ; past its pushes, with the sound in L
DEF LcdOff        EQU $0483
DEF OamDma        EQU $FF80
DEF OamDmaFromA   EQU $FF82  ; the game's DMA routine past its "ld a, $C0"
DEF wVblFlag      EQU $C339  ; set by the game's VBlank handler; its frame wait polls it
DEF FrameWaitPoll EQU $0013  ; the frame wait's "ld a, [hl]; and a; jr z, halt; ret"
DEF ListAdd       EQU $0738  ; queues the entry at BC in bank A; with the LCD off it goes to VRAM at once
DEF ListRun       EQU $0767  ; the game's VBlank VRAM write list
DEF StatSplitLy   EQU $0884  ; gameplay STAT handler, right after its LY 47 tile-data switch
DEF VblTail       EQU $0300  ; VBlank handler, once LCDC, scroll and joypad are done

; Free WRAM reclaimed from dead 16-byte SGB packet buffer ($C340-$C34F)
DEF wDxScreen    EQU $C340  ; current screen ID ($00..$11)
DEF wDxLastBgp   EQU $C341  ; last applied BGP
DEF wDxPalLo     EQU $C344  ; ptr to 5*128B palettes in DX_PAL_BANK
DEF wDxPalHi     EQU $C345
DEF wDxSprHi     EQU $C346  ; high byte of 256B OAM attr table in Bank $10
DEF wDxInitDone  EQU $C347  ; $A5 once initialized
DEF wDxSavedLcdc EQU $C348  ; saved LCDC during ApplyScreen
DEF wDxForcePal  EQU $C349  ; for the next VBlank: 1 = reload the palettes, 2 = ClearCells (DATA SELECT)
DEF wDxBlink     EQU $C34A  ; title: Mario's right eye on the BG: 0 open, 1 half-shut, 2 shut
DEF wDxExtraLo   EQU $C34B  ; current screen's extra sprite list (0 = none)
DEF wDxExtraHi   EQU $C34C
DEF wDxColored   EQU $C34D  ; shadow OAM state for the coming DMA (see VBlankOamTramp)
DEF wDxSplitNext EQU $C34E  ; 1 when the coming frame needs the second OAM DMA at LY 47
DEF wDxSplit     EQU $C34F  ; the same, for the frame on screen now

; $CE00..$CFFF: WRAM the game never touches (checked over every reachable screen)
DEF PORTRAIT_SLOT  EQU 27     ; gameplay portrait overlays use slots 27..39
DEF wDxOamTop      EQU $CE00  ; OAM page for the split's upper part: slots 0..26 empty, then the overlays
DEF wDxOverlay     EQU wDxOamTop + PORTRAIT_SLOT * 4  ; portrait overlay sprites for slots 27..39
DEF wDxPending     EQU $CEA0  ; per portrait cell: attr ($FF = unknown), overlay y, x, tile
DEF wDxSnap        EQU $CF00  ; colored copy of the game's OAM, shown below LY 47 while split
DEF PORTRAIT_CELLS EQU 23

; DATA SELECT: each file's bar has eight 8x16 sprites; the game's own (14 at most) go below them
DEF DATA_SELECT  EQU $05
DEF NUM_BARS     EQU 3
DEF BAR_SPRITES  EQU 8
DEF BAR_SLOT     EQU 40 - NUM_BARS * BAR_SPRITES
DEF wDxBarOam    EQU $CF00 + BAR_SLOT * 4  ; their OAM entries, at the slots' own offsets
DEF wDxBarIcons  EQU $CFA0                 ; per bar: the row of BarCells its icon cells have
DEF wDxGoneCells EQU $CFA3                 ; map address of the icon cells that VBlank turns back (see wDxForcePal)

DEF PORTRAIT_TILES EQU $8890  ; the portrait's BG tiles 137..159
DEF ERASE_ALL      EQU $07    ; the hidden "ERASE ?" screen, for all the saves at once

DEF NUM_PLAY_SCREENS EQU 3  ; screens $00..$02 show the portrait
; OAM is readied outside VBlank only from LYs where it can finish before VBlank: about 9 lines
; on play screens, 6 on the others
DEF WAIT_LAST_PLAY EQU 133
DEF WAIT_LAST_MENU EQU 136

; build.py --trace: LY at points of each VBlank, kept for 8 frames at $CFD0 (4 bytes a frame)
MACRO TRACE_AT
IF DEF(TRACE)
    ld a, [$C33A]
    and 7
    add a, a
    add a, a
    add a, LOW($CFD0) + \1
    ld l, a
    ld h, $CF
    ldh a, [rLY]
    ld [hl], a
ENDC
ENDM

DEF rOAM     EQU $FE00

DEF DX_ENGINE_BANK  EQU $10
DEF DX_PAL_BANK     EQU $11
DEF DX_LOCKOUT_BANK EQU $12
