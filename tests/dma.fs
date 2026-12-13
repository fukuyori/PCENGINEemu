\ DMA control/observable results, independent of exact dot and bus timings.
\ Included in PCE after tests/devices.fs. No tests execute at include time.
\ Update these completion helpers when clocked DMA replaces immediate copies.
: DMA-COMPLETE-VRAM ( -- ) FINISH-VRAM-DMA ;
: DMA-COMPLETE-SAT ( -- ) 4 0 DO VIDEO-LINE LOOP ;
: DMA-ACK ( -- status ) 0 VDC@ ;
: DMA-SHORT-VIDEO
 VIDEO-RESET 0 13 REG! DISPLAY-SIZE ;
: DMA-ENTER-VBLANK
 VISIBLE-START HEIGHT @ + SCANLINE ! VIDEO-LINE ;
: TEST-DMA-SAT-RESERVATION
 DMA-SHORT-VIDEO
 19 0 VDC! SAT-PENDING @ 0 S" selecting DVSSR does not reserve SATB DMA" CHECK
 $34 2 VDC! 19 REG@ $34 S" DVSSR low byte still updates source" CHECK
 SAT-PENDING @ 0 S" DVSSR low-byte write alone does not reserve SATB DMA" CHECK
 $12 3 VDC! 19 REG@ $1234 S" DVSSR high byte preserves source low byte" CHECK
 SAT-PENDING @ 0<> -1 S" DVSSR high byte reserves SATB DMA" CHECK
 \ High byte can schedule a transfer without an earlier low-byte write.
 DMA-SHORT-VIDEO $34 19 REG! 19 0 VDC! $12 3 VDC!
 SAT-PENDING @ 0<> -1 S" DVSSR high-byte-only write reserves SATB DMA" CHECK
 \ Reads and unused port writes do not schedule transfers.
 DMA-SHORT-VIDEO $F3 0 VDC! $AA 1 VDC!
 0 VDC@ DROP 1 VDC@ DROP 2 VDC@ DROP 3 VDC@ DROP
 SAT-PENDING @ 0 S" DVSSR selection/reads/unused write do not reserve DMA" CHECK
 \ Other register data writes cannot accidentally mark the SATB request.
 32 0 DO I 19 <> IF
  DMA-SHORT-VIDEO I 0 VDC! 0 2 VDC! 0 3 VDC!
  SAT-PENDING @ 0 S" other VDC register writes do not reserve SATB DMA" CHECK
 THEN LOOP ;
: TEST-DMA-VRAM-TRIGGER
 DMA-SHORT-VIDEO
 $1111 $100 VR! $2222 $101 VR! $BEEF $200 VR! $CAFE $201 VR!
 $100 16 VD! $200 17 VD! 18 0 VDC! 1 2 VDC!
 $200 VR@ $BEEF S" LENR low byte alone does not copy first word" CHECK
 $201 VR@ $CAFE S" LENR low byte alone does not copy second word" CHECK
 16 REG@ $100 S" LENR low byte does not advance source" CHECK
 17 REG@ $200 S" LENR low byte does not advance destination" CHECK
 VSTATUS @ 16 AND 0 S" LENR low byte does not complete VRAM DMA" CHECK
 0 3 VDC! DMA-COMPLETE-VRAM
 $200 VR@ $1111 S" LENR one copies first of two words" CHECK
 $201 VR@ $2222 S" LENR one copies second word" CHECK
 16 REG@ $102 S" two-word DMA advances source by two" CHECK
 17 REG@ $202 S" two-word DMA advances destination by two" CHECK
 18 REG@ $FFFF S" completed VRAM DMA leaves LENR at ffff" CHECK
 DMA-SHORT-VIDEO
 $4567 $100 VR! $BEEF $200 VR! $CAFE $201 VR!
 $100 16 VD! $200 17 VD! 18 0 VDC! 0 3 VDC! DMA-COMPLETE-VRAM
 $200 VR@ $4567 S" LENR zero/high-byte-only starts a one-word DMA" CHECK
 $201 VR@ $CAFE S" one-word DMA does not copy an extra word" CHECK
 16 REG@ $101 EQ 17 REG@ $201 EQ 18 REG@ $FFFF EQ ;
: CHECK-DMA-DIRECTIONS { dec-src dec-dst -- }
 DMA-SHORT-VIDEO
 7 0 DO $60FD I + $FD I + VR! $BEEF $1FD I + VR! LOOP
 $100 16 VD! $200 17 VD! dec-src 2 LSHIFT dec-dst 3 LSHIFT OR 15 VD!
 2 18 VD! DMA-COMPLETE-VRAM
 dec-src IF -1 ELSE 1 THEN { src-step }
 dec-dst IF -1 ELSE 1 THEN { dst-step }
 3 0 DO
  $200 I dst-step * + VR@ $6100 I src-step * +
  S" DMA source/destination direction pair copies expected sequence" CHECK
 LOOP
 16 REG@ $100 src-step 3 * + S" DMA direction updates source" CHECK
 17 REG@ $200 dst-step 3 * + S" DMA direction updates destination" CHECK
 18 REG@ $FFFF EQ
 $200 dst-step 3 * + VR@ $BEEF S" DMA stops at requested length in either direction" CHECK
 $200 dst-step - VR@ $BEEF S" DMA does not write opposite side of destination" CHECK ;
: TEST-DMA-VRAM-DIRECTIONS
 2 0 DO 2 0 DO J I CHECK-DMA-DIRECTIONS LOOP LOOP ;
: TEST-DMA-VRAM-BOUNDARIES
 DMA-SHORT-VIDEO
 $ABCD $100 VR! $4321 0 VR! $FFFF 16 VD! $200 17 VD!
 $100 VR@ DROP 1 18 VD! DMA-COMPLETE-VRAM
 $200 VR@ $ABCD S" unmapped DMA source retains provisional open bus" CHECK
 $201 VR@ $4321 S" DMA source wraps from ffff to zero" CHECK
 16 REG@ 1 EQ 17 REG@ $202 EQ
 DMA-SHORT-VIDEO
 $1111 $100 VR! $2222 $101 VR! $BEEF 0 VR!
 $100 16 VD! $FFFF 17 VD! 1 18 VD! DMA-COMPLETE-VRAM
 0 VR@ $2222 S" DMA destination wraps at 16 bits after ignored high write" CHECK
 17 REG@ 1 EQ 16 REG@ $102 EQ
 DMA-SHORT-VIDEO
 $1111 $100 VR! $2222 $101 VR! $BEEF 0 VR!
 $100 16 VD! $7FFF 17 VD! 1 18 VD! DMA-COMPLETE-VRAM
 $7FFF VR@ $1111 S" DMA writes last installed VRAM word" CHECK
 0 VR@ $BEEF S" DMA destination 8000 does not alias zero" CHECK
 17 REG@ $8001 EQ
 \ LENR=ffff means 65536 words, including the unmapped upper half.
 \ Forward overlap propagates the source value through installed VRAM.
 DMA-SHORT-VIDEO $1234 0 VR! 0 16 VD! 1 17 VD! 2 15 VD!
 $FFFF 18 VD! DMA-COMPLETE-VRAM
 32768 0 DO I VR@ $1234 S" ffff-length overlapping DMA reaches installed VRAM end" CHECK LOOP
 16 REG@ 0 S" 65536-word DMA wraps source back to its initial address" CHECK
 17 REG@ 1 S" 65536-word DMA wraps destination back to its initial address" CHECK
 18 REG@ $FFFF EQ VSTATUS @ 16 AND 16 EQ ;
: CHECK-DMA-VRAM-IRQ { enabled -- }
 DMA-SHORT-VIDEO $1234 $100 VR! $100 16 VD! $200 17 VD!
 enabled 1 LSHIFT 15 VD! 0 18 VD! DMA-COMPLETE-VRAM
 $200 VR@ $1234 S" DMA data transfer occurs even with completion IRQ disabled" CHECK
 VSTATUS @ 16 AND enabled 4 LSHIFT S" VRAM completion flag latches only if DCR bit one is enabled" CHECK
 VIRQ @ 0<> enabled 0<> S" VRAM completion IRQ follows enabled completion event" CHECK
 enabled 0= IF
  2 15 VD! VSTATUS @ 16 AND 0 S" enabling VRAM IRQ cannot replay disabled completion" CHECK
  VIRQ @ 0 S" enabling VRAM IRQ after disabled completion stays deasserted" CHECK
 THEN
 DMA-ACK 16 AND enabled 4 LSHIFT S" VRAM status read returns the latched event" CHECK
 VSTATUS @ 16 AND 0 EQ VIRQ @ 0 EQ
 DMA-ACK 16 AND 0 S" VRAM completion status is acknowledged once" CHECK ;
: DMA-BEGIN-SAT { enabled -- }
 DMA-SHORT-VIDEO $1234 $300 VR! enabled 15 VD! $300 19 VD! SAT-DMA ;
: CHECK-DMA-SAT-IRQ { initially finally -- }
 initially DMA-BEGIN-SAT
 VSTATUS @ 8 AND 0 S" SATB completion is not signalled at transfer start" CHECK
 VIDEO-LINE finally 15 VD! DMA-COMPLETE-SAT
 SATB @ $1234 S" SATB data transfers regardless of completion IRQ enable" CHECK
 VSTATUS @ 8 AND finally 3 LSHIFT S" SATB completion samples DCR enable at completion" CHECK
 VIRQ @ 0<> finally 0<> S" SATB completion IRQ follows final permission" CHECK
 finally 0= IF
  1 15 VD! VSTATUS @ 8 AND 0 S" enabling SATB IRQ cannot replay disabled completion" CHECK
  VIRQ @ 0 S" enabling SATB IRQ after disabled completion stays deasserted" CHECK
 THEN
 DMA-ACK 8 AND finally 3 LSHIFT S" SATB status read returns the latched event" CHECK
 VSTATUS @ 8 AND 0 EQ VIRQ @ 0 EQ
 DMA-ACK 8 AND 0 S" SATB completion status is acknowledged once" CHECK ;
: TEST-DMA-COMPLETION-IRQS
 0 CHECK-DMA-VRAM-IRQ 1 CHECK-DMA-VRAM-IRQ
 0 0 CHECK-DMA-SAT-IRQ 0 1 CHECK-DMA-SAT-IRQ
 1 0 CHECK-DMA-SAT-IRQ 1 1 CHECK-DMA-SAT-IRQ
 \ Completing both channels must preserve both pending status bits until ACK.
 3 DMA-BEGIN-SAT
 $5678 $100 VR! $100 16 VD! $200 17 VD! 0 18 VD! DMA-COMPLETE-VRAM
 DMA-COMPLETE-SAT
 VSTATUS @ 24 AND 24 S" two completed DMA channels retain both status events" CHECK
 VIRQ @ 0<> -1 EQ DMA-ACK 24 AND 24 EQ
 VSTATUS @ 24 AND 0 EQ VIRQ @ 0 EQ ;
: TEST-DMA-SAT-ONESHOT
 DMA-SHORT-VIDEO 1 15 VD! $1111 $300 VR! $300 19 VD!
 SAT-PENDING @ 0<> -1 S" one-shot SATB request is pending before vblank" CHECK
 DMA-ENTER-VBLANK
 SAT-PENDING @ 0 S" entering vblank consumes one-shot SATB request" CHECK
 DMA-COMPLETE-SAT SATB @ $1111 EQ
 DMA-ACK 8 AND 8 EQ
 $2222 $300 VR! DMA-ENTER-VBLANK DMA-COMPLETE-SAT
 SATB @ $1111 S" one-shot SATB does not automatically copy next vblank" CHECK
 VSTATUS @ 8 AND 0 S" no one-shot SATB event without a new request" CHECK
 DMA-ACK DROP
 19 0 VDC! 3 3 VDC!
 SAT-PENDING @ 0<> -1 S" rewriting DVSSR high byte rearms a one-shot request" CHECK
 DMA-ENTER-VBLANK DMA-COMPLETE-SAT SATB @ $2222 EQ
 SAT-PENDING @ 0 EQ DMA-ACK 8 AND 8 EQ ;
: TEST-DMA-SAT-REPEAT
 DMA-SHORT-VIDEO 17 15 VD! $300 19 REG! $1111 $300 VR!
 SAT-PENDING @ 0 S" repeat mode needs no one-shot DVSSR request" CHECK
 DMA-ENTER-VBLANK DMA-COMPLETE-SAT SATB @ $1111 EQ DMA-ACK 8 AND 8 EQ
 $2222 $300 VR! DMA-ENTER-VBLANK DMA-COMPLETE-SAT
 SATB @ $2222 S" repeat SATB copies new source data on next vblank" CHECK
 DMA-ACK 8 AND 8 S" repeated SATB completion generates a new event" CHECK
 SAT-PENDING @ 0 S" automatic SATB repeat does not leave a one-shot request" CHECK
 1 15 VD! $3333 $300 VR! DMA-ENTER-VBLANK DMA-COMPLETE-SAT
 SATB @ $2222 S" disabling SATB repeat stops subsequent automatic transfer" CHECK
 VSTATUS @ 8 AND 0 S" disabled SATB repeat produces no completion event" CHECK ;
: TEST-DMA-CONTROL
 TEST-DMA-SAT-RESERVATION TEST-DMA-VRAM-TRIGGER TEST-DMA-VRAM-DIRECTIONS
 TEST-DMA-VRAM-BOUNDARIES TEST-DMA-COMPLETION-IRQS
 TEST-DMA-SAT-ONESHOT TEST-DMA-SAT-REPEAT ;
