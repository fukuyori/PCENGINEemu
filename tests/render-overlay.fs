\ Sprite-over-background composition: RENDER-FAST 1 against the per-pixel
\ RENDER-FAST 0 loop with non-zero backgrounds and mixed sprite priority.
INCLUDE emu/pce/pce.fs
ALSO PCE DEFINITIONS
VARIABLE CHECKS VARIABLE FAILURES VARIABLE RNG-STATE
: EQ { got expected -- }
 1 CHECKS +! got expected <> IF
  1 FAILURES +! ." render overlay mismatch " got . expected . CR THEN ;
: RND ( -- u ) RNG-STATE @ 1103515245 * 12345 + $7FFFFFFF AND DUP RNG-STATE ! 8 RSHIFT ;
VARIABLE DENSITY
: FAKE-SPRITES { line -- }
 \ Arbitrary SP entries: color/palette/256, priority 1024, sprite-0 512.
 SP-LINE MAX-W CELLS ERASE 1 SPRITE-COUNT !
 MAX-W 0 DO
  RND 7 AND DENSITY @ < IF
   RND 255 AND 256 OR RND 1 AND IF 1024 OR THEN RND 1 AND IF 512 OR THEN
   SP-LINE I CELLS + !
  THEN
 LOOP ;
' FAKE-SPRITES IS RENDER-SPRITE-LINE
CREATE SAVED-INDEXED MAX-W CELLS ALLOT CREATE SAVED-RGB MAX-W 4 * ALLOT
: SCENE { seed width mono fast -- }
 VIDEO-RESET fast RENDER-FAST !
 $0202 10 REG! width 8 / 1- 11 REG! DISPLAY-SIZE
 0 CCONTROL ! 0 9 REG! 0 MWR-LATCH !
 195 5 REG! 195 DISPLAY-ENABLE !
 mono IF CCONTROL @ 128 OR CCONTROL ! THEN
 512 0 DO I 37 * 511 AND I COLOR! LOOP
 0 COLOR-COUNT ! 0 COLOR-NEXT ! 0 TIMED-PALETTE !
 seed RNG-STATE ! 32768 0 DO RND 65535 AND I VR! LOOP
 \ Some tiles fully transparent so background index 0 also occurs.
 64 0 DO I 3 AND 0= IF 0 I VR! THEN LOOP
 seed RNG-STATE ! 0 0 RENDER-LINE ;
: ONE-CASE { seed width mono -- }
 seed width mono 0 SCENE
 PIXELS SAVED-INDEXED width CELLS MOVE FRAME-RGB SAVED-RGB width 4 * MOVE
 seed width mono 1 SCENE
 SAVED-INDEXED width CELLS PIXELS width CELLS COMPARE 0 EQ
 SAVED-RGB width 4 * FRAME-RGB width 4 * COMPARE 0 EQ
 RENDER-FAST-ROWS @ 0 EQ ;
: RUN
 9 0 DO I DENSITY !
  20 0 DO
   I 7919 * J + 1+ { seed }
   seed 256 0 ONE-CASE seed 256 -1 ONE-CASE seed 336 0 ONE-CASE seed 512 -1 ONE-CASE seed 8 0 ONE-CASE
  LOOP
 LOOP ;
: REF-ROW? { sprite line -- flag }
 \ DRAW-SPRITE's entry condition, written as in its first lines.
 sprite 3 SAT@ { attr } sprite 0 SAT@ 1023 AND 64 - { yy }
 attr 12 RSHIFT 3 AND DUP 2 >= IF DROP 64 ELSE 1 SWAP LSHIFT 16 * THEN { sh }
 line yy - 0 sh WITHIN ;
: ROW-SWEEP
 VIDEO-RESET
 4 0 DO 1024 0 DO
  I SATB 20 CELLS + ! J 12 LSHIFT $8F7F OR SATB 23 CELLS + !
  I 3 AND 0= IF 1 ELSE 37 THEN { stride }
  0 BEGIN DUP 263 < WHILE
   DUP 5 SWAP SPRITE-ROW? 0<> OVER 5 SWAP REF-ROW? 0<> EQ stride +
  REPEAT DROP
 LOOP LOOP ;
RUN ROW-SWEEP DEPTH 0 EQ
CHECKS @ . ." render overlay checks, " FAILURES @ . ." failures" CR
:NONAME FAILURES @ IF -4799 THROW THEN ; EXECUTE
BYE
