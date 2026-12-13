\ SATB transfer's adopted four-dot word clock; no HSYNC/display arbitration yet.
\ Capturing DVSSR at start is an explicit model, not a hardware timing claim.
\ Raw SAT-DMA-TICK returns unused clocks; combined VDC-DMA-TICK consumes them.
: SAT-TIMING-FILL { mode control -- }
 VIDEO-RESET mode CCONTROL ! control 15 VD!
 256 0 DO $5000 I + $300 I + VR! $A000 I + SATB I CELLS + ! LOOP ;
: SAT-TIMING-SCENE { mode control -- }
 mode control SAT-TIMING-FILL $300 19 VD! SAT-DMA ;
: CHECK-SAT-WORD-BOUNDARIES { mode -- }
 mode 1 SAT-TIMING-SCENE DOT-DIVISOR 4 * { period }
 SAT-RUNNING @ 0<> -1 EQ SAT-OFFSET @ 0 EQ SAT-CLOCK @ 0 EQ
 SAT-SOURCE @ $300 S" SATB start captures DVSSR source" CHECK
 SAT-PENDING @ 0 S" SATB start consumes its one-shot request" CHECK
 SATB @ $A000 S" starting SATB DMA does not copy its first word immediately" CHECK
 0 SAT-DMA-TICK 0 EQ SAT-OFFSET @ 0 EQ
 period 1- SAT-DMA-TICK 0 S" unfinished SATB consumes all supplied clocks" CHECK
 SAT-OFFSET @ 0 EQ SAT-CLOCK @ period 1- EQ SATB @ $A000 EQ
 1 SAT-DMA-TICK 0 EQ
 SAT-OFFSET @ 1 S" first SATB word arrives at exact four-dot boundary" CHECK
 SAT-CLOCK @ 0 EQ SATB @ $5000 EQ SATB CELL+ @ $A001 EQ
 $1111 $300 VR! $2222 $301 VR! period SAT-DMA-TICK 0 EQ
 SATB @ $5000 S" modifying a copied source word does not rewrite SATB" CHECK
 SATB CELL+ @ $2222 S" changing source before its read changes next SATB word" CHECK
 SAT-OFFSET @ 2 EQ SATB 2 CELLS + @ $A002 EQ
 period 254 * 1- SAT-DMA-TICK 0 EQ
 SAT-OFFSET @ 255 S" penultimate SATB boundary leaves one final word pending" CHECK
 SAT-CLOCK @ period 1- EQ
 SATB 254 CELLS + @ $50FE EQ SATB 255 CELLS + @ $A0FF EQ
 VSTATUS @ 8 AND 0 S" SATB completion stays clear one tick before final word" CHECK
 VIRQ @ 0 EQ
 1 SAT-DMA-TICK 0 EQ
 SATB 255 CELLS + @ $50FF S" final SATB word arrives at completion boundary" CHECK
 SAT-OFFSET @ 256 EQ SAT-RUNNING @ 0 EQ SAT-CLOCK @ 0 EQ
 SAT-SOURCE @ $300 EQ 19 REG@ $300 EQ
 VSTATUS @ 8 AND 8 EQ VIRQ @ 0<> -1 EQ 0 VDC@ 8 AND 8 EQ VIRQ @ 0 EQ
 37 SAT-DMA-TICK 37 S" idle SATB returns every supplied clock" CHECK
 SAT-OFFSET @ 256 EQ SAT-CLOCK @ 0 EQ VSTATUS @ 8 AND 0 EQ
 mode 1 SAT-TIMING-SCENE
 period 256 * 37 + SAT-DMA-TICK 37 S" SATB completion returns surplus clocks" CHECK
 SAT-RUNNING @ 0 EQ SAT-CLOCK @ 0 EQ SAT-OFFSET @ 256 EQ ;
265 CONSTANT SAT-SNAPSHOT-CELLS
CREATE SAT-SNAPSHOT SAT-SNAPSHOT-CELLS CELLS ALLOT
: SAT-SNAPSHOT! { unused -- }
 SATB SAT-SNAPSHOT 256 CELLS MOVE
 SAT-OFFSET @ SAT-SNAPSHOT 256 CELLS + ! SAT-CLOCK @ SAT-SNAPSHOT 257 CELLS + !
 SAT-RUNNING @ SAT-SNAPSHOT 258 CELLS + ! SAT-SOURCE @ SAT-SNAPSHOT 259 CELLS + !
 SAT-PENDING @ SAT-SNAPSHOT 260 CELLS + ! VSTATUS @ SAT-SNAPSHOT 261 CELLS + !
 VIRQ @ SAT-SNAPSHOT 262 CELLS + ! VRAM-OPEN @ SAT-SNAPSHOT 263 CELLS + !
 unused SAT-SNAPSHOT 264 CELLS + ! ;
: SAT-COMPARE-SNAPSHOT { unused -- }
 256 0 DO SATB I CELLS + @ SAT-SNAPSHOT I CELLS + @ S" split SATB word contents" CHECK LOOP
 SAT-OFFSET @ SAT-SNAPSHOT 256 CELLS + @ EQ SAT-CLOCK @ SAT-SNAPSHOT 257 CELLS + @ EQ
 SAT-RUNNING @ SAT-SNAPSHOT 258 CELLS + @ EQ SAT-SOURCE @ SAT-SNAPSHOT 259 CELLS + @ EQ
 SAT-PENDING @ SAT-SNAPSHOT 260 CELLS + @ EQ VSTATUS @ SAT-SNAPSHOT 261 CELLS + @ EQ
 VIRQ @ SAT-SNAPSHOT 262 CELLS + @ EQ VRAM-OPEN @ SAT-SNAPSHOT 263 CELLS + @ EQ
 unused SAT-SNAPSHOT 264 CELLS + @ S" split SATB returns the same aggregate surplus clocks" CHECK ;
: CHECK-SAT-CHUNK { mode ticks -- }
 mode 1 SAT-TIMING-SCENE ticks SAT-DMA-TICK SAT-SNAPSHOT!
 mode 1 SAT-TIMING-SCENE 0 { unused }
 ticks 0 ?DO 1 SAT-DMA-TICK unused + TO unused LOOP unused SAT-COMPARE-SNAPSHOT
 mode 1 SAT-TIMING-SCENE 0 TO unused
 ticks 3 / 0 ?DO 3 SAT-DMA-TICK unused + TO unused LOOP
 ticks 3 MOD SAT-DMA-TICK unused + SAT-COMPARE-SNAPSHOT ;
: CHECK-SAT-CHUNKS { mode -- }
 mode CCONTROL ! DOT-DIVISOR 4 * { period }
 mode 0 CHECK-SAT-CHUNK mode period 1- CHECK-SAT-CHUNK
 mode period CHECK-SAT-CHUNK mode period 1+ CHECK-SAT-CHUNK
 mode period 127 * 1+ CHECK-SAT-CHUNK mode period 256 * 1- CHECK-SAT-CHUNK
 mode period 256 * CHECK-SAT-CHUNK mode period 256 * 37 + CHECK-SAT-CHUNK ;
: CHECK-SAT-SOURCE-CAPTURE { mode -- }
 mode 1 SAT-TIMING-SCENE DOT-DIVISOR 4 * { period }
 256 0 DO $6000 I + $400 I + VR! LOOP
 period SAT-DMA-TICK DROP
 $400 19 VD! SAT-SOURCE @ $300 S" DVSSR changes do not retarget running SATB transfer" CHECK
 SAT-PENDING @ 0<> -1 S" DVSSR change requests a later SATB transfer" CHECK
 FINISH-SAT-DMA SATB @ $5000 EQ SATB CELL+ @ $5001 EQ SATB 255 CELLS + @ $50FF EQ
 SAT-PENDING @ 0<> -1 S" running transfer completion preserves the next SATB request" CHECK
 SAT-DMA SAT-SOURCE @ $400 EQ SAT-PENDING @ 0 EQ FINISH-SAT-DMA
 256 0 DO SATB I CELLS + @ $6000 I + S" next SATB transfer uses newly captured DVSSR" CHECK LOOP ;
: CHECK-SAT-SOURCE-BOUNDARIES { mode -- }
 mode 0 SAT-TIMING-FILL $1234 $7FFF VR! $7FFF 19 VD! SAT-DMA
 FINISH-SAT-DMA
 256 0 DO SATB I CELLS + @ $1234 S" uninstalled SATB source uses provisional open bus" CHECK LOOP
 SAT-SOURCE @ $7FFF EQ 19 REG@ $7FFF EQ
 mode 0 SAT-TIMING-FILL $5678 0 VR! $9ABC 1 VR! $1234 $100 VR!
 $FFFF 19 VD! SAT-DMA $100 VR@ DROP DOT-DIVISOR 4 * { period }
 period SAT-DMA-TICK DROP SATB @ $1234 EQ
 period SAT-DMA-TICK DROP SATB CELL+ @ $5678 S" SATB source address wraps at sixteen bits" CHECK
 period SAT-DMA-TICK DROP SATB 2 CELLS + @ $9ABC EQ
 FINISH-SAT-DMA SAT-SOURCE @ $FFFF EQ 19 REG@ $FFFF EQ SATB 255 CELLS + @ 0 EQ ;
: CHECK-SAT-RESET { mode -- }
 mode 1 SAT-TIMING-SCENE DOT-DIVISOR 4 * SAT-DMA-TICK DROP
 SAT-OFFSET @ 1 EQ VIDEO-RESET
 SAT-RUNNING @ 0 EQ SAT-CLOCK @ 0 EQ SAT-OFFSET @ 0 EQ SAT-PENDING @ 0 EQ
 10000 SAT-DMA-TICK 10000 S" reset cancels SATB and returns all subsequent clocks" CHECK
 SATB @ 0 EQ SATB 255 CELLS + @ 0 EQ VSTATUS @ 8 AND 0 EQ ;
: CHECK-SAT-LIVE-IRQ { mode initial final -- }
 mode initial SAT-TIMING-SCENE DOT-DIVISOR 4 * { period }
 period 255 * SAT-DMA-TICK DROP final 15 VD!
 period 1- SAT-DMA-TICK DROP VSTATUS @ 8 AND 0 EQ VIRQ @ 0 EQ
 1 SAT-DMA-TICK DROP VSTATUS @ 8 AND final 3 LSHIFT S" SATB uses DCR permission at final word" CHECK
 VIRQ @ 0<> final 0<> EQ
 1 15 VD! VSTATUS @ 8 AND final 3 LSHIFT S" late SATB IRQ enable does not invent a disabled completion" CHECK
 0 VDC@ 8 AND final 3 LSHIFT EQ VIRQ @ 0 EQ ;
: CHECK-SAT-DEVICE-CLOCK { mode -- }
 RESET mode 1 SAT-TIMING-SCENE DOT-DIVISOR 4 * { period }
 \ Eight-dot HSYNC exclusion precedes the first four-dot SATB word.
 period 3 * 1- DEVICE-TICK SAT-OFFSET @ 0 EQ
 1 DEVICE-TICK SAT-OFFSET @ 1 EQ SATB @ $5000 EQ
 period 256 * { work } 1365 period 2* - { allowed }
 work work allowed 1- + allowed / period 2* * + { elapsed }
 \ In /4, three initial blank lines are insufficient; the visible region
 \ then pauses DMA until the VBlank event at the end of the first blank line.
 work VISIBLE-START allowed * > IF elapsed HEIGHT @ 1+ 1365 * + TO elapsed THEN
 elapsed period 3 * - DEVICE-TICK
 SAT-RUNNING @ 0 EQ SAT-OFFSET @ 256 EQ MASTER-CLOCK @ elapsed EQ
 VSTATUS @ 8 AND 8 EQ SATB 255 CELLS + @ $50FF EQ
 \ A pending SATB must receive the remainder of the same CPU/device chunk
 \ after a scanline boundary starts it, excluding the new line's HSYNC.
 RESET mode 1 SAT-TIMING-FILL $300 19 VD!
 VISIBLE-START HEIGHT @ + SCANLINE ! 1364 LINE-CLOCK !
 period 3 * 1+ DEVICE-TICK
 SAT-RUNNING @ 0<> -1 EQ SAT-OFFSET @ 1 S" DMA started at vblank consumes same-chunk remaining clocks" CHECK
 SAT-CLOCK @ 0 EQ SATB @ $5000 EQ MASTER-CLOCK @ period 3 * 1+ EQ LINE-CLOCK @ period 3 * EQ ;
: SAT-TIMING-VRAM-START
 $CAFE $100 VR! $BEEF $200 VR! $100 16 VD! $200 17 VD! 0 18 VD! ;
: CHECK-SAT-PRIORITY { mode -- }
 mode 3 SAT-TIMING-SCENE SAT-TIMING-VRAM-START
 DOT-DIVISOR 4 * { period } DOT-DIVISOR 2* { half }
 period 256 * 1- VDC-DMA-TICK
 SAT-OFFSET @ 255 EQ SAT-CLOCK @ period 1- EQ
 VRAM-RUNNING @ 0<> -1 EQ VRAM-CLOCK @ 0 EQ VRAM-WRITE? @ 0 EQ
 $200 VR@ $BEEF S" SATB priority holds VRAM DMA destination unchanged" CHECK
 1 half 1- + VDC-DMA-TICK
 SAT-RUNNING @ 0 EQ SAT-CLOCK @ 0 EQ VSTATUS @ 8 AND 8 EQ
 VRAM-CLOCK @ half 1- S" SATB surplus resumes VRAM DMA in the same chunk" CHECK
 VRAM-WRITE? @ 0 EQ $200 VR@ $BEEF EQ
 1 VDC-DMA-TICK VRAM-WRITE? @ 0<> -1 EQ VRAM-DATA @ $CAFE EQ VRAM-CLOCK @ 0 EQ
 half VDC-DMA-TICK $200 VR@ $CAFE EQ VRAM-RUNNING @ 0 EQ
 VSTATUS @ 24 AND 24 S" both priority-ordered DMA completion events are retained" CHECK
 0 VDC@ 24 AND 24 EQ VIRQ @ 0 EQ
 \ SATB also pauses a VRAM DMA with a captured read waiting for its write.
 mode 3 SAT-TIMING-FILL SAT-TIMING-VRAM-START half VRAM-DMA-TICK
 VRAM-WRITE? @ 0<> -1 EQ $300 19 VD! SAT-DMA
 period 256 * half 1- + VDC-DMA-TICK
 SAT-RUNNING @ 0 EQ VRAM-WRITE? @ 0<> -1 EQ VRAM-CLOCK @ half 1- EQ
 $200 VR@ $BEEF S" SATB pause preserves a pending VRAM write phase" CHECK
 1 VDC-DMA-TICK $200 VR@ $CAFE EQ VRAM-RUNNING @ 0 EQ ;
: TEST-SATB-DMA-TIMING
 3 0 DO
  I CHECK-SAT-WORD-BOUNDARIES I CHECK-SAT-CHUNKS I CHECK-SAT-SOURCE-CAPTURE
  I CHECK-SAT-SOURCE-BOUNDARIES I CHECK-SAT-RESET
  I 0 0 CHECK-SAT-LIVE-IRQ I 0 1 CHECK-SAT-LIVE-IRQ
  I 1 0 CHECK-SAT-LIVE-IRQ I 1 1 CHECK-SAT-LIVE-IRQ
  I CHECK-SAT-DEVICE-CLOCK I CHECK-SAT-PRIORITY
 LOOP ;
