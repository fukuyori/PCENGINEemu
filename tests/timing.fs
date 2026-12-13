\ Scanline and transfer regressions. Included by tests/run.fs in PCE.
VARIABLE WRITE-COUNT VARIABLE FIRST-WRITE VARIABLE LAST-WRITE
: CLOCKED-IO! { val port -- }
 port $1000 = IF
  WRITE-COUNT @ 0= IF MASTER-CLOCK @ FIRST-WRITE ! THEN
  MASTER-CLOCK @ LAST-WRITE ! 1 WRITE-COUNT +!
 THEN val port MACHINE-IO! ;
: TEST-TRANSFER-CLOCK
 RESET CLEAN 255 MPR C! 1 FAST ! 0 P !
 $D3 0 CODE $00 1 CODE $22 2 CODE $00 3 CODE $10 4 CODE 200 5 CODE 0 6 CODE
 0 $1FFA CODE $E1 $1FFB CODE
 0 0 TIMER-WRITE 1 1 TIMER-WRITE
 0 WRITE-COUNT ! 0 FIRST-WRITE ! 0 LAST-WRITE !
 ['] CLOCKED-IO! IS IO! MACHINE-STEP ['] MACHINE-IO! IS IO!
 WRITE-COUNT @ 200 S" TIN writes every byte" CHECK
 FIRST-WRITE @ 51 S" block setup advances clocks before first write" CHECK
 LAST-WRITE @ 3633 S" TIN byte writes have different timestamps" CHECK
 MASTER-CLOCK @ 3651 S" transfer clocks counted once" CHECK
 SCANLINE @ 2 S" scanlines advance during TIN" CHECK
 LINE-CLOCK @ 921 S" scanline remainder after TIN" CHECK
 TIMER-IRQ @ 4 S" timer request latched during TIN" CHECK
 PC @ $E007 S" IRQ does not interrupt a block transfer" CHECK
 SP @ 255 S" TIN restores its stack before IRQ" CHECK
 MACHINE-STEP PC @ $E100 S" pending IRQ delivered after TIN" CHECK
 MASTER-CLOCK @ 3675 S" IRQ clocks counted once" CHECK
 \ CPU-only STEP still has no peripheral side effects after the machine run.
 CLEAN 255 MPR C! $D3 0 CODE $00 1 CODE $22 2 CODE $00 3 CODE $10 4 CODE 1 5 CODE 0 6 CODE
 MASTER-CLOCK @ >R STEP MASTER-CLOCK @ R> S" standalone STEP remains CPU-only" CHECK ;
: SCROLL-SCENE
 VIDEO-RESET 128 5 VD! 7 11 VD! 7 13 VD! DISPLAY-SIZE
 $100 0 VR! $101 32 VR!
 8 0 DO $00FF $1000 I + VR! $FF00 $1010 I + VR! LOOP
 $0F02 12 VD! ;
: TEST-SCROLL-LATCH
 SCROLL-SCENE VISIBLE-START SCANLINE ! VIDEO-LINE
 PIXELS @ 1 S" first display row starts at BYR" CHECK
 VIDEO-LINE VIDEO-LINE 5 8 VD! VIDEO-LINE
 PIXELS MAX-W 3 * CELLS + @ 1 S" next scanline uses written BYR plus one" CHECK
 VIDEO-LINE PIXELS MAX-W 4 * CELLS + @ 1 S" BYR counter increments after split" CHECK
 VIDEO-LINE PIXELS MAX-W 5 * CELLS + @ 2 S" BYR counter reaches the next tile row" CHECK
 8 REG@ 5 S" internal scroll counter does not overwrite BYR" CHECK
 0 8 VD! VIDEO-LINE
 PIXELS MAX-W 6 * CELLS + @ 1 S" a later BYR write restarts the scroll counter" CHECK
 VISIBLE-START SCANLINE ! VIDEO-LINE PIXELS @ 1 S" next frame reloads BYR" CHECK
 VIDEO-RESET $0F02 12 VD! VISIBLE-START 20 S" VSW and VDS offsets" CHECK ;
: LATCH-SCENE
 RESET SCROLL-SCENE $0202 10 VD! 0 11 VD! DISPLAY-SIZE
 $101 1 VR! VISIBLE-START SCANLINE ! ;
: TEST-SCROLL-PHASE
 3 0 DO
  LATCH-SCENE I CCONTROL !
  1200 DEVICE-TICK 8 7 VD! 165 DEVICE-TICK
  PIXELS @ 1 S" late BXR write cannot recolor past pixels" CHECK
  1365 DEVICE-TICK PIXELS MAX-W CELLS + @ 2 S" next line uses late BXR write" CHECK
  LATCH-SCENE I CCONTROL !
  1200 DEVICE-TICK 8 8 VD! 165 DEVICE-TICK
  PIXELS @ 1 S" late BYR write cannot recolor past pixels" CHECK
  1365 DEVICE-TICK PIXELS MAX-W CELLS + @ 2 S" next line uses late BYR plus one" CHECK
  8 REG@ 8 S" latch increment does not change BYR register" CHECK
  LATCH-SCENE I CCONTROL !
  HORIZONTAL-START DOT-DIVISOR 32 * - 1- DEVICE-TICK
  8 7 VD! 1 DEVICE-TICK
  1365 LINE-CLOCK @ - DEVICE-TICK
  PIXELS @ 2 S" BXR before horizontal latch is used in this line" CHECK
  LATCH-SCENE I CCONTROL !
  HORIZONTAL-START DOT-DIVISOR 32 * - 1+ DEVICE-TICK
  8 7 VD! 1365 LINE-CLOCK @ - DEVICE-TICK
  PIXELS @ 1 S" BXR after horizontal latch waits for next line" CHECK
 LOOP ;
: TEST-RASTER-TIMING
 VIDEO-RESET 4 5 VD! $0F02 12 VD! $FC40 6 VD!
 VISIBLE-START 1- 0 DO VIDEO-LINE LOOP VIDEO-LINE
 VSTATUS @ 4 AND 4 S" RCR64 occurs before the first visible line" CHECK
 VIRQ @ 0<> -1 S" RCR64 raises IRQ when enabled" CHECK
 0 VDC@ DROP 65 6 VD! VIDEO-LINE
 VSTATUS @ 4 AND 4 S" RCR65 is the first visible line" CHECK
 0 VDC@ DROP HEIGHT @ 64 + 6 VD!
 HEIGHT @ 2 - 0 DO VIDEO-LINE LOOP VIDEO-LINE
 VSTATUS @ 4 AND 4 S" final visible raster is height plus 64" CHECK
 0 VDC@ DROP HEIGHT @ 65 + 6 VD! VIDEO-LINE
 VSTATUS @ 4 AND 4 S" raster counter continues into blanking" CHECK ;
: TEST-SAT-TIMING
 3 0 DO
  RESET I CCONTROL ! 1 15 VD! $300 19 VD! $BEEF $300 VR! $CAFE $3FF VR!
  VISIBLE-START HEIGHT @ + SCANLINE ! VIDEO-LINE
  SATB @ 0 S" SATB start does not copy data immediately" CHECK
  VSTATUS @ 8 AND 0 S" SATB completion flag stays clear at start" CHECK
  VIRQ @ 0 S" SATB IRQ is not raised at transfer start" CHECK
  DOT-DIVISOR 8 * { gap } DOT-DIVISOR 1024 * { work }
  1365 gap - { available }
  work available 1- + available / gap * work + { duration }
  gap DOT-DIVISOR 4 * + 1- DEVICE-TICK
  SATB @ 0 S" SATB first word waits HSYNC and four permitted dots" CHECK
  1 DEVICE-TICK SATB @ $BEEF S" device tick transfers SATB first word" CHECK
  duration MASTER-CLOCK @ - 1- DEVICE-TICK
  SATB 255 CELLS + @ 0 S" SATB last word waits for its transfer slot" CHECK
  VSTATUS @ 8 AND 0 S" SATB is incomplete one clock before last word" CHECK
  1 DEVICE-TICK SATB 255 CELLS + @ $CAFE S" device tick transfers SATB last word" CHECK
  VSTATUS @ 8 AND 8 S" SATB completion coincides with last word" CHECK
  VIRQ @ 0<> -1 S" clocked SATB completion raises IRQ" CHECK
  MASTER-CLOCK @ duration S" SATB transfer includes configured HSYNC pauses" CHECK
  0 VDC@ DROP VIRQ @ 0 S" status read acknowledges SATB IRQ" CHECK
 LOOP ;
: MOVE-CLOCK { opcode divisor -- }
 RESET CLEAN divisor 3 = IF 1 FAST ! THEN
 opcode 0 CODE $00 1 CODE $22 2 CODE $00 3 CODE $23 4 CODE 4 5 CODE 0 6 CODE
 MACHINE-STEP
 CYCLES @ 41 S" block CPU cycles stay unchanged" CHECK
 MASTER-CLOCK @ 41 divisor * S" block honors fast/slow divider" CHECK
 CLOCKED-CYCLES @ 41 S" all five moves advance peripherals in slices" CHECK
 CPU-ACTIVE @ 0 S" successful machine step leaves no active hook" CHECK ;
: FAILING-IO! 2DROP -4788 THROW ;
: TEST-BLOCK-LIFECYCLE
 $73 3 MOVE-CLOCK $C3 3 MOVE-CLOCK $D3 3 MOVE-CLOCK $E3 3 MOVE-CLOCK $F3 3 MOVE-CLOCK
 $73 12 MOVE-CLOCK $C3 12 MOVE-CLOCK $D3 12 MOVE-CLOCK $E3 12 MOVE-CLOCK $F3 12 MOVE-CLOCK
 RESET CLEAN 255 MPR C! 1 FAST !
 $D3 0 CODE $00 1 CODE $22 2 CODE $00 3 CODE $10 4 CODE 1 5 CODE 0 6 CODE
 ['] FAILING-IO! IS IO! ['] MACHINE-STEP CATCH ['] MACHINE-IO! IS IO!
 -4788 S" machine step propagates device failure" CHECK
 CPU-ACTIVE @ 0 S" failing machine step disables the peripheral hook" CHECK
 RESET CPU-ACTIVE @ 0 S" reset disables peripheral hook" CHECK
 MASTER-CLOCK @ 0 S" reset clears partial transfer clocks" CHECK ;
: TEST-PALETTE-TIMING
 VIDEO-RESET $0202 10 VD! 0 11 VD! 1 13 VD! DISPLAY-SIZE
 0 CCONTROL ! DOT-DIVISOR 4 EQ HORIZONTAL-START 192 EQ
 1 CCONTROL ! DOT-DIVISOR 3 EQ HORIZONTAL-START 144 EQ
 2 CCONTROL ! DOT-DIVISOR 2 EQ HORIZONTAL-START 96 EQ
 3 CCONTROL ! DOT-DIVISOR 2 EQ 0 CCONTROL !
 0 LINE-CLOCK ! $038 0 COLOR! VIDEO-LINE
 VISIBLE-START SCANLINE !
 196 LINE-CLOCK ! $1C0 0 COLOR!
 200 LINE-CLOCK ! $1FF 1 COLOR!
 208 LINE-CLOCK ! $007 0 COLOR!
 224 LINE-CLOCK ! $1F8 0 COLOR!
 VIDEO-LINE
 FRAME-RGB L@ $FF0000 S" pixel before palette write keeps previous color" CHECK
 FRAME-RGB 4 + L@ $00FF00 S" palette write takes effect at its horizontal clock" CHECK
 FRAME-RGB 12 + L@ $00FF00 S" write to another color does not affect color zero" CHECK
 FRAME-RGB 16 + L@ $0000FF S" second palette change in the same line" CHECK
 FRAME-RGB 28 + L@ $0000FF S" write after active pixels does not recolor the row" CHECK
 COLOR-COUNT @ 0 S" scanline consumes its palette history" CHECK
 VIDEO-LINE FRAME-RGB MAX-W 4 * + L@ $FFFF00 S" next line inherits a blanking palette write" CHECK
 0 LINE-CLOCK !
 VIDEO-RESET $0202 10 VD! 0 11 VD! 0 13 VD! DISPLAY-SIZE
 1 CCONTROL ! 0 LINE-CLOCK ! $038 0 COLOR! VIDEO-LINE VISIBLE-START SCANLINE !
 153 LINE-CLOCK ! $007 0 COLOR! VIDEO-LINE
 FRAME-RGB 8 + L@ $FF0000 S" three-clock dot stays red until x3" CHECK
 FRAME-RGB 12 + L@ $0000FF S" three-clock dot changes at x3" CHECK
 0 LINE-CLOCK !
 VIDEO-RESET $0202 10 VD! 0 11 VD! 0 13 VD! DISPLAY-SIZE
 2 CCONTROL ! $038 0 COLOR! VIDEO-LINE VISIBLE-START SCANLINE !
 104 LINE-CLOCK ! $007 0 COLOR! VIDEO-LINE
 FRAME-RGB 12 + L@ $FF0000 S" two-clock dot stays red until x4" CHECK
 FRAME-RGB 16 + L@ $0000FF S" two-clock dot changes at x4" CHECK
 0 LINE-CLOCK ! ;
: IO-INSTRUCTION { opcode low high -- }
 RESET CLEAN 255 MPR C! 1 FAST !
 opcode 0 CODE low 1 CODE high 2 CODE MACHINE-STEP ;
: TEST-VIDEO-WAITS
 $AD $04 $04 IO-INSTRUCTION CYCLES @ 6 S" VCE read adds one wait cycle" CHECK MASTER-CLOCK @ 18 EQ
 $8D $04 $04 IO-INSTRUCTION CYCLES @ 6 S" VCE write adds one wait cycle" CHECK MASTER-CLOCK @ 18 EQ
 $9C $02 $04 IO-INSTRUCTION CYCLES @ 6 S" STZ VCE adds one wait cycle" CHECK
 $03 $00 $00 IO-INSTRUCTION CYCLES @ 5 S" ST0 immediate adds VDC wait" CHECK MASTER-CLOCK @ 15 EQ
 $0E $04 $04 IO-INSTRUCTION CYCLES @ 9 S" read-modify-write pays two video waits" CHECK
 $8D $00 $08 IO-INSTRUCTION CYCLES @ 5 S" PSG write has no video wait" CHECK
 $AD $00 $0C IO-INSTRUCTION CYCLES @ 5 S" timer read has no video wait" CHECK
 RESET CLEAN 255 MPR C! 1 FAST !
 $D3 0 CODE $00 1 CODE $22 2 CODE $04 3 CODE $04 4 CODE 200 5 CODE 0 6 CODE
 MACHINE-STEP CYCLES @ 1417 S" block transfer includes video wait per byte" CHECK
 MASTER-CLOCK @ 4251 S" block video waits advance clock exactly once" CHECK
 CLOCKED-CYCLES @ 1417 S" all block video waits consumed before return" CHECK ;
: TEST-SPEED-CHANGE
 RESET CLEAN $D4 0 CODE $54 1 CODE $EA 2 CODE
 MACHINE-STEP CYCLES @ 3 EQ MASTER-CLOCK @ 27 S" CSH final cycle uses fast clock" CHECK
 MACHINE-STEP CYCLES @ 6 EQ MASTER-CLOCK @ 45 S" CSL final cycle uses slow clock" CHECK
 MACHINE-STEP CYCLES @ 8 EQ MASTER-CLOCK @ 69 S" next instruction uses slow clock" CHECK ;

\ Failures from both in-instruction transfers and final peripheral advancement
\ must unwind the frame target and leave standalone CPU stepping inactive.
: FAILING-PCM -4789 THROW ;
: TEST-FRAME-LIFECYCLE
 RESET CLEAN 255 MPR C! 1 FAST !
 $D3 0 CODE $00 1 CODE $22 2 CODE $00 3 CODE $10 4 CODE 1 5 CODE 0 6 CODE
 ['] FAILING-IO! IS IO! ['] RUN-FRAME CATCH ['] MACHINE-IO! IS IO!
 -4788 S" frame propagates transfer IO error" CHECK
 CPU-ACTIVE @ 0 S" frame IO error disables peripheral hook" CHECK
 RESET CLEAN $EA 0 CODE
 PCM-CAPACITY PCM-SIZE ! ['] FAILING-PCM IS PCM-FULL
 21477269 SAMPLE-CLOCK !
 ['] RUN-FRAME CATCH -4789 S" frame propagates final device error" CHECK
 CPU-ACTIVE @ 0 S" final device error disables peripheral hook" CHECK
 RESET CLEAN 255 MPR C! 1 FAST !
 $D3 0 CODE $00 1 CODE $22 2 CODE $00 3 CODE $10 4 CODE 1 5 CODE 0 6 CODE
 PCM-CAPACITY PCM-SIZE ! ['] FAILING-PCM IS PCM-FULL
 21477269 SAMPLE-CLOCK !
 ['] RUN-FRAME CATCH -4789 S" frame propagates in-transfer audio error" CHECK
 CPU-ACTIVE @ 0 S" transfer audio error disables peripheral hook" CHECK
 RESET CLEAN $80 0 CODE $FE 1 CODE
 RUN-FRAME FRAME# @ 1 S" successful frame reaches next frame" CHECK
 CPU-ACTIVE @ 0 S" successful frame disables peripheral hook" CHECK
 RESET ;
