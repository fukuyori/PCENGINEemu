\ Independent bit-position/color fixtures for the pure word decoders.
CREATE SD-BITS 1 , 2 , 4 , 8 , 16 , 32 , 64 , 128 ,
 256 , 512 , 1024 , 2048 , 4096 , 8192 , 16384 , 32768 ,
CREATE SD-COLORS 1 , 2 , 4 , 8 ,
CREATE SD-PLANES 4 CELLS ALLOT
: SD4 ( bit -- color ) >R
 SD-PLANES @ SD-PLANES CELL+ @ SD-PLANES 2 CELLS + @ SD-PLANES 3 CELLS + @
 R> SPRITE-DECODE4 ;
: SD2 ( bit -- color ) >R SD-PLANES @ SD-PLANES CELL+ @ R> SPRITE-DECODE2 ;
: TEST-SPRITE-DECODE
 4 0 DO 16 0 DO
  SD-PLANES 4 CELLS ERASE SD-BITS I CELLS + @ SD-PLANES J CELLS + !
  16 0 DO I SD4 I J = IF SD-COLORS K CELLS + @ ELSE 0 THEN
   S" one plane bit appears at exactly its own column/color" CHECK
  LOOP
 LOOP LOOP
 2 0 DO 16 0 DO
  SD-PLANES 4 CELLS ERASE SD-BITS I CELLS + @ SD-PLANES J CELLS + !
  16 0 DO I SD2 I J = IF SD-COLORS K CELLS + @ ELSE 0 THEN
   S" two-plane bit appears at exactly its own column/color" CHECK
  LOOP
 LOOP LOOP
 16 0 DO
  4 0 DO J SD-COLORS I CELLS + @ AND IF $FFFF ELSE 0 THEN SD-PLANES I CELLS + ! LOOP
  16 0 DO I SD4 J S" all four-plane colors at every column" CHECK LOOP
 LOOP
 4 0 DO
  2 0 DO J SD-COLORS I CELLS + @ AND IF $FFFF ELSE 0 THEN SD-PLANES I CELLS + ! LOOP
  16 0 DO I SD2 J S" all two-plane colors at every column" CHECK LOOP
 LOOP
 $BEEF $123 VR! $5A5A VRAM-OPEN !
 $FFFF 0 0 0 15 SPRITE-DECODE4 1 EQ
 0 $FFFF 0 SPRITE-DECODE2 2 EQ
 VRAM-OPEN @ $5A5A S" pure decode does not touch the VRAM bus" CHECK
 VRAM $123 CELLS + @ $BEEF S" pure decode does not mutate source memory" CHECK
 DEPTH 0 EQ RESET ;
