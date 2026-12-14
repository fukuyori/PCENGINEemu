\ Independent eligibility checks plus full row/state differential snapshots.
INCLUDE emu/pce/pce.fs
ALSO PCE DEFINITIONS
VARIABLE CHECKS VARIABLE FAILURES
: EQ { got expected -- }
 1 CHECKS +! got expected <> IF
  1 FAILURES +! ." render fast mismatch " got . expected . CR THEN ;
: CHECK ( got expected name len -- ) 2DROP EQ ;
INCLUDE tests/vce-monochrome.fs
CREATE RF-SAVED 80 CELLS ALLOT
CREATE RF-CURRENT 80 CELLS ALLOT
: RF-SNAPSHOT { dest -- }
 PIXELS dest 8 CELLS MOVE
 FRAME-RGB dest 8 CELLS + 32 MOVE
 BG-LINE dest 12 CELLS + 8 CELLS MOVE
 SP-LINE dest 20 CELLS + 8 CELLS MOVE
 SPRITE-COUNT @ dest 28 CELLS + !
 VSTATUS @ dest 29 CELLS + ! VIRQ @ dest 30 CELLS + !
 VRAM-OPEN @ dest 31 CELLS + ! COLOR-NEXT @ dest 32 CELLS + !
 SCAN-MONO @ dest 33 CELLS + ! ;
: RF-SCENE { kind divisor mode timed mono fast -- }
 VIDEO-RESET fast RENDER-FAST !
 $0202 10 REG! 0 11 REG! DISPLAY-SIZE
 divisor CCONTROL ! mode 4 * 9 REG! mode 4 * MWR-LATCH !
 67 5 REG! 67 DISPLAY-ENABLE !
 mono IF CCONTROL @ 128 OR CCONTROL ! THEN
 512 0 DO I I COLOR! LOOP
 0 COLOR-COUNT ! 0 COLOR-NEXT ! RGB LINE-RGB 512 CELLS MOVE
 mono IF 128 ELSE 0 THEN LINE-MONO ! timed TIMED-PALETTE !
 kind 1 = kind 2 = OR IF 64 SATB ! THEN
 kind 1 = IF 32 SATB CELL+ ! THEN
 kind 2 = IF 600 SATB CELL+ ! THEN
 kind 3 = kind 4 = OR IF
  64 SATB ! 32 SATB CELL+ ! 128 SATB 3 CELLS + !
  64 0 DO 65535 I VR! LOOP
 THEN
 kind 4 = IF 64 SATB 4 CELLS + ! 32 SATB 5 CELLS + ! THEN
 kind 5 = IF 17 0 DO 64 SATB I 4 * CELLS + ! 32 SATB I 4 * 1+ CELLS + ! LOOP THEN
 timed IF 196 LINE-CLOCK ! 0 0 VCE! 200 LINE-CLOCK ! $038 0 COLOR! THEN
 0 0 RENDER-LINE ;
: RF-CASE { kind divisor mode timed mono -- }
 kind divisor mode timed mono 0 RF-SCENE RF-SAVED RF-SNAPSHOT
 kind divisor mode timed mono 1 RF-SCENE RF-CURRENT RF-SNAPSHOT
 RF-SAVED 34 CELLS RF-CURRENT 34 CELLS COMPARE 0 EQ
 SPRITE-COUNT @ kind 0= IF 0 ELSE kind 4 = IF 2 ELSE kind 5 = IF 16 ELSE 1 THEN THEN THEN EQ
 RENDER-FAST-ROWS @ kind 0= IF 1 ELSE 0 THEN EQ
 VSTATUS @ 3 AND kind 4 = IF 1 ELSE kind 5 = IF 2 ELSE 0 THEN THEN EQ ;
: RF-MONO { kind divisor mode timed -- }
 kind divisor mode timed 0 RF-CASE kind divisor mode timed -1 RF-CASE ;
: RF-TIMED { kind divisor mode -- }
 kind divisor mode 0 RF-MONO kind divisor mode -1 RF-MONO ;
: RF-MODES { kind divisor -- }
 4 0 DO kind divisor I RF-TIMED LOOP ;
: RF-DIVISORS { kind -- } 3 0 DO kind I RF-MODES LOOP ;
: RF-RUN 6 0 DO I RF-DIVISORS LOOP ;
RF-RUN 1 RENDER-FAST ! TEST-VCE-MONOCHROME DEPTH 0 EQ
CHECKS @ . ." checks, " FAILURES @ . ." failures" CR
:NONAME FAILURES @ IF -4799 THROW THEN ; EXECUTE
BYE
