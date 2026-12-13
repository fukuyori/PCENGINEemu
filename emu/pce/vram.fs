\ CPU-side VRAM request queues. This is a reference timing model, not a
\ hardware measurement: initial delays and dot-edge endpoints are provisional.
VARIABLE CPU-READ-PENDING VARIABLE CPU-WRITE-PENDING
VARIABLE CPU-READ-LEFT VARIABLE CPU-WRITE-LEFT
VARIABLE CPU-WRITE-DATA VARIABLE CPU-WAIT-TICKS
DEFER CPU-VRAM-ADVANCE
: NO-CPU-VRAM-ADVANCE -4710 THROW ;
' NO-CPU-VRAM-ADVANCE IS CPU-VRAM-ADVANCE

: CPU-VRAM-BUSY ( -- 0|64 ) CPU-READ-PENDING @ CPU-WRITE-PENDING @ OR 0<> 64 AND ;
: CPU-QUEUE-READ ( -- )
 -1 CPU-READ-PENDING ! DOT-DIVISOR 2 = IF 15 ELSE 24 THEN CPU-READ-LEFT ! ;
: CPU-QUEUE-WRITE ( word -- )
 65535 AND CPU-WRITE-DATA ! -1 CPU-WRITE-PENDING !
 DOT-DIVISOR CASE 2 OF 12 ENDOF 3 OF 18 ENDOF 21 SWAP ENDCASE CPU-WRITE-LEFT ! ;
: CPU-WAIT-ALL ( -- )
 BEGIN CPU-VRAM-BUSY WHILE CPU-VRAM-ADVANCE 3 CPU-WAIT-TICKS +! REPEAT ;
: CPU-WAIT-READ ( -- )
 BEGIN CPU-READ-PENDING @ WHILE CPU-VRAM-ADVANCE 3 CPU-WAIT-TICKS +! REPEAT ;
: CPU-VRAM-RESET ( -- )
 0 CPU-READ-PENDING ! 0 CPU-WRITE-PENDING !
 0 CPU-READ-LEFT ! 0 CPU-WRITE-LEFT ! 0 CPU-WRITE-DATA ! 0 CPU-WAIT-TICKS ! ;

: CPU-VRAM-SLOT? { phase -- flag }
 DOT-DIVISOR { divisor }
 \ The service endpoint belongs to [0,1365), not the next line's HSYNC.
 phase divisor 8 * < phase 1365 >= OR IF FALSE EXIT THEN
 phase divisor MOD IF FALSE EXIT THEN
 HORIZONTAL-START divisor 16 * - 0 MAX { start }
 start WIDTH @ 16 + divisor * + 1365 MIN { finish }
 DMA-BURST @ 0= SCANLINE @ VISIBLE-START - 0 HEIGHT @ WITHIN AND
 phase start >= phase finish < AND AND IF
  \ Reserve BG fetch slots even if only its color output was disabled mid-frame.
  phase start - divisor / 7 AND { index }
  MWR-LATCH @ 3 AND CASE
   0 OF index 1 AND 0= ENDOF
   1 OF index 2 = index 3 = OR ENDOF
   2 OF index 2 = index 3 = OR ENDOF
   FALSE SWAP
  ENDCASE EXIT
 THEN
 \ Sprite-only fetch occupancy is not yet modeled. Outside BG fetch, use
 \ alternate dots, excluding active/pending SATB and VRAM DMA ownership.
 SAT-RUNNING @ VRAM-RUNNING @ OR IF FALSE EXIT THEN
 phase divisor / 1 AND 0= ;

: CPU-VRAM-DELAY-TICK { ticks -- }
 CPU-READ-PENDING @ IF CPU-READ-LEFT @ ticks - 0 MAX CPU-READ-LEFT ! THEN
 CPU-WRITE-PENDING @ IF CPU-WRITE-LEFT @ ticks - 0 MAX CPU-WRITE-LEFT ! THEN ;
: CPU-VRAM-DELAYS ( -- ) 1 CPU-VRAM-DELAY-TICK ;
: CPU-VRAM-IDLE-PREFIX { ticks phase -- prefix }
 \ No CPU service can occur before either request's initial delay expires.
 ticks { prefix }
 CPU-READ-PENDING @ IF CPU-READ-LEFT @ 1- 0 MAX prefix MIN TO prefix THEN
 CPU-WRITE-PENDING @ IF CPU-WRITE-LEFT @ 1- 0 MAX prefix MIN TO prefix THEN
 \ HSYNC and interior master clocks exclude CPU service too. Keep each first
 \ possible service edge for normal arbitration, including DMA's last edge.
 DOT-DIVISOR { divisor }
 divisor 8 * phase - 1- prefix MAX
 divisor phase divisor MOD - 1- MAX ticks MIN 0 MAX ;
: CPU-VRAM-SERVICE ( -- )
 \ At most one request uses a slot. A ready read precedes a ready write.
 CPU-READ-PENDING @ CPU-READ-LEFT @ 0= AND IF
  1 REG@ VR@ VREAD ! 1 REG@ VINC + 65535 AND 1 REG!
  0 CPU-READ-PENDING ! EXIT
 THEN
 CPU-WRITE-PENDING @ CPU-WRITE-LEFT @ 0= AND IF
  CPU-WRITE-DATA @ 0 REG@ VR! 0 REG@ VINC + 65535 AND 0 REG!
  0 CPU-WRITE-PENDING !
 THEN ;
: CPU-VRAM-BUS-TICK { ticks phase -- }
 CPU-VRAM-BUSY 0= IF ticks phase VDC-DMA-WINDOW-TICK EXIT THEN
 BEGIN ticks 0> WHILE
  ticks phase CPU-VRAM-IDLE-PREFIX { prefix }
  prefix IF
   prefix CPU-VRAM-DELAY-TICK prefix phase VDC-DMA-WINDOW-TICK
   phase prefix + TO phase ticks prefix - TO ticks
  THEN
  ticks 0= IF EXIT THEN
  CPU-VRAM-DELAYS
  SAT-OFFSET @ { old-sat } VRAM-WRITE? @ { old-vram }
  1 phase VDC-DMA-WINDOW-TICK
  phase 1+ TO phase ticks 1- TO ticks
  \ DMA can finish and clear its running flag on this very edge. Retain its
  \ actual use of the edge so the CPU cannot consume the same VRAM slot.
  old-sat SAT-OFFSET @ = old-vram VRAM-WRITE? @ = AND IF
   phase CPU-VRAM-SLOT? IF CPU-VRAM-SERVICE THEN
  THEN
  CPU-VRAM-BUSY 0= IF ticks phase VDC-DMA-WINDOW-TICK EXIT THEN
 REPEAT ;

' CPU-WAIT-ALL IS VDC-WAIT-ALL
' CPU-WAIT-READ IS VDC-WAIT-READ
' CPU-QUEUE-READ IS VDC-QUEUE-READ
' CPU-QUEUE-WRITE IS VDC-QUEUE-WRITE
' CPU-VRAM-BUSY IS VDC-CPU-BUSY
' CPU-VRAM-RESET IS VDC-CPU-RESET
CPU-VRAM-RESET
