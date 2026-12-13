\ Display-cycle entry cancels VRAM-to-VRAM DMA outside BURST.
\ Register/phase retention at cancellation is the chosen reference model;
\ these retained values and exact hardware endpoints are not claimed measured.
: CANCEL-BASE { mode -- }
 VIDEO-RESET mode CCONTROL ! 128 5 VD! 0 11 REG! 3 13 REG! DISPLAY-SIZE
 2 15 VD! ;
: CANCEL-QUEUE
 $1234 $100 VR! $5678 $101 VR! $9ABC $102 VR!
 $BEEF $200 VR! $CAFE $201 VR! $D00D $202 VR!
 $100 16 VD! $200 17 VD! 1 18 VD! ;
: CANCEL-ENTER-DISPLAY
 VISIBLE-START 1- SCANLINE ! VIDEO-LINE ;
: CANCEL-ENTER-BLANK
 VISIBLE-START HEIGHT @ + SCANLINE ! VIDEO-LINE ;
: CANCEL-BLANK-TICKS
 3 0 DO 1365 0 VDC-DMA-WINDOW-TICK VIDEO-LINE LOOP ;
: CHECK-DMA-CANCEL-PHASE { mode phase-kind -- }
 mode CANCEL-BASE CANCEL-QUEUE DOT-DIVISOR 2* { half }
 phase-kind CASE
  0 OF half 1- ENDOF
  1 OF half 2* 1- ENDOF
  2 OF half 4 * 1- ENDOF
 ENDCASE VRAM-DMA-TICK
 16 REG@ { src } 17 REG@ { dst } 18 REG@ { len }
 VRAM-CLOCK @ { clocks } VRAM-WRITE? @ { write-phase } VRAM-DATA @ { data }
 VRAM-RUNNING @ 0<> -1 EQ VSTATUS @ 16 AND 0 EQ VIRQ @ 0 EQ
 CANCEL-ENTER-DISPLAY
 VRAM-RUNNING @ 0 S" entering display cancels incomplete VRAM DMA" CHECK
 DMA-BLANK @ 0 EQ DMA-BURST @ 0 EQ
 VSTATUS @ 16 AND 0 S" cancelling VRAM DMA is not a completion event" CHECK
 VIRQ @ 0 S" cancelling VRAM DMA does not raise a fresh IRQ" CHECK
 16 REG@ src S" cancellation reference model retains source register" CHECK
 17 REG@ dst S" cancellation reference model retains destination register" CHECK
 18 REG@ len S" cancellation reference model retains remaining LENR" CHECK
 VRAM-CLOCK @ clocks EQ VRAM-WRITE? @ write-phase EQ VRAM-DATA @ data EQ
 phase-kind 2 = IF $1234 ELSE $BEEF THEN { first }
 $200 VR@ first S" cancellation preserves only previously committed first word" CHECK
 $201 VR@ $CAFE S" cancelled final or pending write does not commit" CHECK
 $202 VR@ $D00D EQ
 \ Neither raw ticks nor the next actual blank permission can resume it.
 100 VRAM-DMA-TICK VRAM-RUNNING @ 0 EQ
 CANCEL-ENTER-BLANK DMA-BLANK @ 0<> -1 EQ CANCEL-BLANK-TICKS
 VRAM-RUNNING @ 0 S" next blank does not restart cancelled DMA" CHECK
 $200 VR@ first EQ $201 VR@ $CAFE EQ $202 VR@ $D00D EQ
 16 REG@ src EQ 17 REG@ dst EQ 18 REG@ len EQ
 VSTATUS @ 16 AND 0 EQ VIRQ @ 0 EQ
 \ Explicitly rewriting LENR high starts a new read, not the stale write.
 $AAAA src VR! 18 0 VDC! 0 3 VDC!
 VRAM-RUNNING @ 0<> -1 S" LENR high rewrite explicitly restarts cancelled DMA" CHECK
 VRAM-WRITE? @ 0 S" explicit restart returns to a new read phase" CHECK
 VRAM-CLOCK @ 0 EQ FINISH-VRAM-DMA
 dst VR@ $AAAA S" explicit restart rereads source instead of flushing cancelled buffer" CHECK
 phase-kind 2 <> IF $201 VR@ $5678 EQ THEN
 $202 VR@ $D00D EQ 16 REG@ $102 EQ 17 REG@ $202 EQ 18 REG@ $FFFF EQ
 VRAM-RUNNING @ 0 EQ VSTATUS @ 16 AND 16 EQ VIRQ @ 0<> -1 EQ
 0 VDC@ 16 AND 16 EQ VIRQ @ 0 EQ ;
: CHECK-DMA-CANCEL-HELD-STATUS { mode -- }
 mode CANCEL-BASE 3 15 VD!
 $7777 $300 VR! $300 19 VD! SAT-DMA FINISH-SAT-DMA
 VSTATUS @ 63 AND 8 EQ VIRQ @ 0<> -1 EQ
 CANCEL-QUEUE DOT-DIVISOR 8 * 1- VRAM-DMA-TICK
 CANCEL-ENTER-DISPLAY
 VRAM-RUNNING @ 0 EQ VSTATUS @ 63 AND 8 S" VRAM cancellation preserves an older SATB event without adding DV" CHECK
 VIRQ @ 0<> -1 S" cancellation does not acknowledge a previously held IRQ" CHECK
 CANCEL-ENTER-BLANK CANCEL-BLANK-TICKS
 VSTATUS @ 63 AND 8 EQ VIRQ @ 0<> -1 EQ $201 VR@ $CAFE EQ
 0 VDC@ 63 AND 8 EQ VIRQ @ 0 EQ
 \ An already completed VRAM event must also survive display entry.
 mode CANCEL-BASE CANCEL-QUEUE FINISH-VRAM-DMA
 VSTATUS @ 63 AND 16 EQ CANCEL-ENTER-DISPLAY
 VSTATUS @ 63 AND 16 EQ VIRQ @ 0<> -1 EQ
 VRAM-RUNNING @ 0 EQ 0 VDC@ 63 AND 16 EQ VIRQ @ 0 EQ ;
: CHECK-DMA-CANCEL-BURST { mode -- }
 mode CANCEL-BASE 0 5 VD! 261 SCANLINE ! VIDEO-LINE
 DMA-BURST @ 0<> -1 EQ
 \ Re-enabling display does not end the current frame's captured BURST.
 128 5 VD! CANCEL-QUEUE DOT-DIVISOR 4 * 1- VRAM-DMA-TICK
 CANCEL-ENTER-DISPLAY
 DMA-BURST @ 0<> -1 EQ DMA-BLANK @ 0 EQ DMA-ALLOWED? 0<> -1 EQ
 VRAM-RUNNING @ 0<> -1 S" BURST exempts active VRAM DMA from display-entry cancellation" CHECK
 DOT-DIVISOR 8 * DOT-DIVISOR 8 * VDC-DMA-WINDOW-TICK
 VRAM-RUNNING @ 0 EQ $200 VR@ $1234 EQ $201 VR@ $5678 EQ
 VSTATUS @ 16 AND 16 EQ 0 VDC@ DROP
 \ The following non-BURST frame restores cancellation behavior.
 CANCEL-ENTER-BLANK 261 SCANLINE ! VIDEO-LINE
 DMA-BURST @ 0 EQ CANCEL-QUEUE DOT-DIVISOR 4 * 1- VRAM-DMA-TICK
 CANCEL-ENTER-DISPLAY
 VRAM-RUNNING @ 0 S" next displayed frame cancels DMA after BURST expires" CHECK
 $200 VR@ $BEEF EQ $201 VR@ $CAFE EQ VSTATUS @ 16 AND 0 EQ ;
: CHECK-DMA-CANCEL-SAT-CONTINUES { mode -- }
 mode CANCEL-BASE 3 15 VD! CANCEL-QUEUE
 DOT-DIVISOR 4 * 1- VRAM-DMA-TICK
 256 0 DO $5000 I + $300 I + VR! $A000 I + SATB I CELLS + ! LOOP
 $300 19 VD! SAT-DMA DOT-DIVISOR 4 * 1- SAT-DMA-TICK DROP
 CANCEL-ENTER-DISPLAY
 VRAM-RUNNING @ 0 EQ SAT-RUNNING @ 0<> -1 S" VRAM cancellation does not cancel running SATB DMA" CHECK
 SAT-OFFSET @ 0 EQ SAT-CLOCK @ DOT-DIVISOR 4 * 1- EQ
 1365 0 VDC-DMA-WINDOW-TICK
 SAT-RUNNING @ 0<> -1 EQ SAT-OFFSET @ 0 EQ SATB @ $A000 EQ
 VSTATUS @ 24 AND 0 EQ
 CANCEL-ENTER-BLANK 1 DOT-DIVISOR 8 * VDC-DMA-WINDOW-TICK
 SAT-OFFSET @ 1 EQ SAT-CLOCK @ 0 EQ SATB @ $5000 EQ
 4 0 DO 1365 0 VDC-DMA-WINDOW-TICK LOOP
 SAT-RUNNING @ 0 EQ SAT-OFFSET @ 256 EQ SATB 255 CELLS + @ $50FF EQ
 VRAM-RUNNING @ 0 EQ $200 VR@ $BEEF EQ $201 VR@ $CAFE EQ
 VSTATUS @ 24 AND 8 S" SATB can complete after blank resumes without reviving cancelled VRAM DMA" CHECK
 VIRQ @ 0<> -1 EQ 0 VDC@ 24 AND 8 EQ ;
: TEST-DMA-CANCEL
 3 0 DO
  3 0 DO J I CHECK-DMA-CANCEL-PHASE LOOP
  I CHECK-DMA-CANCEL-HELD-STATUS I CHECK-DMA-CANCEL-BURST I CHECK-DMA-CANCEL-SAT-CONTINUES
 LOOP ;
