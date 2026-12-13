\ Static MWR mode tests; include after tests/sprites.fs in the PCE vocabulary.
\ Expected pixels are scalar fixture values, not decoded by renderer helpers.
\ These checks cover selected planes/open-bus reads, not VRAM slot timings.
: MODE-BG-COLOR { row col -- color } row 3 * col 5 * + 15 AND ;
: MODE-BG-FIXTURE
 VIDEO-RESET 128 5 REG! 0 11 REG! 7 13 REG! DISPLAY-SIZE
 $A100 0 VR!
 8 0 DO I { row } 4 0 DO I { plane }
  0 { bits } 8 0 DO
   row I MODE-BG-COLOR 1 plane LSHIFT AND IF bits 1 7 I - LSHIFT OR TO bits THEN
  LOOP
  plane 1 AND IF bits 8 LSHIFT TO bits THEN
  $1000 row + plane 2 / 8 * + { addr }
  addr CELLS VRAM + @ bits OR addr VR!
 LOOP LOOP ;
: MODE-BG-EXPECTED { mwr row col -- color }
 row col MODE-BG-COLOR
 mwr 3 AND 3 = IF mwr 128 AND IF 12 ELSE 3 THEN AND THEN ;
: MODE-BG-ROW { mwr row -- }
 mwr 9 REG!
 $100 row TILE-ROW { packed }
 mwr 3 AND 3 = mwr 128 AND 0= AND IF $1000 ELSE $1008 THEN row + { last }
 VRAM-OPEN @ VRAM last CELLS + @ S" TILE-ROW reads only the selected CG planes" CHECK
 row DRAW-LINE
 8 0 DO
  mwr row I MODE-BG-EXPECTED { color }
  packed I 4 * RSHIFT 15 AND color S" packed background row respects VM/CM" CHECK
  color DUP IF 160 OR THEN { pixel }
  PIXELS row MAX-W * I + CELLS + @ pixel S" background mode/palette/transparent pixel" CHECK
  $100 row I TILE-PIXEL color S" scalar background pixel respects VM/CM" CHECK
  VRAM-OPEN @ VRAM last CELLS + @ S" TILE-PIXEL reads only the selected CG planes" CHECK
 LOOP ;
: TEST-MODE-BACKGROUNDS
 MODE-BG-FIXTURE
 2 0 DO 4 0 DO J 7 LSHIFT I OR { mwr }
  8 0 DO mwr I MODE-BG-ROW LOOP
 LOOP LOOP
 \ An otherwise nonzero palette must not replace transparent BG color zero.
 3 9 REG! 0 DRAW-LINE PIXELS @ 0 S" selected-zero BG uses palette zero" CHECK
 131 9 REG! 0 DRAW-LINE PIXELS @ 0 S" upper-CG zero BG also uses palette zero" CHECK
 \ The upper MWR byte has no pixel effect, for each VM/CM combination.
 2 0 DO 4 0 DO J 7 LSHIFT I OR $FF00 OR { mwr }
  8 0 DO mwr I MODE-BG-ROW LOOP
 LOOP LOOP ;
CREATE MODE-BAT-WIDTHS 32 , 64 , 128 , 128 ,
: MODE-BAT-COLOR { tile-x tile-y -- color } tile-x tile-y 3 * + 15 AND 4 LSHIFT 1 OR ;
: CHECK-MODE-SCREEN { screen upper -- }
 VIDEO-RESET 128 5 REG! 1 11 REG! 3 13 REG! DISPLAY-SIZE
 MODE-BAT-WIDTHS screen 3 AND CELLS + @ { bw }
 screen 4 AND IF 64 ELSE 32 THEN { bh }
 screen 4 LSHIFT upper OR 9 REG!
 8 0 DO $00FF $4000 I + VR! LOOP
 bh 0 DO bw 0 DO
  I J MODE-BAT-COLOR 240 AND 8 LSHIFT $400 OR
  J bw * I + VR!
 LOOP LOOP
 bw 8 * 3 - 7 REG! bh 8 * 2 - 8 REG!
 4 0 DO I DRAW-LINE 16 0 DO
  bw 8 * 3 - I + bw 8 * MOD 8 / { xx }
  bh 8 * 2 - J + bh 8 * MOD 8 / { yy }
  PIXELS J MAX-W * I + CELLS + @ xx yy MODE-BAT-COLOR
  S" SCREEN dimensions wrap BAT across both edges" CHECK
 LOOP LOOP ;
: TEST-MODE-SCREENS
 8 0 DO I 0 CHECK-MODE-SCREEN I $FF00 CHECK-MODE-SCREEN LOOP ;
: MODE-SPRITE-FIXTURE
 VIDEO-RESET 64 5 REG! 0 11 REG! DISPLAY-SIZE
 $FFFF $4000 VR! $FFFF $4030 VR!
 64 32 $200 131 0 SPRITE! ;
: CHECK-MODE-SPRITE { sm pair upper -- }
 sm 2 LSHIFT upper OR 9 REG!
 $200 pair OR SATB 2 CELLS + !
 0 DRAW-LINE
 sm 1 = IF pair IF 2 ELSE 1 THEN ELSE 9 THEN 304 OR { expected }
 8 0 DO PIXELS I CELLS + @ expected S" sprite SM/pattern-LSB selects expected color planes" CHECK LOOP
 sm 1 = pair 0= AND IF 0 ELSE $FFFF THEN { bus }
 VRAM-OPEN @ bus S" sprite fetch leaves last selected plane on open bus" CHECK
 \ The public 3-argument helper retains its ordinary 4bpp contract.
 $100 0 0 SPRITE-PIXEL 9 S" raw sprite pixel helper stays four-plane" CHECK ;
: TEST-MODE-SPRITES
 MODE-SPRITE-FIXTURE
 4 0 DO 2 0 DO J I 0 CHECK-MODE-SPRITE J I $FF00 CHECK-MODE-SPRITE LOOP LOOP ;
: CHECK-MODE-SPRITE-SIZE { wide cgy flip pair -- }
 SPRITE-FIXTURE 4 9 REG!
 TEST-SP-HEIGHT cgy CELLS + @ { h } wide IF 32 ELSE 16 THEN { w }
 TEST-SP-BASE wide 4 * cgy + CELLS + @ { base }
 67 SATB ! 37 SATB CELL+ ! $20E pair OR SATB 2 CELLS + !
 cgy 12 LSHIFT wide 8 LSHIFT OR 131 OR
 flip 1 AND IF 2048 OR THEN flip 2 AND IF 32768 OR THEN SATB 3 CELLS + !
 h 6 + 0 DO I DRAW-LINE 64 0 DO
  0 { expected }
  I 5 w 5 + WITHIN J 3 h 3 + WITHIN AND IF
   I 5 - { xx } J 3 - { yy }
   flip 1 AND IF w 1- xx - TO xx THEN
   flip 2 AND IF h 1- yy - TO yy THEN
   base yy 16 / 2* + xx 16 / + yy 15 AND xx 15 AND FIXTURE-COLOR
   pair 2* RSHIFT 3 AND DUP IF 304 OR THEN TO expected
  THEN
  PIXELS J MAX-W * I + CELLS + @ expected S" two-plane sprite size/flip/palette pixel" CHECK
 LOOP LOOP ;
: CHECK-MODE-SPRITE-PAIRS { wide cgy flip -- }
 wide cgy flip 0 CHECK-MODE-SPRITE-SIZE wide cgy flip 1 CHECK-MODE-SPRITE-SIZE ;
: TEST-MODE-SPRITE-SIZES
 2 0 DO 4 0 DO 4 0 DO K J I CHECK-MODE-SPRITE-PAIRS LOOP LOOP LOOP ;
: TEST-MODE-SPRITE-COLLISION
 VIDEO-RESET 65 5 REG! 0 11 REG! DISPLAY-SIZE 4 9 REG!
 $FFFF $4020 VR!
 64 32 $200 131 0 SPRITE! 64 32 $200 131 1 SPRITE!
 0 DRAW-LINE
 PIXELS @ 0 S" discarded sprite planes are transparent" CHECK
 VSTATUS @ 1 AND 0 S" discarded sprite planes do not collide" CHECK
 $201 SATB 2 CELLS + ! $201 SATB 6 CELLS + ! 0 DRAW-LINE
 PIXELS @ 305 S" alternate two-plane selection draws sprite" CHECK
 VSTATUS @ 1 AND 1 S" selected opaque sprite planes collide" CHECK ;
: TEST-VIDEO-MODES
 TEST-MODE-BACKGROUNDS TEST-MODE-SCREENS TEST-MODE-SPRITES
 TEST-MODE-SPRITE-SIZES TEST-MODE-SPRITE-COLLISION ;
