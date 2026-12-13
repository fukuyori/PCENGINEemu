\ Timed MWR changes versus stateless helpers. Requires PCE and CHECK/EQ.
\ These checks adopt VBlank for VM/SM/SCREEN and end-of-line for CM;
\ they do not assert the hardware's sub-dot endpoint or fetch occupancy.
: MWR-TEST! ( word -- )
 9 0 VDC! DUP 255 AND 2 VDC! 8 RSHIFT 3 VDC! ;
: MWR-BLANK-LINE VISIBLE-START HEIGHT @ + SCANLINE ! VIDEO-LINE ;
: MWR-BG-SCENE
 RESET 128 5 REG! $0202 10 REG! 0 11 REG! 3 13 REG! DISPLAY-SIZE
 $A100 0 VR!
 8 0 DO $00FF $1000 I + VR! $FF00 $1008 I + VR! LOOP ;
: TEST-MWR-VERTICAL-LATCH
 RESET MWR-LATCH @ 0 S" reset clears effective MWR" CHECK
 $ABFF MWR-TEST! MWR-LATCH @ 0 S" MWR write changes no latch immediately" CHECK
 VISIBLE-START SCANLINE ! VIDEO-LINE
 MWR-LATCH @ 128 S" line end changes CM only before VBlank" CHECK
 9 REG@ $ABFF S" effective latch does not overwrite written MWR" CHECK
 MWR-BLANK-LINE MWR-LATCH @ 255 S" VBlank captures VM/SM/SCREEN without unused bits" CHECK
 0 MWR-TEST! VISIBLE-START SCANLINE ! VIDEO-LINE
 MWR-LATCH @ 127 S" active line preserves vertical fields while CM changes" CHECK
 261 SCANLINE ! VIDEO-LINE
 MWR-LATCH @ 127 S" VCE frame wrap does not substitute for VBlank MWR capture" CHECK
 MWR-BLANK-LINE MWR-LATCH @ 0 S" next VBlank captures replacement fields" CHECK
 $FFFF MWR-LATCH ! VIDEO-RESET MWR-LATCH @ 0 S" VIDEO-RESET clears stale mode latch" CHECK ;
: TEST-MWR-TIMED-BACKGROUND
 MWR-BG-SCENE 3 MWR-TEST!
 0 DRAW-LINE PIXELS @ 161 S" stateless drawing sees raw VM11 before VBlank" CHECK
 MWR-LATCH @ 0 S" raw drawing does not latch the mode" CHECK
 VISIBLE-START SCANLINE ! VIDEO-LINE
 PIXELS @ 169 S" timed background retains prior four-plane mode before VBlank" CHECK
 MWR-BLANK-LINE VISIBLE-START SCANLINE ! VIDEO-LINE
 PIXELS @ 161 S" timed background uses captured VM11 after VBlank" CHECK
 MWR-BG-SCENE 3 MWR-TEST! MWR-BLANK-LINE
 VISIBLE-START SCANLINE ! 1200 LINE-CLOCK ! 131 MWR-TEST! VIDEO-LINE
 PIXELS @ 161 S" current row keeps old CM after a late write" CHECK
 MWR-LATCH @ 131 S" CM is captured after current row renders" CHECK
 VIDEO-LINE PIXELS MAX-W CELLS + @ 168 S" following row selects CG1 without shifting color bits" CHECK
 128 MWR-TEST! VIDEO-LINE
 PIXELS MAX-W 2* CELLS + @ 168 S" raw VM change does not alter timed plane mode during active" CHECK
 MWR-BLANK-LINE VISIBLE-START SCANLINE ! VIDEO-LINE
 PIXELS @ 169 S" replacement VM takes effect after VBlank while CM remains latched" CHECK
 0 LINE-CLOCK ! ;
: TEST-MWR-SCREEN-LATCH
 MWR-BG-SCENE $50 MWR-TEST!
 BAT-WIDTH 64 S" stateless SCREEN reads written width" CHECK
 BAT-HEIGHT 64 S" stateless SCREEN reads written height" CHECK
 -1 TIMED-PALETTE ! BAT-WIDTH 32 EQ BAT-HEIGHT 32 EQ 0 TIMED-PALETTE !
 MWR-BLANK-LINE -1 TIMED-PALETTE ! BAT-WIDTH 64 EQ BAT-HEIGHT 64 EQ
 0 TIMED-PALETTE !
 0 MWR-TEST! -1 TIMED-PALETTE ! BAT-WIDTH 64 EQ BAT-HEIGHT 64 EQ
 0 TIMED-PALETTE ! MWR-BLANK-LINE
 -1 TIMED-PALETTE ! BAT-WIDTH 32 EQ BAT-HEIGHT 32 EQ 0 TIMED-PALETTE ! ;
: MWR-SPRITE-SCENE
 RESET 64 5 REG! $0202 10 REG! 0 11 REG! 3 13 REG! DISPLAY-SIZE
 16 0 DO $FFFF $4000 I + VR! $FFFF $4030 I + VR! LOOP
 64 SATB ! 32 SATB CELL+ ! $201 SATB 2 CELLS + ! 128 SATB 3 CELLS + ! ;
: TEST-MWR-TIMED-SPRITE
 MWR-SPRITE-SCENE 4 MWR-TEST!
 0 DRAW-LINE PIXELS @ 258 S" stateless sprite sees raw two-plane pair1" CHECK
 VISIBLE-START SCANLINE ! VIDEO-LINE
 PIXELS @ 265 S" timed sprite keeps prior four-plane SM before VBlank" CHECK
 MWR-BLANK-LINE VISIBLE-START SCANLINE ! VIDEO-LINE
 PIXELS @ 258 S" timed sprite adopts two-plane SM at VBlank" CHECK
 0 MWR-TEST! VIDEO-LINE
 PIXELS MAX-W CELLS + @ 258 S" active SM replacement does not change following row" CHECK
 MWR-BLANK-LINE VISIBLE-START SCANLINE ! VIDEO-LINE
 PIXELS @ 265 S" timed sprite returns to four planes after replacement VBlank" CHECK ;
: TEST-MWR-CPU-SLOT
 RESET 128 5 REG! $0202 10 REG! 0 11 REG! DISPLAY-SIZE
 VISIBLE-START SCANLINE ! 0 DMA-BLANK !
 HORIZONTAL-START DOT-DIVISOR 16 * - { start }
 3 MWR-TEST! start CPU-VRAM-SLOT? 0<> -1 S" CPU slot keeps effective VM0 before capture" CHECK
 MWR-BLANK-LINE VISIBLE-START SCANLINE !
 0 TIMED-PALETTE ! start CPU-VRAM-SLOT? 0 S" CPU slot uses effective VM11 even outside timed rendering" CHECK
 0 MWR-TEST! start CPU-VRAM-SLOT? 0 S" raw VM0 cannot reopen CPU slot before next VBlank" CHECK
 MWR-BLANK-LINE VISIBLE-START SCANLINE !
 start CPU-VRAM-SLOT? 0<> -1 S" next VBlank restores CPU slot from VM0" CHECK ;
: TEST-MWR-LATCH
 TEST-MWR-VERTICAL-LATCH TEST-MWR-TIMED-BACKGROUND TEST-MWR-SCREEN-LATCH
 TEST-MWR-TIMED-SPRITE TEST-MWR-CPU-SLOT RESET ;
