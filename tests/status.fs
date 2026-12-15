\ VDC event-time permission, latched IRQ ownership, and SR acknowledgement.
\ Boundary generation is driven explicitly; exact IRQ dot phases are not tested.
: STATUS-SCENE
 RESET 64 5 VD! 0 11 REG! 0 13 REG! DISPLAY-SIZE ;
: STATUS-PERMISSION { event enabled -- }
 event 3 = IF enabled IF 1 ELSE 0 THEN 15 VD! EXIT THEN
 event 4 = IF enabled IF 2 ELSE 0 THEN 15 VD! EXIT THEN
 event 5 = IF 8 ELSE 1 event LSHIFT THEN enabled IF ELSE DROP 0 THEN
 64 OR 5 VD! ;
: STATUS-SPRITE { sprite -- }
 64 SATB sprite 4 * CELLS + ! 32 SATB sprite 4 * 1+ CELLS + !
 $200 SATB sprite 4 * 2 + CELLS + ! 128 SATB sprite 4 * 3 + CELLS + ! ;
: STATUS-EVENT { event -- }
 event CASE
  0 OF $8000 $4000 VR! 0 STATUS-SPRITE 1 STATUS-SPRITE 0 DRAW-LINE ENDOF
  1 OF $8000 $4000 VR! 17 0 DO I STATUS-SPRITE LOOP 0 DRAW-LINE ENDOF
  2 OF 64 6 VD! VISIBLE-START 1- SCANLINE ! VIDEO-LINE ENDOF
  3 OF $1234 $300 VR! $300 19 VD! SAT-DMA FINISH-SAT-DMA ENDOF
  4 OF $5678 $100 VR! $100 16 VD! $200 17 VD! 0 18 VD! FINISH-VRAM-DMA ENDOF
  5 OF VISIBLE-START HEIGHT @ + SCANLINE ! VIDEO-LINE ENDOF
 ENDCASE ;
: CHECK-STATUS-DISABLED { event -- }
 STATUS-SCENE event 0 STATUS-PERMISSION event STATUS-EVENT
 VSTATUS @ 63 AND 0 S" disabled VDC event does not enter SR" CHECK
 VIRQ @ 0 S" disabled VDC event does not assert IRQ" CHECK
 event -1 STATUS-PERMISSION
 VSTATUS @ 63 AND 0 S" later VDC permission does not recreate a past event" CHECK
 VIRQ @ 0 S" later VDC permission does not replay disabled IRQ" CHECK
 0 VDC@ 63 AND 0 EQ VIRQ @ 0 EQ ;
: CHECK-STATUS-HELD { event -- }
 STATUS-SCENE event -1 STATUS-PERMISSION event STATUS-EVENT
 1 event LSHIFT { bit }
 VSTATUS @ 63 AND bit S" enabled VDC event latches exactly its own SR bit" CHECK
 VIRQ @ 0<> -1 EQ
 event 0 STATUS-PERMISSION
 VSTATUS @ 63 AND bit S" disabling VDC permission does not clear a latched event" CHECK
 VIRQ @ 0<> -1 S" disabling VDC permission cannot mask an unacknowledged IRQ" CHECK
 VIRQ-UPDATE VIRQ @ 0<> -1 S" recomputing IRQ retains SR ownership after permission changed" CHECK
 0 VDC@ 63 AND bit S" SR read returns the held event even after its permission is disabled" CHECK
 VSTATUS @ 63 AND 0 EQ VIRQ @ 0 EQ
 0 VDC@ 63 AND 0 S" second SR read does not repeat acknowledged events" CHECK
 event -1 STATUS-PERMISSION
 VSTATUS @ 63 AND 0 EQ VIRQ @ 0 EQ ;
: CHECK-STATUS-CPU-MASKS { event -- }
 STATUS-SCENE event -1 STATUS-PERMISSION FI P ! event STATUS-EVENT
 1 event LSHIFT { bit }
 VSTATUS @ 63 AND bit EQ VIRQ @ 0<> -1 EQ
 IRQ-VECTOR 0 S" CPU I flag blocks vectoring without acknowledging the VDC" CHECK
 0 P ! 2 $1402 MACHINE-IO!
 VSTATUS @ 63 AND bit EQ VIRQ @ 0<> -1 EQ
 IRQ-VECTOR 0 S" CPU IRQ1 mask blocks vectoring without clearing VDC input" CHECK
 $1403 MACHINE-IO@ 2 AND 2 S" CPU IRQ status sees VDC input even while IRQ1 is masked" CHECK
 0 $1403 MACHINE-IO!
 VSTATUS @ 63 AND bit S" timer IRQ ACK is not VDC status ACK" CHECK
 VIRQ @ 0<> -1 EQ
 0 $1402 MACHINE-IO! IRQ-VECTOR 0 S" unmasking CPU IRQ1 waits for the next instruction" CHECK
 IRQ-LIVE? -1 S" unmasked VDC request is live for the wait fast path" CHECK
 0 IRQ-MASK-BEFORE ! IRQ-VECTOR $FFF8 S" unmasking CPU IRQ1 exposes the retained VDC request" CHECK
 FI P ! IRQ-VECTOR 0 EQ VIRQ @ 0<> -1 EQ
 0 P ! 0 VDC@ 63 AND bit EQ VIRQ @ 0 EQ IRQ-VECTOR 0 EQ ;
: TEST-STATUS-COMBINED
 STATUS-SCENE 79 5 VD! 3 15 VD!
 6 0 DO I STATUS-EVENT
  VSTATUS @ 63 AND 1 I 1+ LSHIFT 1- S" independent VDC causes accumulate by OR until ACK" CHECK
  VIRQ @ 0<> -1 EQ
 LOOP
 64 5 VD! 0 15 VD!
 VSTATUS @ 63 AND 63 EQ VIRQ @ 0<> -1 S" disabling all permissions retains all six latched IRQ causes" CHECK
 0 VDC@ 63 AND 63 S" one SR read acknowledges every accumulated cause" CHECK
 VSTATUS @ 63 AND 0 EQ VIRQ @ 0 EQ 0 VDC@ 63 AND 0 EQ
 \ Disabled causes cannot be ORed into an already held, unrelated IRQ.
 STATUS-SCENE 0 -1 STATUS-PERMISSION 0 STATUS-EVENT
 0 0 STATUS-PERMISSION 5 STATUS-EVENT 2 STATUS-EVENT
 VSTATUS @ 63 AND 1 S" forbidden RCR/VBlank events do not contaminate held sprite status" CHECK
 VIRQ @ 0<> -1 EQ
 5 -1 STATUS-PERMISSION 5 STATUS-EVENT
 VSTATUS @ 63 AND 33 EQ 0 VDC@ 63 AND 33 EQ VIRQ @ 0 EQ
 \ Repeating an event before ACK is a bit latch, not a queued count.
 STATUS-SCENE 0 -1 STATUS-PERMISSION 0 STATUS-EVENT 0 STATUS-EVENT
 VSTATUS @ 63 AND 1 EQ 0 VDC@ 63 AND 1 EQ 0 VDC@ 63 AND 0 EQ ;
: TEST-STATUS-NONACK-ACCESS
 STATUS-SCENE 2 -1 STATUS-PERMISSION 2 STATUS-EVENT
 32 0 DO I 0 VDC!
  VSTATUS @ 63 AND 4 S" writing register-select never acknowledges VDC status" CHECK
  VIRQ @ 0<> -1 EQ
 LOOP
 1 VDC@ 0 EQ 2 VDC@ DROP 3 VDC@ DROP
 0 7 VD! 2 6 VD! 64 5 VD! 0 15 VD!
 0 2 VCE! 0 3 VCE! 4 VCE@ DROP 0 4 VCE!
 VSTATUS @ 63 AND 4 S" data/scroll/permission/VCE accesses do not acknowledge VDC status" CHECK
 VIRQ @ 0<> -1 EQ
 0 VDC@ 63 AND 4 EQ VIRQ @ 0 EQ
 \ IRQ delivery itself must not acknowledge the external VDC device.
 STATUS-SCENE CLEAN $EA 0 CODE $EA 1 CODE
 0 $1FF8 CODE $E1 $1FF9 CODE
 5 -1 STATUS-PERMISSION 5 STATUS-EVENT
 FI P ! MACHINE-STEP PC @ $E001 S" CPU continues while SEI suppresses pending VDC interrupt" CHECK
 VSTATUS @ 63 AND 32 EQ VIRQ @ 0<> -1 EQ
 0 P ! 2 IRQ-MASK ! MACHINE-STEP PC @ $E002 EQ
 VSTATUS @ 63 AND 32 EQ VIRQ @ 0<> -1 EQ
 0 IRQ-MASK ! MACHINE-STEP PC @ $E100 S" CPU vectors after unmasking retained VDC request" CHECK
 SP @ 252 EQ VSTATUS @ 63 AND 32 EQ VIRQ @ 0<> -1 EQ
 0 VDC@ 63 AND 32 EQ VIRQ @ 0 EQ ;
: TEST-STATUS-BUSY
 STATUS-SCENE $1234 $100 VR! $100 1 REG! $200 0 REG!
 CPU-QUEUE-READ $ABCD CPU-QUEUE-WRITE
 CPU-VRAM-BUSY 64 EQ VIRQ @ 0 S" CPU VRAM busy alone is not an interrupt cause" CHECK
 0 P ! 0 IRQ-MASK ! IRQ-VECTOR 0 EQ
 0 VDC@ 64 S" busy-only SR read reports BSY" CHECK
 CPU-VRAM-BUSY 64 EQ CPU-READ-PENDING @ 0<> -1 EQ CPU-WRITE-PENDING @ 0<> -1 EQ
 0 VDC@ 64 S" reading SR does not acknowledge BSY" CHECK
 VIRQ @ 0 EQ 79 5 VD! 3 15 VD!
 VIRQ @ 0 EQ CPU-WAIT-TICKS @ 0 EQ
 CPU-WAIT-ALL CPU-VRAM-BUSY 0 EQ VIRQ @ 0 EQ 0 VDC@ 0 EQ
 \ A real cause is ACKed while independently pending BSY remains visible.
 STATUS-SCENE 5 -1 STATUS-PERMISSION 5 STATUS-EVENT
 $100 1 REG! $200 0 REG! CPU-QUEUE-READ $ABCD CPU-QUEUE-WRITE
 5 0 STATUS-PERMISSION
 VIRQ @ 0<> -1 EQ 0 VDC@ 96 S" SR combines held VBlank cause with independently pending BSY" CHECK
 VIRQ @ 0 EQ CPU-VRAM-BUSY 64 EQ
 0 VDC@ 64 EQ CPU-WAIT-ALL CPU-VRAM-BUSY 0 EQ 0 VDC@ 0 EQ
 STATUS-SCENE 5 -1 STATUS-PERMISSION 5 STATUS-EVENT
 CPU-QUEUE-READ $ABCD CPU-QUEUE-WRITE VIDEO-RESET
 VSTATUS @ 63 AND 0 EQ VIRQ @ 0 EQ CPU-VRAM-BUSY 0 EQ ;
: TEST-STATUS-DMA-INDEPENDENCE
 STATUS-SCENE 0 5 VD! 1 15 VD!
 $1234 $300 VR! $300 19 VD! 0 DMA-BLANK !
 VISIBLE-START HEIGHT @ + SCANLINE ! VIDEO-LINE
 VSTATUS @ 32 AND 0 S" disabled VBlank notification stays unlatched" CHECK
 DMA-BLANK @ 0<> -1 S" disabled VBlank IRQ still releases DMA permission" CHECK
 SAT-RUNNING @ 0<> -1 S" disabled VBlank IRQ still starts pending SATB DMA" CHECK
 SAT-PENDING @ 0 EQ FINISH-SAT-DMA
 SATB @ $1234 EQ VSTATUS @ 63 AND 8 S" SATB completion is independent of VBlank IRQ permission" CHECK
 VIRQ @ 0<> -1 EQ 0 VDC@ 63 AND 8 EQ
 \ Automatic SATB repetition is also independent of VBlank IRQ enable.
 17 15 VD! $5678 $300 VR!
 VISIBLE-START HEIGHT @ + SCANLINE ! VIDEO-LINE
 SAT-RUNNING @ 0<> -1 EQ FINISH-SAT-DMA
 SATB @ $5678 EQ VSTATUS @ 32 AND 0 EQ VSTATUS @ 8 AND 8 EQ ;
: MASK-DELAY-SCENE ( -- ) \ timer IRQ pending but masked; STZ $1402 at $E000
 STATUS-SCENE CLEAN 255 MPR C! 0 $1FFA CODE $E2 $1FFB CODE
 $9C 0 CODE 2 1 CODE $14 2 CODE
 4 IRQ-MASK ! 4 TIMER-IRQ ! 0 P ! ;
: TEST-IRQ-MASK-DELAY
 \ Unmask, then ACK in the very next instruction: the IRQ is never taken.
 MASK-DELAY-SCENE $9C 3 CODE 3 4 CODE $14 5 CODE $EA 6 CODE
 MACHINE-STEP PC @ $E003 S" timer IRQ unmasked by STZ $1402 waits one instruction" CHECK
 MACHINE-STEP PC @ $E006 S" ACK right after unmask leaves no timer IRQ" CHECK
 MACHINE-STEP PC @ $E007 EQ SP @ 255 EQ
 \ Unmask, then an unrelated instruction: the IRQ is taken after it.
 MASK-DELAY-SCENE $EA 3 CODE
 MACHINE-STEP PC @ $E003 EQ
 MACHINE-STEP PC @ $E004 S" unmasked timer IRQ is still pending after one instruction" CHECK
 MACHINE-STEP PC @ $E200 S" unmasked timer IRQ vectors after the next instruction" CHECK ;
: TEST-VDC-STATUS
 6 0 DO I CHECK-STATUS-DISABLED I CHECK-STATUS-HELD I CHECK-STATUS-CPU-MASKS LOOP
 TEST-STATUS-COMBINED TEST-STATUS-NONACK-ACCESS TEST-STATUS-BUSY TEST-STATUS-DMA-INDEPENDENCE TEST-IRQ-MASK-DELAY ;
