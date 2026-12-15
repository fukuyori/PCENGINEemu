\ RAM-flag spin skipping: sigma tests/spin-loop.fs
\ Each program runs with SPIN-ENGINE off (reference) and on; every frame's
\ CPU state, clocks, RAM, PCM bytes and the CPU state seen by every PCM-FULL
\ callback must be identical, and the engine must actually skip iterations.
INCLUDE emu/pce/pce.fs
ALSO PCE DEFINITIONS
VARIABLE CHECKS VARIABLE FAILURES
: CHECK { got expected -- } 1 CHECKS +! got expected <> IF
 1 FAILURES +! ." FAIL spin loop: " got . expected . CR THEN ;

VARIABLE HV
: MIX ( n -- ) HV @ 31 * + $FFFFFFFFFFFF AND HV ! ;
: HBYTES ( addr n -- ) 0 ?DO DUP I + C@ MIX LOOP DROP ;
VARIABLE CB-HASH VARIABLE CB-COUNT VARIABLE CB-KEEP
: CB-NOTE
 CB-HASH @ HV ! PC @ MIX A @ MIX X @ MIX Y @ MIX P @ MIX SP @ MIX
 OPCODE @ MIX STEP-START @ MIX CYCLES @ MIX CLOCKED-CYCLES @ MIX
 MASTER-CLOCK @ MIX SAMPLE-COUNT @ MIX PCM-DATA PCM-SIZE @ HBYTES
 HV @ CB-HASH ! 1 CB-COUNT +! ;
\ Leave the buffer KEEP samples short of full, so callbacks come often.
: NEAR-FULL CB-NOTE PCM-CAPACITY 4 - CB-KEEP @ 4 * - 0 MAX PCM-SIZE ! ;
: SIGNATURE ( -- hash )
 0 HV ! PC @ MIX A @ MIX X @ MIX Y @ MIX P @ MIX SP @ MIX OPCODE @ MIX
 STEP-START @ MIX CYCLES @ MIX MASTER-CLOCK @ MIX LINE-CLOCK @ MIX
 TIMER-CLOCK @ MIX TIMER-VALUE @ MIX SAMPLE-CLOCK @ MIX SAMPLE-COUNT @ MIX
 PCM-SIZE @ MIX CB-HASH @ MIX CB-COUNT @ MIX
 RAM 8192 HBYTES PCM-DATA PCM-SIZE @ HBYTES HV @ ;

VARIABLE CUR
: B, ( byte -- ) ROM CUR @ + C! 1 CUR +! ;
: AT ( logical -- ) $E000 - CUR ! ;
\ variant: 0 LDA/BNE  1 LDA/BEQ  2 CMP/BEQ  3 CMP/BNE  4 enters at the branch
: MAIN, ( variant -- )
 CASE
  0 OF $A9 B, $FF B, $85 B, $10 B, ENDOF
  1 OF $64 B, $10 B, $EA B, $EA B, ENDOF
  2 OF $A9 B, 7 B, $85 B, $10 B, ENDOF
  3 OF $A9 B, 7 B, $64 B, $10 B, ENDOF
  4 OF $A9 B, 1 B, $85 B, $10 B, ENDOF
 ENDCASE ;
: SPIN, ( variant -- )
 DUP 2 = OVER 3 = OR IF $C5 ELSE $A5 THEN B, $10 B,
 CASE 1 OF $F0 ENDOF 2 OF $F0 ENDOF $D0 SWAP ENDCASE B, $FC B, ;
: PROGRAM { variant ctl reload speed -- }
 RESET 32768 ROM-SIZE ! ROM 32768 ERASE MAP-CART
 255 MPR C! 248 MPR 1+ C! 0 MPR 7 + C!
 $E000 AT
 speed IF $D4 B, ELSE $54 B, THEN       \ CSH / CSL
 3 B, 5 B, $13 B, ctl B, $23 B, 0 B,     \ VDC CR
 $A9 B, reload B, $8D B, 0 B, $0C B,    \ timer reload
 $A9 B, reload 0<> 1 AND B, $8D B, 1 B, $0C B,
 $9C B, 2 B, $14 B, $58 B,              \ unmask, CLI
 CUR @ $E000 + { main }
 variant MAIN,
 variant 4 = IF $A9 B, $80 B, $80 B, 2 B, THEN  \ N=1 Z=0, BRA to the branch
 variant SPIN,
 $E6 B, $11 B, $80 B, main CUR @ $E000 + 1+ - 255 AND B,
 \ handler: keep A, ACK VDC and timer, bump the flag
 $E100 AT $48 B, $AD B, 0 B, 0 B, $9C B, 3 B, $14 B, $E6 B, $10 B, $68 B, $40 B,
 0 ROM $1FF8 + C! $E1 ROM $1FF9 + C! 0 ROM $1FFA + C! $E1 ROM $1FFB + C!
 $E000 PC ! 0 P !
 0 CB-HASH ! 0 CB-COUNT ! ['] NEAR-FULL IS PCM-FULL
 PCM-CAPACITY 4 - CB-KEEP @ 4 * - 0 MAX PCM-SIZE ! ;
20 CONSTANT FRAMES
CREATE REFERENCE FRAMES CELLS ALLOT
: RUN { variant ctl reload speed keep spin -- }
 keep CB-KEEP ! spin SPIN-ENGINE ! 0 FRAME-ENGINE !
 variant ctl reload speed PROGRAM
 FRAMES 0 DO
  RUN-FRAME SIGNATURE
  spin IF REFERENCE I CELLS + ! ELSE REFERENCE I CELLS + @ CHECK THEN
 LOOP ;
VARIABLE ENGAGED
: CASE-RUN { variant ctl reload speed keep -- }
 variant ctl reload speed keep 1 RUN
 SPIN-BULKS @ 0 CHECK
 variant ctl reload speed keep 0 RUN
 CB-COUNT @ 0> -1 CHECK
 SPIN-BULKS @ 0> IF 1 ENGAGED +! THEN ;
: TEST-PROGRAMS
 0 ENGAGED !
 5 0 DO
  I 8 0 1 37 CASE-RUN      \ VBlank IRQ, fast CPU
  I 0 3 1 37 CASE-RUN      \ timer IRQ only
  I 8 2 0 37 CASE-RUN      \ both, slow CPU
  I 8 0 1 1 CASE-RUN       \ callback on every sample
  I 8 0 1 4000 CASE-RUN    \ long gaps between callbacks
 LOOP
 ENGAGED @ 25 CHECK ;

\ The fixed-point test alone: one more iteration must not change A or P.
: FIXED { variant value acc flags expected -- }
 variant 0 0 0 1 PROGRAM
 $E000 AT variant SPIN, $E000 PC !
 ROM 2 + C@ OPCODE ! value RAM $10 + C! acc A ! flags P !
 SPIN-FIXED? expected CHECK A @ acc CHECK P @ flags CHECK ;
: TEST-FIXED
 0 1 9 0 0 FIXED      0 1 1 128 0 FIXED   0 $80 $80 128 -1 FIXED
 0 $80 $80 0 0 FIXED  1 0 0 2 -1 FIXED     1 0 0 0 0 FIXED
 2 7 7 3 -1 FIXED     2 7 7 2 0 FIXED      2 7 7 7 -1 FIXED
 3 5 7 1 -1 FIXED     3 9 7 128 -1 FIXED   3 9 7 129 0 FIXED
 \ code in RAM or zero page off RAM is never taken
 0 1 1 0 -1 FIXED 251 MPR 1+ C! SPIN-FIXED? -1 CHECK
 255 MPR 1+ C! SPIN-FIXED? 0 CHECK 248 MPR 1+ C!
 248 MPR 7 + C! SPIN-FIXED? 0 CHECK 0 MPR 7 + C! ;
TEST-FIXED TEST-PROGRAMS
CHECKS @ . ." spin loop checks, " FAILURES @ . ." failures" CR
FAILURES @ [IF] -4799 THROW [THEN]
BYE
