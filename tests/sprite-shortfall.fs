\ Selected complete-part-only policy; no invented shortage IRQ or odd-blank pixels.
: SFH-SAT! { y x pattern attr sprite -- }
 y SATB sprite 4 * CELLS + ! x SATB sprite 4 * 1+ CELLS + !
 pattern SATB sprite 4 * 2 + CELLS + ! attr SATB sprite 4 * 3 + CELLS + ! ;
: SFH-WORD CASE 0 OF $1111 ENDOF 1 OF $2222 ENDOF 2 OF $4444 ENDOF 3 OF $8888 ENDOF 0 SWAP ENDCASE ;
: SFH-COLOR { sm pair x -- color }
 15 x - { bit }
 sm 1 = IF
  pair 2* SFH-WORD bit RSHIFT 1 AND
  pair 2* 1+ SFH-WORD bit RSHIFT 1 AND 2* +
 ELSE
  0 { color } 4 0 DO I SFH-WORD bit RSHIFT 1 AND I LSHIFT color + TO color LOOP color
 THEN ;
: SFH-SCENE { sm pair -- }
 VIDEO-RESET 66 5 REG! 16 WIDTH ! sm 4 * 9 REG!
 64 32 pair 128 0 SFH-SAT!
 4 0 DO I SFH-WORD I 16 * VR! LOOP
 0 SD-RAW 0 SC-CAPTURE ;
: SFH-MASK { sm pair divisor budget mask shift -- }
 sm pair SFH-SCENE
 0 shift shift budget + divisor SF-START shift budget + SF-ADVANCE
 0 0 SC-M @ mask S" independent short-window plane mask" CHECK
 0 SC-H-SEALED SC-H @ -1 EQ SF-RUNNING @ 0 EQ
 sm 1 = IF 3 pair 2* LSHIFT ELSE 15 THEN { needed }
 0 0 SD-E-MASK SC-E @ needed EQ
 0 0 SC-COMPLETE? mask needed = EQ
 SF-DONE @ mask needed = 1 AND EQ
 4 0 DO
  0 0 I SC-W @ mask 1 I LSHIFT AND IF I SFH-WORD ELSE 0 THEN
  S" partial cache retains only fetched plane words" CHECK
 LOOP
 VSTATUS @ 0 EQ VIRQ @ 0 EQ 0 SC-DRAW
 SPRITE-COUNT @ 1 S" selected count is independent of fetched completion" CHECK
 512 0 DO
  0 { expected }
  I 16 < mask needed = AND IF sm pair I SFH-COLOR DUP IF 1792 OR THEN TO expected THEN
  SP-LINE I CELLS + @ expected S" complete-part-only independent pixels" CHECK
 LOOP
 VSTATUS @ 0 S" missing planes do not introduce shortage OR" CHECK VIRQ @ 0 EQ
 64 5 REG! 0 SC-DRAW 66 5 REG! VIRQ-UPDATE VSTATUS @ 0 EQ VIRQ @ 0 EQ ;
: TEST-SFH-MASKS
 0 0 4 3 0 0 SFH-MASK 0 0 4 4 1 0 SFH-MASK
 0 0 4 8 3 0 SFH-MASK 0 0 4 12 7 0 SFH-MASK 0 0 4 16 15 0 SFH-MASK
 0 0 4 3 0 32 SFH-MASK 0 0 4 4 1 32 SFH-MASK
 0 0 4 8 3 32 SFH-MASK 0 0 4 12 7 32 SFH-MASK 0 0 4 16 15 32 SFH-MASK
 2 0 DO
  1 I 4 7 0 0 SFH-MASK 1 I 4 8 1 I 2* LSHIFT 0 SFH-MASK
  1 I 4 15 1 I 2* LSHIFT 0 SFH-MASK 1 I 4 16 3 I 2* LSHIFT 0 SFH-MASK
  1 I 4 7 0 32 SFH-MASK 1 I 4 8 1 I 2* LSHIFT 32 SFH-MASK
  1 I 4 15 1 I 2* LSHIFT 32 SFH-MASK 1 I 4 16 3 I 2* LSHIFT 32 SFH-MASK
 LOOP
 2 0 2 3 0 0 SFH-MASK 2 0 2 4 1 0 SFH-MASK
 2 0 2 12 7 0 SFH-MASK 2 0 2 16 15 0 SFH-MASK
 2 0 2 3 0 16 SFH-MASK 2 0 2 4 1 16 SFH-MASK
 2 0 2 12 7 16 SFH-MASK 2 0 2 16 15 16 SFH-MASK
 3 0 2 7 0 0 SFH-MASK 3 0 2 8 1 0 SFH-MASK
 3 0 2 24 7 0 SFH-MASK 3 0 2 32 15 0 SFH-MASK
 3 0 2 7 0 16 SFH-MASK 3 0 2 8 1 16 SFH-MASK
 3 0 2 24 7 16 SFH-MASK 3 0 2 32 15 16 SFH-MASK ;
: TEST-SFH-ZERO-PARTIAL
 0 0 SFH-SCENE 0 0 VR! $FFFF 16 VR! 0 32 VR! 0 48 VR!
 0 0 12 4 SF-START 12 SF-ADVANCE
 0 0 SC-M @ 7 EQ 0 0 0 SC-W @ 0 EQ 0 0 1 SC-W @ $FFFF EQ
 $AAAA 0 VR! $BBBB 16 VR! $CCCC 32 VR! $FFFF 48 VR!
 0 SC-READ 0 0 SC-M @ 7 EQ 0 0 0 SC-W @ 0 EQ
 0 0 1 SC-W @ $FFFF EQ 0 0 2 SC-W @ 0 EQ 0 0 3 SC-W @ 0 EQ
 0 SC-DRAW 512 0 DO SP-LINE I CELLS + @ 0 EQ LOOP VRAM-OPEN @ 0 EQ
 0 0 SFH-SCENE 0 0 VR! $FFFF 16 VR! 0 32 VR! 0 48 VR!
 0 0 16 4 SF-START 16 SF-ADVANCE
 0 0 SC-M @ 15 S" fetched zero word still permits completion" CHECK
 0 0 SC-COMPLETE? -1 EQ 0 0 0 SC-W @ 0 EQ
 0 0 VR! 0 16 VR! 0 SC-READ 0 SC-DRAW
 16 0 DO SP-LINE I CELLS + @ 1794 S" zero plane plus cached plane1 decodes color2" CHECK LOOP ;
: SFH-WIDE-SCENE { flip -- }
 VIDEO-RESET 66 5 REG! 32 WIDTH !
 64 32 2 384 flip 2048 * OR 0 SFH-SAT!
 $FFFF 0 VR! $FFFF 80 VR! 0 SD-RAW 0 SC-CAPTURE ;
: SFH-WIDE { budget mask0 mask1 flip shift -- }
 flip SFH-WIDE-SCENE
 SD-H-COUNT SD-H @ 2 EQ SD-H-OVERFLOW SD-H @ 0 EQ
 0 shift shift budget + 4 SF-START shift budget + SF-ADVANCE
 0 0 SC-M @ mask0 EQ 0 1 SC-M @ mask1 EQ
 0 SC-DRAW VSTATUS @ 0 EQ VIRQ @ 0 EQ SPRITE-COUNT @ 2 EQ
 32 0 DO
  I 16 < IF mask0 ELSE mask1 THEN 15 = IF
   I 16 < flip 0= = IF 1 ELSE 2 THEN 1792 OR
  ELSE 0 THEN
  SP-LINE I CELLS + @ SWAP S" wide missing second part is distinct from evaluation overflow" CHECK
 LOOP ;
: TEST-SFH-WIDE
 2 0 DO
  16 15 0 I 0 SFH-WIDE 20 15 1 I 0 SFH-WIDE 32 15 15 I 0 SFH-WIDE
  16 15 0 I 32 SFH-WIDE 20 15 1 I 32 SFH-WIDE 32 15 15 I 32 SFH-WIDE
 LOOP ;
: SFH-EVALUATION { flip enabled -- }
 VIDEO-RESET enabled IF 66 ELSE 64 THEN 5 REG! 32 WIDTH !
 15 0 DO 64 900 0 128 I SFH-SAT! LOOP
 64 32 2 384 flip 2048 * OR 15 SFH-SAT!
 $FFFF 0 VR! $FFFF 80 VR!
 0 SD-RAW SD-H-COUNT SD-H @ 16 EQ SD-H-OVERFLOW SD-H @ -1 EQ
 0 SC-CAPTURE 0 0 256 4 SF-START 256 SF-ADVANCE
 VSTATUS @ 0 S" evaluation descriptor and fetch do not directly raise IRQ" CHECK
 16 0 DO 0 I SC-M @ 15 EQ LOOP
 0 SC-DRAW SPRITE-COUNT @ 16 EQ
 VSTATUS @ enabled IF 2 ELSE 0 THEN EQ VIRQ @ enabled 0<> EQ
 32 0 DO I 16 < IF flip IF 1282 ELSE 1281 THEN ELSE 0 THEN
  SP-LINE I CELLS + @ SWAP S" fifteenth narrow plus wide keeps selected screen-left half" CHECK LOOP
 enabled IF
  64 5 REG! VIRQ-UPDATE VIRQ @ -1 S" latched OR IRQ survives disabling CR" CHECK
 ELSE
  66 5 REG! VIRQ-UPDATE VSTATUS @ 0 S" enabling OR does not replay disabled event" CHECK
  VIRQ @ 0 EQ 0 SC-DRAW VSTATUS @ 2 EQ VIRQ @ -1 EQ
 THEN
 0 VDC@ 2 S" status read acknowledges evaluation OR" CHECK VSTATUS @ 0 EQ VIRQ @ 0 EQ
 66 5 REG! VIRQ-UPDATE VSTATUS @ 0 EQ VIRQ @ 0 EQ SF-READS @ 64 EQ ;
: TEST-SPRITE-SHORTFALL
 ST-ENABLED @ 0 S" optional timed producer remains default OFF" CHECK
 TEST-SFH-MASKS TEST-SFH-ZERO-PARTIAL TEST-SFH-WIDE
 0 0 SFH-EVALUATION 0 1 SFH-EVALUATION 1 0 SFH-EVALUATION 1 1 SFH-EVALUATION
 VIDEO-RESET ;
