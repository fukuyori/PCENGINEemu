\ Explicit static snapshots. The standard renderer and its reads are unchanged.
\ Reading a snapshot uses one VR@ per needed plane, including offscreen parts;
\ this intentionally differs from the standard pixel-by-pixel open-bus trace.
10 CONSTANT SC-H-SEALED
CREATE SC-HEADERS 2 11 * CELLS ALLOT
CREATE SC-ENTRIES 2 16 * 12 * CELLS ALLOT
CREATE SC-WORDS 2 16 * 4 * CELLS ALLOT
CREATE SC-MASKS 2 16 * CELLS ALLOT
CREATE SC-REVISIONS 2 CELLS ALLOT SC-REVISIONS 2 CELLS ERASE
VARIABLE SC-DISPLAY-BANK
: SC-REV ( bank -- addr ) CELLS SC-REVISIONS + ;
: SC-H ( bank field -- addr ) SWAP 11 * + CELLS SC-HEADERS + ;
: SC-E ( bank index field -- addr ) >R SWAP 16 * + 12 * R> + CELLS SC-ENTRIES + ;
: SC-W ( bank index plane -- addr ) >R SWAP 16 * + 4 * R> + CELLS SC-WORDS + ;
: SC-M ( bank index -- addr ) SWAP 16 * + CELLS SC-MASKS + ;
: SC-VALID? ( bank -- flag )
 DUP SD-H-VALID SC-H @ SWAP SD-H-GENERATION SC-H @ SD-GENERATION @ = AND ;
: SC-RESET ( -- )
 2 0 DO 1 I SC-REV +! LOOP
 SC-HEADERS 2 11 * CELLS ERASE SC-ENTRIES 2 16 * 12 * CELLS ERASE
 SC-WORDS 2 16 * 4 * CELLS ERASE SC-MASKS 2 16 * CELLS ERASE
 -1 SC-DISPLAY-BANK ! ;
: SC-CAPTURE { bank -- }
 1 bank SC-REV +!
 0 bank SC-H-SEALED SC-H !
 SD-HEADER bank 0 SC-H 10 CELLS MOVE
 SD-ENTRIES bank 0 0 SC-E 16 12 * CELLS MOVE
 bank 0 0 SC-W 16 4 * CELLS ERASE bank 0 SC-M 16 CELLS ERASE ;
: SC-READ-PLANE { bank index plane -- }
 bank SC-VALID? 0= bank SC-H-SEALED SC-H @ OR IF EXIT THEN
 index 0 bank SD-H-COUNT SC-H @ WITHIN 0= IF EXIT THEN
 plane 0 4 WITHIN 0= IF EXIT THEN
 1 plane LSHIFT { mask }
 bank index SD-E-MASK SC-E @ mask AND 0= IF EXIT THEN
 bank index SC-M @ mask AND IF EXIT THEN
 bank index SD-E-ADDR SC-E @ plane 16 * + VR@
 bank index plane SC-W ! mask bank index SC-M DUP @ ROT OR SWAP ! ;
: SC-READ { bank -- }
 bank SD-H-COUNT SC-H @ 0 ?DO 4 0 DO bank J I SC-READ-PLANE LOOP LOOP ;
: SC-SEAL { bank -- }
 bank SC-VALID? IF -1 bank SC-H-SEALED SC-H ! THEN ;
: SC-MATCH? { bank kind frame line -- flag }
 bank SC-VALID?
 bank SD-H-KIND SC-H @ kind = AND bank SD-H-FRAME SC-H @ frame = AND
 bank SD-H-LINE SC-H @ line = AND ;
: SC-SWAP { bank kind frame line -- flag }
 bank kind frame line SC-MATCH? bank SC-H-SEALED SC-H @ AND
 DUP IF bank SC-DISPLAY-BANK ! THEN ;
: SC-COMPLETE? { bank index -- flag }
 bank index SC-M @ bank index SD-E-MASK SC-E @ AND
 bank index SD-E-MASK SC-E @ = ;
: SC-COLOR { bank index bit -- color }
 bank SD-H-SM SC-H @ 1 = IF
  bank index SD-E-PAIR SC-E @ 2* { pair }
  bank index pair SC-W @ bank index pair 1+ SC-W @ bit SPRITE-DECODE2
 ELSE
  bank index 0 SC-W @ bank index 1 SC-W @
  bank index 2 SC-W @ bank index 3 SC-W @ bit SPRITE-DECODE4
 THEN ;
: SC-DRAW-PART { bank index -- }
 bank index SC-COMPLETE? 0= IF EXIT THEN
 bank SD-H-WIDTH SC-H @ MAX-W MIN { crop-width }
 TIMED-PALETTE @ HV-ENABLED @ AND IF
  crop-width HV-DRAW-WIDTH MIN TO crop-width
 THEN
 16 0 DO
  bank index SD-E-X SC-E @ I + { x }
  x 0 crop-width WITHIN IF
   bank index SD-E-HFLIP SC-E @ IF I ELSE 15 I - THEN { bit }
   bank index bit SC-COLOR { color }
   color IF
    SP-LINE x CELLS + { entry }
    entry @ IF entry @ 512 AND IF 1 SPRITE-EVENT THEN ELSE
     color bank index SD-E-PALETTE SC-E @ 4 LSHIFT OR 256 OR
     bank index SD-E-PRIORITY SC-E @ IF 1024 OR THEN
     bank index SD-E-ZERO SC-E @ IF 512 OR THEN entry !
    THEN
   THEN
  THEN
 LOOP ;
: SC-DRAW { bank -- }
 SP-LINE MAX-W CELLS ERASE 0 SPRITE-COUNT !
 bank SC-VALID? 0= bank SC-H-SEALED SC-H @ 0= OR IF EXIT THEN
 bank SD-H-COUNT SC-H @ SPRITE-COUNT !
 bank SD-H-OVERFLOW SC-H @ IF 2 SPRITE-EVENT THEN
 bank SD-H-COUNT SC-H @ 0 ?DO bank I SC-DRAW-PART LOOP ;
\ Keep descriptor generation reset and invalidate both snapshot banks together.
: SC-VIDEO-RESET SD-RESET SC-RESET ;
' SC-VIDEO-RESET IS SPRITE-DESCRIPTOR-RESET
SC-RESET
