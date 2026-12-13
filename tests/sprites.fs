\ Independent pixel fixtures: eight 16x16 patterns at $4000..$41ff.
\ Tile color depends on its number and 4x4 cell, including transparent cells.
: FIXTURE-COLOR { tile row col -- color } tile 1+ row 4 / 2* + col 4 / + 15 AND ;
: SPRITE-FIXTURE
 VIDEO-RESET 64 5 VD! 7 11 VD! DISPLAY-SIZE
 8 0 DO I { tile } 16 0 DO I { row } 4 0 DO I { plane }
  0 { bits } 16 0 DO
   tile row I FIXTURE-COLOR 1 plane LSHIFT AND IF bits 1 15 I - LSHIFT OR TO bits THEN
  LOOP
  bits $4000 tile 64 * + row + plane 16 * + VR!
 LOOP LOOP LOOP ;
CREATE TEST-SP-BASE 7 , 5 , 1 , 1 , 6 , 4 , 0 , 0 ,
CREATE TEST-SP-HEIGHT 16 , 32 , 64 , 64 ,
: CHECK-SPRITE { wide cgy flip -- }
 TEST-SP-HEIGHT cgy CELLS + @ { h } wide IF 32 ELSE 16 THEN { w }
 TEST-SP-BASE wide 4 * cgy + CELLS + @ { base }
 $FC43 SATB ! $FC25 SATB CELL+ ! $FA0F SATB 2 CELLS + !
 cgy 12 LSHIFT wide 8 LSHIFT OR 131 OR $4460 OR flip 1 AND IF 2048 OR THEN flip 2 AND IF 32768 OR THEN SATB 3 CELLS + !
 h 6 + 0 DO I DRAW-LINE 64 0 DO
  0 { expected }
  I 5 w 5 + WITHIN J 3 h 3 + WITHIN AND IF
   I 5 - { xx } J 3 - { yy }
   flip 1 AND IF w 1- xx - TO xx THEN
   flip 2 AND IF h 1- yy - TO yy THEN
   base yy 16 / 2* + xx 16 / + yy 15 AND xx 15 AND FIXTURE-COLOR
   DUP IF 304 OR THEN TO expected
  THEN
  PIXELS J MAX-W * I + CELLS + @ expected S" sprite size/flip/palette pixel" CHECK
 LOOP LOOP ;
: TEST-SPRITE-SIZES
 SPRITE-FIXTURE
 2 0 DO 4 0 DO 4 0 DO K J I CHECK-SPRITE LOOP LOOP LOOP ;
: SPRITE! { raw-y raw-x pattern attr sprite -- }
 raw-y SATB sprite 4 * CELLS + ! raw-x SATB sprite 4 * 1+ CELLS + !
 pattern SATB sprite 4 * 2 + CELLS + ! attr SATB sprite 4 * 3 + CELLS + ! ;
: TEST-SPRITE-PRIORITY
 VIDEO-RESET $C0 5 VD! 7 11 VD! DISPLAY-SIZE
 $100 0 VR! $00FF $1000 VR! $FF00 $1008 VR!
 $7FFF $4000 VR! $FFFF $4050 VR!
 64 32 $200 0 0 SPRITE! 64 32 $202 128 1 SPRITE!
 0 DRAW-LINE PIXELS @ 258 S" transparent lower-index sprite reveals next sprite" CHECK
 PIXELS CELL+ @ 9 S" background hides low-priority winner despite next sprite foreground" CHECK
 VSTATUS @ 1 AND 0 S" collision flag stays clear when disabled" CHECK
 $00DF $1000 VR! $DF00 $1008 VR!
 0 DRAW-LINE PIXELS 2 CELLS + @ 257 S" background color zero reveals low-priority sprite" CHECK
 128 SATB 3 CELLS + ! 0 DRAW-LINE
 PIXELS CELL+ @ 257 S" foreground sprite overrides opaque background" CHECK
 $C1 5 VD! 0 DRAW-LINE VSTATUS @ 1 AND 1 S" sprite zero collision raises enabled flag" CHECK
 VIRQ @ 0<> -1 EQ 0 VDC@ DROP VIRQ @ 0 EQ
 $C0 5 VD! 0 DRAW-LINE 1 5 VD! VIRQ @ 0 S" enabling collision later does not replay an old hit" CHECK
 VIDEO-RESET 65 5 VD! $FFFF $4000 VR!
 64 32 $200 128 1 SPRITE! 64 32 $200 128 2 SPRITE!
 0 DRAW-LINE VSTATUS @ 1 AND 0 S" nonzero sprite overlaps are not sprite-zero collisions" CHECK ;
: TEST-SPRITE-LIMIT
 VIDEO-RESET 66 5 VD! 7 11 VD! DISPLAY-SIZE
 $FFFF $4000 VR! $FFFF $4050 VR!
 15 0 DO 64 544 $200 128 I SPRITE! LOOP
 64 32 $200 $180 15 SPRITE!
 0 DRAW-LINE
 PIXELS @ 257 S" sixteenth slot draws the left half of a wide sprite" CHECK
 PIXELS 15 CELLS + @ 257 EQ PIXELS 16 CELLS + @ 0 S" wide sprite loses only the seventeenth slot" CHECK
 SPRITE-COUNT @ 16 EQ VSTATUS @ 2 AND 2 EQ
 $980 SATB 15 4 * 3 + CELLS + ! 0 DRAW-LINE
 PIXELS @ 258 S" clipped wide sprite keeps horizontal flip" CHECK
 PIXELS 16 CELLS + @ 0 EQ
 0 VDC@ DROP 64 5 VD! 0 DRAW-LINE VSTATUS @ 2 AND 0 S" overflow flag stays clear when disabled" CHECK
 66 5 VD! VIRQ @ 0 S" enabling overflow later does not replay the old event" CHECK
 VIDEO-RESET 66 5 VD!
 16 0 DO 64 544 $200 128 I SPRITE! LOOP
 0 DRAW-LINE VSTATUS @ 2 AND 0 S" exactly sixteen slots do not overflow" CHECK
 64 32 $200 128 16 SPRITE! 0 DRAW-LINE
 SPRITE-COUNT @ 16 EQ VSTATUS @ 2 AND 2 S" offscreen sprites consume slots" CHECK ;
: TEST-SPRITE-CLIPPING
 SPRITE-FIXTURE 56 24 $20F 131 0 SPRITE!
 10 0 DO I DRAW-LINE 64 0 DO
  0 { expected }
  I 8 < J 8 < AND IF 7 J 8 + I 8 + FIXTURE-COLOR DUP IF 304 OR THEN TO expected THEN
  PIXELS J MAX-W * I + CELLS + @ expected S" sprite clips at top/left without wrapping" CHECK
 LOOP LOOP
 64 88 $20F 131 0 SPRITE! 0 DRAW-LINE
 64 0 DO 0 { expected }
  I 56 >= IF 7 0 I 56 - FIXTURE-COLOR DUP IF 304 OR THEN TO expected THEN
  PIXELS I CELLS + @ expected S" sprite clips at right without wrapping" CHECK LOOP ;
