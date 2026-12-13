\ VRAM DMA phase tests for the adopted 2-dot read / 2-dot write model.
\ No display permission/HSYNC stalls yet; these are not hardware captures.
\ DCR direction/permission changes below specify the current live-register model.
: DMA-TIMING-SCENE { mode length control -- }
 VIDEO-RESET mode CCONTROL !
 $1111 $100 VR! $2222 $101 VR! $3333 $102 VR! $4444 $103 VR!
 $BEEF $200 VR! $CAFE $201 VR! $A0A0 $202 VR! $B0B0 $203 VR!
 $100 16 VD! $200 17 VD! control 15 VD! length 18 VD! ;
: DMA-CHECK-ADDRESSES { src dst len -- }
 16 REG@ src S" VRAM DMA source at phase boundary" CHECK
 17 REG@ dst S" VRAM DMA destination at phase boundary" CHECK
 18 REG@ len S" VRAM DMA length at phase boundary" CHECK ;
: CHECK-VRAM-DMA-PHASES { mode -- }
 mode 1 2 DMA-TIMING-SCENE DOT-DIVISOR 2* { half }
 VRAM-RUNNING @ 0<> -1 S" LENR starts a pending VRAM DMA" CHECK
 VRAM-WRITE? @ 0 S" VRAM DMA starts with a read phase" CHECK
 VRAM-CLOCK @ 0 EQ $100 $200 1 DMA-CHECK-ADDRESSES
 $200 VR@ $BEEF S" DMA start does not immediately copy first word" CHECK
 $201 VR@ $CAFE S" DMA start does not immediately copy second word" CHECK
 VSTATUS @ 16 AND 0 EQ VIRQ @ 0 EQ
 0 VRAM-DMA-TICK VRAM-CLOCK @ 0 EQ VRAM-WRITE? @ 0 EQ
 half 1- VRAM-DMA-TICK
 VRAM-CLOCK @ half 1- S" read waits until the complete two-dot period" CHECK
 VRAM-WRITE? @ 0 EQ $100 $200 1 DMA-CHECK-ADDRESSES
 1 VRAM-DMA-TICK
 VRAM-CLOCK @ 0 EQ VRAM-WRITE? @ 0<> -1 EQ
 VRAM-DATA @ $1111 S" read phase fills a dedicated DMA word buffer" CHECK
 $100 $200 1 DMA-CHECK-ADDRESSES
 $200 VR@ $BEEF S" read phase does not write destination" CHECK
 $AAAA $100 VR! 0 VRAM-DMA-TICK
 VRAM-DATA @ $1111 S" source writes after read do not change DMA buffer" CHECK
 half 1- VRAM-DMA-TICK
 VRAM-CLOCK @ half 1- EQ VRAM-WRITE? @ 0<> -1 EQ
 $200 VR@ $BEEF S" first write waits until exact boundary" CHECK
 $100 $200 1 DMA-CHECK-ADDRESSES
 1 VRAM-DMA-TICK
 $200 VR@ $1111 S" first write uses buffered value despite changed source" CHECK
 $101 $201 0 DMA-CHECK-ADDRESSES
 VRAM-CLOCK @ 0 EQ VRAM-WRITE? @ 0 EQ VRAM-RUNNING @ 0<> -1 EQ
 VSTATUS @ 16 AND 0 S" nonfinal word does not signal VRAM completion" CHECK
 half VRAM-DMA-TICK
 VRAM-DATA @ $2222 S" second read selects the next source word" CHECK
 VRAM-WRITE? @ 0<> -1 EQ $101 $201 0 DMA-CHECK-ADDRESSES
 $BBBB $101 VR! half 1- VRAM-DMA-TICK
 $201 VR@ $CAFE S" final write has not occurred one tick before boundary" CHECK
 VSTATUS @ 16 AND 0 EQ VIRQ @ 0 EQ
 1 VRAM-DMA-TICK
 $201 VR@ $2222 S" final write uses the second captured word" CHECK
 $102 $202 $FFFF DMA-CHECK-ADDRESSES
 VRAM-RUNNING @ 0 S" final write clears running state" CHECK
 VRAM-CLOCK @ 0 S" completion discards unused accumulated clocks" CHECK
 VRAM-WRITE? @ 0 EQ VSTATUS @ 16 AND 16 EQ VIRQ @ 0<> -1 EQ
 0 VDC@ 16 AND 16 EQ VIRQ @ 0 EQ
 100000 VRAM-DMA-TICK
 VRAM-CLOCK @ 0 S" idle DMA does not accumulate clocks" CHECK
 $102 $202 $FFFF DMA-CHECK-ADDRESSES
 VSTATUS @ 16 AND 0 S" idle ticks do not replay completion" CHECK ;
\ Snapshot contains independently observable output and the pending phase state.
16 CONSTANT DMA-SNAPSHOT-CELLS
CREATE DMA-SNAPSHOT DMA-SNAPSHOT-CELLS CELLS ALLOT
: DMA-SNAPSHOT!
 $200 VR@ DMA-SNAPSHOT ! $201 VR@ DMA-SNAPSHOT CELL+ !
 $202 VR@ DMA-SNAPSHOT 2 CELLS + ! $203 VR@ DMA-SNAPSHOT 3 CELLS + !
 16 REG@ DMA-SNAPSHOT 4 CELLS + ! 17 REG@ DMA-SNAPSHOT 5 CELLS + !
 18 REG@ DMA-SNAPSHOT 6 CELLS + ! VRAM-DATA @ DMA-SNAPSHOT 7 CELLS + !
 VRAM-RUNNING @ DMA-SNAPSHOT 8 CELLS + ! VRAM-CLOCK @ DMA-SNAPSHOT 9 CELLS + !
 VRAM-WRITE? @ DMA-SNAPSHOT 10 CELLS + ! VSTATUS @ DMA-SNAPSHOT 11 CELLS + !
 VIRQ @ DMA-SNAPSHOT 12 CELLS + !
 \ VR@ above updates open bus; check it separately from the snapshot fixture.
 PC @ DMA-SNAPSHOT 13 CELLS + ! CYCLES @ DMA-SNAPSHOT 14 CELLS + !
 MASTER-CLOCK @ DMA-SNAPSHOT 15 CELLS + ! ;
: DMA-COMPARE-SNAPSHOT
 $200 VR@ DMA-SNAPSHOT @ S" split DMA first destination word" CHECK
 $201 VR@ DMA-SNAPSHOT CELL+ @ S" split DMA second destination word" CHECK
 $202 VR@ DMA-SNAPSHOT 2 CELLS + @ S" split DMA third destination word" CHECK
 $203 VR@ DMA-SNAPSHOT 3 CELLS + @ S" split DMA fourth destination word" CHECK
 16 REG@ DMA-SNAPSHOT 4 CELLS + @ EQ 17 REG@ DMA-SNAPSHOT 5 CELLS + @ EQ
 18 REG@ DMA-SNAPSHOT 6 CELLS + @ EQ VRAM-DATA @ DMA-SNAPSHOT 7 CELLS + @ EQ
 VRAM-RUNNING @ DMA-SNAPSHOT 8 CELLS + @ EQ VRAM-CLOCK @ DMA-SNAPSHOT 9 CELLS + @ EQ
 VRAM-WRITE? @ DMA-SNAPSHOT 10 CELLS + @ EQ VSTATUS @ DMA-SNAPSHOT 11 CELLS + @ EQ
 VIRQ @ DMA-SNAPSHOT 12 CELLS + @ EQ PC @ DMA-SNAPSHOT 13 CELLS + @ EQ
 CYCLES @ DMA-SNAPSHOT 14 CELLS + @ EQ MASTER-CLOCK @ DMA-SNAPSHOT 15 CELLS + @ EQ ;
: CHECK-VRAM-DMA-CHUNK { mode ticks -- }
 mode 3 2 DMA-TIMING-SCENE ticks VRAM-DMA-TICK
 VRAM-OPEN @ { bus } DMA-SNAPSHOT!
 mode 3 2 DMA-TIMING-SCENE ticks 0 ?DO 1 VRAM-DMA-TICK LOOP
 VRAM-OPEN @ bus S" split ticks preserve last DMA read open bus" CHECK
 DMA-COMPARE-SNAPSHOT
 \ Irregular 3-master-clock chunks need not align with either phase.
 mode 3 2 DMA-TIMING-SCENE ticks 3 / 0 ?DO 3 VRAM-DMA-TICK LOOP ticks 3 MOD VRAM-DMA-TICK
 VRAM-OPEN @ bus S" irregular DMA chunks preserve last read open bus" CHECK
 DMA-COMPARE-SNAPSHOT ;
: CHECK-VRAM-DMA-CHUNKS { mode -- }
 mode CCONTROL ! DOT-DIVISOR 2* { half }
 mode 0 CHECK-VRAM-DMA-CHUNK mode 1 CHECK-VRAM-DMA-CHUNK
 mode half 1- CHECK-VRAM-DMA-CHUNK mode half CHECK-VRAM-DMA-CHUNK
 mode half 1+ CHECK-VRAM-DMA-CHUNK mode half 2* CHECK-VRAM-DMA-CHUNK
 mode half 3 * CHECK-VRAM-DMA-CHUNK mode half 4 * 1- CHECK-VRAM-DMA-CHUNK
 mode half 4 * CHECK-VRAM-DMA-CHUNK mode half 7 * 1- CHECK-VRAM-DMA-CHUNK
 mode half 7 * CHECK-VRAM-DMA-CHUNK mode half 8 * 37 + CHECK-VRAM-DMA-CHUNK ;
: CHECK-VRAM-DMA-LIVE-IRQ { mode initial final -- }
 mode 0 initial 1 LSHIFT DMA-TIMING-SCENE DOT-DIVISOR 2* { half }
 half VRAM-DMA-TICK final 1 LSHIFT 15 VD!
 half 1- VRAM-DMA-TICK
 VSTATUS @ 16 AND 0 S" IRQ stays clear before final write boundary" CHECK
 1 VRAM-DMA-TICK
 VSTATUS @ 16 AND final 4 LSHIFT S" DMA IRQ permission is sampled at final write" CHECK
 VIRQ @ 0<> final 0<> EQ
 2 15 VD! VSTATUS @ 16 AND final 4 LSHIFT S" enabling after completion cannot invent a disabled event" CHECK
 0 VDC@ 16 AND final 4 LSHIFT EQ VIRQ @ 0 EQ ;
: CHECK-VRAM-DMA-LIVE-DIRECTION { mode -- }
 mode 1 0 DMA-TIMING-SCENE DOT-DIVISOR 2* { half }
 $ABCD $FF VR! half VRAM-DMA-TICK
 12 15 VD! half VRAM-DMA-TICK
 $200 VR@ $1111 S" direction change does not alter captured first value" CHECK
 $FF $1FF 0 DMA-CHECK-ADDRESSES
 half VRAM-DMA-TICK VRAM-DATA @ $ABCD S" next read uses the live decremented source" CHECK
 2 15 VD! half VRAM-DMA-TICK
 $1FF VR@ $ABCD S" second write uses the live destination" CHECK
 $100 $200 $FFFF DMA-CHECK-ADDRESSES
 VSTATUS @ 16 AND 16 EQ ;
: CHECK-VRAM-DMA-LONG { mode -- }
 VIDEO-RESET mode CCONTROL ! $1234 0 VR! 0 16 VD! 1 17 VD! 2 15 VD! $FFFF 18 VD!
 DOT-DIVISOR 2* { half }
 1 VR@ 0 S" long DMA initially leaves destination unchanged" CHECK
 half VRAM-DMA-TICK VRAM-DATA @ $1234 EQ
 1 VR@ 0 S" long DMA first read is not a write" CHECK
 0 1 $FFFF DMA-CHECK-ADDRESSES
 half VRAM-DMA-TICK 1 VR@ $1234 EQ
 1 2 $FFFE DMA-CHECK-ADDRESSES
 VRAM-RUNNING @ 0<> -1 S" ffff length does not finish after its first word" CHECK
 FINISH-VRAM-DMA
 0 1 $FFFF DMA-CHECK-ADDRESSES
 $7FFF VR@ $1234 S" long overlapping DMA reaches installed VRAM end" CHECK
 VRAM-RUNNING @ 0 EQ VRAM-CLOCK @ 0 EQ VSTATUS @ 16 AND 16 EQ ;
: TEST-VRAM-DMA-TIMING
 3 0 DO
  I CHECK-VRAM-DMA-PHASES I CHECK-VRAM-DMA-CHUNKS
  I 0 0 CHECK-VRAM-DMA-LIVE-IRQ I 0 1 CHECK-VRAM-DMA-LIVE-IRQ
  I 1 0 CHECK-VRAM-DMA-LIVE-IRQ I 1 1 CHECK-VRAM-DMA-LIVE-IRQ
  I CHECK-VRAM-DMA-LIVE-DIRECTION I CHECK-VRAM-DMA-LONG
 LOOP ;
