\ CPU VRAM queue/port tests for the adopted delay and dot-edge model.
\ Hardware phase endpoints and sprite-fetch occupancy are not asserted here.
CREATE ACCESS-READ-DELAYS 24 , 24 , 15 ,
CREATE ACCESS-WRITE-DELAYS 21 , 18 , 12 ,
CREATE ACCESS-INCREMENTS 1 , 32 , 64 , 128 ,
: ACCESS-SCENE { mode -- }
 RESET mode CCONTROL !
 $1234 $100 VR! $5678 $101 VR! $9ABC $102 VR!
 $BEEF $200 VR! $CAFE $201 VR!
 $100 1 REG! $200 0 REG! $A55A VREAD ! ;
: ACCESS-TICK ( ticks phase -- ) CPU-VRAM-BUS-TICK ;
: CHECK-ACCESS-QUEUE-BOUNDARY { mode -- }
 mode ACCESS-SCENE DOT-DIVISOR 8 * { start }
 CPU-QUEUE-READ
 CPU-READ-LEFT @ ACCESS-READ-DELAYS mode CELLS + @ S" read queue starts with mode-specific delay" CHECK
 CPU-VRAM-BUSY 64 EQ VREAD @ $A55A EQ 1 REG@ $100 EQ
 start 1- 0 ACCESS-TICK
 CPU-READ-PENDING @ 0<> -1 S" read is pending before HSYNC endpoint even if delay is ready" CHECK
 VREAD @ $A55A EQ 1 REG@ $100 EQ
 CPU-READ-LEFT @ ACCESS-READ-DELAYS mode CELLS + @ start 1- - 0 MAX EQ
 1 start 1- ACCESS-TICK
 CPU-READ-PENDING @ 0 EQ CPU-VRAM-BUSY 0 EQ
 VREAD @ $1234 S" ready read completes at the permitted dot edge" CHECK
 1 REG@ $101 S" read service increments MARR after filling buffer" CHECK
 mode ACCESS-SCENE $12345678 CPU-QUEUE-WRITE
 CPU-WRITE-DATA @ $5678 S" write queue captures a masked sixteen-bit word" CHECK
 CPU-WRITE-LEFT @ ACCESS-WRITE-DELAYS mode CELLS + @ S" write queue starts with mode-specific delay" CHECK
 CPU-VRAM-BUSY 64 EQ $200 VR@ $BEEF EQ 0 REG@ $200 EQ
 start 1- 0 ACCESS-TICK
 CPU-WRITE-PENDING @ 0<> -1 EQ $200 VR@ $BEEF EQ
 1 start 1- ACCESS-TICK
 CPU-WRITE-PENDING @ 0 EQ CPU-VRAM-BUSY 0 EQ
 $200 VR@ $5678 S" write service commits the captured queue value" CHECK
 0 REG@ $201 EQ ;
: CHECK-ACCESS-PRIORITY { mode -- }
 mode ACCESS-SCENE DOT-DIVISOR 8 * { start } DOT-DIVISOR 2* { step }
 CPU-QUEUE-READ $ABCD CPU-QUEUE-WRITE start 0 ACCESS-TICK
 VREAD @ $1234 EQ CPU-READ-PENDING @ 0 EQ
 CPU-WRITE-PENDING @ 0<> -1 S" simultaneous ready requests give read the first slot" CHECK
 $200 VR@ $BEEF EQ 1 REG@ $101 EQ 0 REG@ $200 EQ
 step 1- start ACCESS-TICK CPU-WRITE-PENDING @ 0<> -1 EQ
 1 start step + 1- ACCESS-TICK
 CPU-WRITE-PENDING @ 0 EQ $200 VR@ $ABCD EQ 0 REG@ $201 EQ
 \ An unready read cannot prevent a ready write from using a slot.
 mode ACCESS-SCENE CPU-QUEUE-READ 100 CPU-READ-LEFT !
 $ABCD CPU-QUEUE-WRITE 0 CPU-WRITE-LEFT ! 1 start 1- ACCESS-TICK
 CPU-READ-PENDING @ 0<> -1 EQ CPU-READ-LEFT @ 99 EQ
 CPU-WRITE-PENDING @ 0 EQ $200 VR@ $ABCD EQ 1 REG@ $100 EQ ;
: ACCESS-BG-FETCH { mode vm -- start }
 mode ACCESS-SCENE vm DUP 9 REG! MWR-LATCH ! $0402 10 REG! 0 11 REG! DISPLAY-SIZE
 VISIBLE-START SCANLINE ! 0 DMA-BLANK ! 128 5 REG!
 HORIZONTAL-START DOT-DIVISOR 16 * - ;
: CHECK-ACCESS-BG-SLOT { mode vm slot -- }
 mode vm ACCESS-BG-FETCH slot DOT-DIVISOR * + { edge }
 CPU-QUEUE-READ 0 CPU-READ-LEFT !
 1 edge 1- ACCESS-TICK
 vm 0= IF slot 1 AND 0= ELSE vm 3 < IF slot 2 = slot 3 = OR ELSE FALSE THEN THEN { allowed }
 CPU-READ-PENDING @ 0<> allowed 0= S" VM background slot controls CPU read service" CHECK
 allowed IF VREAD @ $1234 EQ 1 REG@ $101 EQ ELSE VREAD @ $A55A EQ 1 REG@ $100 EQ THEN ;
\ Initial delay expiration cannot override a fetch mode with no CPU slot.
: CHECK-ACCESS-READY-BUT-BLOCKED { mode -- }
 mode 3 ACCESS-BG-FETCH { start }
 CPU-QUEUE-READ $ABCD CPU-QUEUE-WRITE
 ACCESS-READ-DELAYS mode CELLS + @ { delay }
 delay 1- start ACCESS-TICK
 CPU-READ-LEFT @ 1 S" read initial delay decreases one per elapsed master clock" CHECK
 CPU-READ-PENDING @ 0<> -1 EQ CPU-WRITE-PENDING @ 0<> -1 EQ
 CPU-WRITE-LEFT @ ACCESS-WRITE-DELAYS mode CELLS + @ delay 1- - 0 MAX EQ
 1 start delay + 1- ACCESS-TICK
 CPU-READ-LEFT @ 0 EQ CPU-WRITE-LEFT @ 0 EQ
 CPU-VRAM-BUSY 64 S" ready read/write stay pending when no CPU slot is available" CHECK
 VREAD @ $A55A EQ $200 VR@ $BEEF EQ
 0 SCANLINE ! -1 DMA-BLANK ! DOT-DIVISOR 8 * { edge }
 1 edge 1- ACCESS-TICK
 CPU-READ-PENDING @ 0 EQ VREAD @ $1234 EQ CPU-WRITE-PENDING @ 0<> -1 EQ
 DOT-DIVISOR 2* edge ACCESS-TICK CPU-VRAM-BUSY 0 EQ $200 VR@ $ABCD EQ ;
: CHECK-ACCESS-EDGE-AND-DMA { mode -- }
 mode 0 ACCESS-BG-FETCH { start }
 CPU-QUEUE-READ 0 CPU-READ-LEFT !
 DOT-DIVISOR 1- start ACCESS-TICK
 CPU-READ-PENDING @ 0<> -1 S" CPU service requires a dot edge rather than an interior master clock" CHECK
 1 start DOT-DIVISOR + 1- ACCESS-TICK
 CPU-READ-PENDING @ 0<> -1 S" VM zero rejects the intervening odd BG slot" CHECK
 DOT-DIVISOR start DOT-DIVISOR + ACCESS-TICK CPU-READ-PENDING @ 0 EQ
 \ Pending DMA is paused in VDW; the background's CPU slots are still usable.
 mode 0 ACCESS-BG-FETCH TO start
 $100 16 REG! $200 17 REG! 0 18 VD!
 CPU-QUEUE-READ 0 CPU-READ-LEFT ! 1 start 1- ACCESS-TICK
 CPU-READ-PENDING @ 0 EQ VREAD @ $1234 EQ
 VRAM-RUNNING @ 0<> -1 EQ VRAM-WRITE? @ 0 EQ VRAM-CLOCK @ 0 EQ
 \ The last DMA write owns its edge even after clearing its running flag.
 mode ACCESS-SCENE
 DOT-DIVISOR 8 * DOT-DIVISOR 2* + TO start
 $100 16 REG! $200 17 REG! 0 18 VD!
 -1 VRAM-WRITE? ! DOT-DIVISOR 2* 1- VRAM-CLOCK ! $ABCD VRAM-DATA !
 CPU-QUEUE-READ 0 CPU-READ-LEFT ! 1 start 1- ACCESS-TICK
 VRAM-RUNNING @ 0 EQ $200 VR@ $ABCD EQ
 CPU-READ-PENDING @ 0<> -1 S" DMA's final edge cannot be reused for a CPU VRAM access" CHECK
 DOT-DIVISOR 2* start ACCESS-TICK CPU-READ-PENDING @ 0 EQ VREAD @ $1234 EQ
 \ The same exclusion applies to the last SATB word.
 mode ACCESS-SCENE
 $5000 $3FF VR! $300 19 REG! SAT-DMA
 255 SAT-OFFSET ! DOT-DIVISOR 4 * 1- SAT-CLOCK !
 CPU-QUEUE-READ 0 CPU-READ-LEFT ! 1 start 1- ACCESS-TICK
 SAT-RUNNING @ 0 EQ SATB 255 CELLS + @ $5000 EQ
 CPU-READ-PENDING @ 0<> -1 S" SATB's final edge cannot be reused for a CPU VRAM access" CHECK
 DOT-DIVISOR 2* start ACCESS-TICK CPU-READ-PENDING @ 0 EQ
 \ Endpoint 1365 belongs to neither the prior line nor the next allowed slot.
 mode ACCESS-SCENE CPU-QUEUE-READ 0 CPU-READ-LEFT !
 1 1364 ACCESS-TICK CPU-READ-PENDING @ 0<> -1 EQ
 DOT-DIVISOR 8 * 1- 0 ACCESS-TICK CPU-READ-PENDING @ 0<> -1 EQ
 1 DOT-DIVISOR 8 * 1- ACCESS-TICK CPU-READ-PENDING @ 0 EQ
 \ With no CPU requests, the fast path must still advance VRAM DMA.
 mode ACCESS-SCENE
 $100 16 REG! $200 17 REG! 2 15 VD! 0 18 VD!
 CPU-VRAM-BUSY 0 EQ DOT-DIVISOR 4 * DOT-DIVISOR 8 * ACCESS-TICK
 $200 VR@ $1234 S" empty CPU queue fast-pass still advances DMA" CHECK
 VRAM-RUNNING @ 0 EQ VSTATUS @ 16 AND 16 EQ ;
: CHECK-ACCESS-INCREMENT { mode iw -- }
 mode ACCESS-SCENE iw 11 LSHIFT 5 REG!
 ACCESS-INCREMENTS iw CELLS + @ { increment }
 $FFFF 1 REG! $FFFF 0 REG! $100 VR@ DROP
 CPU-QUEUE-READ $DEAD CPU-QUEUE-WRITE
 DOT-DIVISOR 10 * 0 ACCESS-TICK
 VREAD @ $1234 S" unmapped CPU read uses provisional open bus" CHECK
 1 REG@ increment 1- S" CPU read increments and wraps the full sixteen-bit MARR" CHECK
 0 REG@ increment 1- S" CPU write increments and wraps the full sixteen-bit MAWR" CHECK
 0 VR@ 0 S" CPU write to unmapped ffff does not alias installed zero" CHECK
 CPU-VRAM-BUSY 0 EQ
 $5A5A increment 1- VR!
 CPU-QUEUE-READ $4321 CPU-QUEUE-WRITE 0 CPU-READ-LEFT ! 0 CPU-WRITE-LEFT !
 128 DOT-DIVISOR 10 * ACCESS-TICK
 VREAD @ $5A5A S" next same-address CPU read precedes the queued write" CHECK
 increment 1- VR@ $4321 EQ
 1 REG@ increment 2* 1- EQ 0 REG@ increment 2* 1- EQ CPU-VRAM-BUSY 0 EQ ;
: CHECK-ACCESS-STATUS-AND-RESET { mode -- }
 mode ACCESS-SCENE 3 15 VD! 24 STATUS+
 CPU-QUEUE-READ $ABCD CPU-QUEUE-WRITE
 0 VDC@ 88 S" status combines pending CPU busy with DMA events" CHECK
 CPU-VRAM-BUSY 64 EQ VSTATUS @ 0 EQ VIRQ @ 0 EQ
 CPU-READ-PENDING @ 0<> -1 EQ CPU-WRITE-PENDING @ 0<> -1 EQ
 0 VDC@ 64 S" status ACK does not cancel CPU read or write" CHECK
 1 REG@ $100 EQ 0 REG@ $200 EQ CPU-WAIT-TICKS @ 0 EQ
 CPU-VRAM-RESET
 CPU-VRAM-BUSY 0 EQ CPU-READ-LEFT @ 0 EQ CPU-WRITE-LEFT @ 0 EQ
 CPU-WRITE-DATA @ 0 EQ CPU-WAIT-TICKS @ 0 EQ
 1 CPU-READ-PENDING ! CPU-VRAM-BUSY 64 S" busy normalizes positive read flags" CHECK
 0 CPU-READ-PENDING ! 1 CPU-WRITE-PENDING ! CPU-VRAM-BUSY 64 S" busy normalizes positive write flags" CHECK
 CPU-VRAM-RESET
 64 0 ACCESS-TICK VREAD @ $A55A EQ $200 VR@ $BEEF EQ ;
: CHECK-ACCESS-WAITS-AND-PORTS { mode -- }
 mode ACCESS-SCENE DOT-DIVISOR 8 * LINE-CLOCK !
 $ABCD CPU-QUEUE-WRITE CPU-WAIT-READ
 CPU-WAIT-TICKS @ 0 S" read-only wait does not wait for a write-only request" CHECK
 MASTER-CLOCK @ 0 EQ CPU-WRITE-PENDING @ 0<> -1 EQ
 0 0 VDC! 2 VDC@ $5A S" VDC data low read does not wait on an unrelated write" CHECK
 CPU-WAIT-TICKS @ 0 EQ CPU-WRITE-PENDING @ 0<> -1 EQ
 CPU-WAIT-ALL CPU-VRAM-BUSY 0 EQ $200 VR@ $ABCD EQ 0 REG@ $201 EQ
 CPU-WAIT-TICKS @ 0> -1 EQ CPU-WAIT-TICKS @ 3 MOD 0 EQ
 \ MARR high queues without waiting for its newly issued request.
 mode ACCESS-SCENE DOT-DIVISOR 8 * LINE-CLOCK !
 1 0 VDC! 0 2 VDC! 1 3 VDC!
 CPU-WAIT-TICKS @ 0 EQ MASTER-CLOCK @ 0 EQ CPU-READ-PENDING @ 0<> -1 EQ
 1 REG@ $100 EQ VREAD @ $A55A EQ
 2 VDC@ $34 S" VDC low read waits for its prior queued read" CHECK
 CPU-READ-PENDING @ 0 EQ 1 REG@ $101 EQ
 2 0 VDC! 3 VDC@ $12 S" high-byte data read returns the prefetched high byte" CHECK
 CPU-READ-PENDING @ 0<> -1 S" selected VRR high read queues the following prefetch" CHECK
 1 REG@ $101 EQ CPU-WAIT-ALL 1 REG@ $102 EQ VREAD @ $5678 EQ
 \ MAWR/MARR/VWR data writes wait before changing a prior transfer's state.
 mode ACCESS-SCENE DOT-DIVISOR 8 * LINE-CLOCK !
 CPU-QUEUE-READ $ABCD CPU-QUEUE-WRITE
 1 0 VDC! $34 2 VDC!
 CPU-VRAM-BUSY 0 EQ VREAD @ $1234 EQ $200 VR@ $ABCD EQ
 1 REG@ $134 S" MARR low write waits for old read before modifying its address" CHECK
 0 REG@ $201 EQ
 $DEAD $234 VR! 2 3 VDC! CPU-READ-PENDING @ 0<> -1 EQ VREAD @ $1234 EQ
 CPU-WAIT-ALL VREAD @ $DEAD EQ 1 REG@ $235 EQ
 mode ACCESS-SCENE DOT-DIVISOR 8 * LINE-CLOCK !
 CPU-QUEUE-READ $ABCD CPU-QUEUE-WRITE
 0 0 VDC! $77 2 VDC!
 CPU-VRAM-BUSY 0 EQ $200 VR@ $ABCD EQ VREAD @ $1234 EQ
 0 REG@ $277 S" MAWR low write waits for old write before changing its address" CHECK
 mode ACCESS-SCENE DOT-DIVISOR 8 * LINE-CLOCK !
 2 0 VDC! $34 2 VDC! $12 3 VDC!
 CPU-WRITE-PENDING @ 0<> -1 EQ CPU-WAIT-TICKS @ 0 EQ
 $200 VR@ $BEEF EQ 0 REG@ $200 EQ
 $78 2 VDC!
 $200 VR@ $1234 S" next VWR low write waits until previous captured word commits" CHECK
 0 REG@ $201 EQ $56 3 VDC!
 CPU-WRITE-PENDING @ 0<> -1 EQ CPU-WRITE-DATA @ $5678 EQ
 CPU-WAIT-ALL $201 VR@ $5678 EQ 0 REG@ $202 EQ
 \ Register selection, non-VRAM data and VCE operations must not drain queues.
 mode ACCESS-SCENE CPU-QUEUE-READ $ABCD CPU-QUEUE-WRITE
 5 0 VDC! 0 2 VDC! 0 3 VDC! 1 VDC@ DROP
 0 2 VCE! 0 3 VCE! 4 VCE@ DROP 0 4 VCE!
 CPU-WAIT-TICKS @ 0 EQ MASTER-CLOCK @ 0 EQ CPU-VRAM-BUSY 64 EQ ;
: ACCESS-FAIL-ADVANCE -4777 THROW ;
: CHECK-ACCESS-WAIT-ERROR
 0 ACCESS-SCENE CPU-QUEUE-READ
 ['] CPU-VRAM-ADVANCE DEFER@ { saved }
 ['] ACCESS-FAIL-ADVANCE IS CPU-VRAM-ADVANCE
 ['] CPU-WAIT-ALL CATCH { error }
 saved ['] CPU-VRAM-ADVANCE DEFER!
 error -4777 S" CPU wait propagates an advance exception" CHECK
 ['] CPU-VRAM-ADVANCE DEFER@ saved S" CPU wait exception test restores its advance hook" CHECK
 CPU-READ-PENDING @ 0<> -1 EQ
 CPU-WAIT-ALL CPU-VRAM-BUSY 0 S" restored advance permits retry after exception" CHECK ;
: ACCESS-CPU-SCENE { speed -- }
 RESET CLEAN 255 MPR C! speed FAST ! 5 LINE-CLOCK ! 5 MASTER-CLOCK !
 $AD 0 CODE 2 1 CODE 0 2 CODE
 $1234 $100 VR! $100 1 REG! $BEEF VREAD ! ;
: CHECK-ACCESS-CPU-CLOCK { speed -- }
 speed ACCESS-CPU-SCENE MACHINE-STEP
 speed IF 3 ELSE 12 THEN { divisor }
 CYCLES @ 6 S" LDA absolute includes exactly one fixed VDC cycle" CHECK
 MASTER-CLOCK @ 5 - divisor 6 * EQ CPU-WAIT-TICKS @ 0 EQ A @ $EF EQ
 speed ACCESS-CPU-SCENE CPU-QUEUE-READ 1000 CPU-READ-LEFT ! MACHINE-STEP
 CYCLES @ 6 S" queued CPU wait does not double-count instruction or fixed cycles" CHECK
 CPU-WAIT-TICKS @ 0> -1 EQ CPU-WAIT-TICKS @ 3 MOD 0 EQ
 MASTER-CLOCK @ 5 - divisor 6 * CPU-WAIT-TICKS @ +
 S" CPU wait adds master clocks independently of fast/slow divider" CHECK
 A @ $34 EQ CPU-ACTIVE @ 0 EQ ;
: CHECK-ACCESS-CPU-ERROR
 1 ACCESS-CPU-SCENE CPU-QUEUE-READ 1000 CPU-READ-LEFT !
 ['] CPU-VRAM-ADVANCE DEFER@ { saved }
 ['] ACCESS-FAIL-ADVANCE IS CPU-VRAM-ADVANCE
 ['] MACHINE-STEP CATCH { error }
 saved ['] CPU-VRAM-ADVANCE DEFER!
 error -4777 S" pending VRAM wait exception escapes MACHINE-STEP" CHECK
 CPU-ACTIVE @ 0 S" MACHINE-STEP clears active state after CPU wait exception" CHECK
 CPU-VRAM-RESET ;
: ACCESS-BLOCK-SCENE { opcode -- }
 1 ACCESS-CPU-SCENE opcode 0 CODE
 $A7 A ! $5C X ! $3E Y ! ;
: CHECK-ACCESS-BLOCKS
 $E3 ACCESS-BLOCK-SCENE
 0 1 CODE $22 2 CODE 2 3 CODE 0 4 CODE 4 5 CODE 0 6 CODE
 $34 $2200 BUS! $12 $2201 BUS! $78 $2202 BUS! $56 $2203 BUS!
 $200 0 REG! 2 0 VDC! MACHINE-STEP CPU-WAIT-ALL
 $200 VR@ $1234 S" TIA interleaves low/high VWR requests without losing first word" CHECK
 $201 VR@ $5678 EQ 0 REG@ $202 EQ CPU-VRAM-BUSY 0 EQ
 A @ $A7 EQ X @ $5C EQ Y @ $3E EQ SP @ 255 EQ CYCLES @ 45 EQ
 MASTER-CLOCK @ 5 - CYCLES @ 3 * CPU-WAIT-TICKS @ + EQ
 $F3 ACCESS-BLOCK-SCENE $5678 $101 VR! $9ABC $102 VR!
 2 1 CODE 0 2 CODE 0 3 CODE $22 4 CODE 4 5 CODE 0 6 CODE
 $100 1 REG! 2 0 VDC! CPU-QUEUE-READ MACHINE-STEP CPU-WAIT-ALL
 $2200 BUS@ $34 S" TAI alternates low/high VRR requests in source order" CHECK
 $2201 BUS@ $12 EQ $2202 BUS@ $78 EQ $2203 BUS@ $56 EQ
 1 REG@ $103 S" TAI final high read leaves a completed next-word prefetch" CHECK
 VREAD @ $9ABC EQ CPU-VRAM-BUSY 0 EQ
 A @ $A7 EQ X @ $5C EQ Y @ $3E EQ SP @ 255 EQ CYCLES @ 45 EQ
 MASTER-CLOCK @ 5 - CYCLES @ 3 * CPU-WAIT-TICKS @ + EQ ;
: TEST-CPU-VRAM-ACCESS
 3 0 DO
  I CHECK-ACCESS-QUEUE-BOUNDARY I CHECK-ACCESS-PRIORITY
  4 0 DO 8 0 DO K J I CHECK-ACCESS-BG-SLOT LOOP LOOP
  I CHECK-ACCESS-READY-BUT-BLOCKED I CHECK-ACCESS-EDGE-AND-DMA
  4 0 DO J I CHECK-ACCESS-INCREMENT LOOP
  I CHECK-ACCESS-STATUS-AND-RESET I CHECK-ACCESS-WAITS-AND-PORTS
 LOOP
 CHECK-ACCESS-WAIT-ERROR 0 CHECK-ACCESS-CPU-CLOCK 1 CHECK-ACCESS-CPU-CLOCK
 CHECK-ACCESS-CPU-ERROR CHECK-ACCESS-BLOCKS ;
