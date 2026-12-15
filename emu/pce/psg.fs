\ HuC6280 PSG: integer /6 oscillator clocks, sampled at 48 kHz.
48000 CONSTANT SAMPLE-RATE
CREATE PSG-REGS 6 8 * CELLS ALLOT CREATE WAVES 6 32 * ALLOT
CREATE WINDEX 6 CELLS ALLOT WINDEX CONSTANT WPOS
CREATE WTIMER 6 CELLS ALLOT CREATE NTIMER 6 CELLS ALLOT
CREATE LFSR 6 CELLS ALLOT CREATE NOUT 6 CELLS ALLOT
VARIABLE CHANNEL VARIABLE BALANCE VARIABLE LFO-FREQ VARIABLE LFO-CONTROL
VARIABLE PSG-PENDING VARIABLE PSG-REMAINDER
VARIABLE SAMPLE-CLOCK VARIABLE SAMPLE-COUNT VARIABLE PCM-SIZE
65536 CONSTANT PCM-CAPACITY CREATE PCM-DATA PCM-CAPACITY ALLOT
DEFER PCM-FULL
: NO-PCM-SINK -4706 THROW ;
' NO-PCM-SINK IS PCM-FULL
\ round(8192 * 10^(-1.5*n/20)); final step is mute.
CREATE ATTENUATION
 8192 , 6893 , 5799 , 4880 , 4106 , 3455 , 2907 , 2446 ,
 2058 , 1731 , 1457 , 1226 , 1031 , 868 , 730 , 614 ,
 517 , 435 , 366 , 308 , 259 , 218 , 183 , 154 ,
 130 , 109 , 92 , 77 , 65 , 55 , 46 , 0 ,
CREATE BALANCE-LEVEL 0 , 3 , 5 , 7 , 9 , 11 , 13 , 15 , 16 , 19 , 21 , 23 , 25 , 27 , 29 , 31 ,
: CH-ADDR ( channel reg -- addr ) SWAP 8 * + CELLS PSG-REGS + ;
: PSG@ CH-ADDR @ ; : PSG! CH-ADDR ! ;
: CH-FIELD ( channel table -- addr ) SWAP CELLS + ;
: WAVE@ ( ch -- n ) DUP 32 * WAVES + SWAP WINDEX CH-FIELD @ + C@ ;
: BASE-PERIOD DUP 2 PSG@ SWAP 3 PSG@ 8 LSHIFT OR DUP 0= IF DROP 4096 THEN ;
: LFO-MODE LFO-CONTROL @ 3 AND ;
: LFO-HELD? LFO-MODE 0<> LFO-CONTROL @ 128 AND 0<> AND ;
: LFO-ACTIVE? LFO-MODE 0<> LFO-CONTROL @ 128 AND 0= AND
 0 4 PSG@ 128 AND 0<> AND 1 4 PSG@ 128 AND 0<> AND ;
: LFO-DIVISOR LFO-FREQ @ DUP 0= IF DROP 256 THEN ;
: LFO-SOURCE-PERIOD 1 BASE-PERIOD LFO-DIVISOR * ;
: PERIOD { ch -- n }
 ch BASE-PERIOD { period }
 LFO-ACTIVE? IF
  ch 0= IF period 1 WAVE@ 16 - LFO-MODE 1- 2* LSHIFT + 4095 AND DUP 0= IF DROP 4096 THEN TO period THEN
  ch 1 = IF period LFO-DIVISOR * TO period THEN
 THEN period ;
: NOISE-PERIOD ( ch -- clocks ) 7 PSG@ 31 AND 31 XOR DUP 0= IF DROP 32 ELSE 64 * THEN ;
: WAVE-ON? { ch -- flag }
 ch 4 PSG@ DUP 128 AND 0<> SWAP 64 AND 0= AND
 ch 4 >= IF ch 7 PSG@ 128 AND 0= AND THEN ;
: ADVANCE-WAVE { ch clocks -- }
 \ WAVE-ON? from one register-row address: needs ON(128) and not DDA(64),
 \ and for channels 4/5 noise(128 of reg 7) off.
 ch 8 * CELLS PSG-REGS + { regs }
 regs 4 CELLS + @ 192 AND 128 <> IF EXIT THEN
 ch 4 >= IF regs 7 CELLS + @ 128 AND IF EXIT THEN THEN
 ch WTIMER CH-FIELD { timer } timer @ { remaining }
 clocks remaining < IF remaining clocks - timer ! EXIT THEN
 clocks remaining - { extra } ch PERIOD { period }
 ch WINDEX CH-FIELD DUP @ extra period / 1+ + 31 AND SWAP !
 period extra period MOD - timer ! ;
: NOISE-STEP { ch -- }
 ch LFSR CH-FIELD { state } state @ { seed }
 seed 1 AND IF 31 ELSE 0 THEN ch NOUT CH-FIELD !
 seed seed 1 RSHIFT XOR seed 11 RSHIFT XOR seed 12 RSHIFT XOR seed 17 RSHIFT XOR 1 AND
 17 LSHIFT seed 1 RSHIFT OR state ! ;
: ADVANCE-NOISE { ch clocks -- }
 ch NTIMER CH-FIELD { timer } timer @ { remaining }
 clocks remaining < IF remaining clocks - timer ! EXIT THEN
 clocks remaining - { extra } ch NOISE-PERIOD { period }
 extra period / 1+ 0 DO ch NOISE-STEP LOOP
 period extra period MOD - timer ! ;
: PSG-RUN { clocks -- }
 clocks 0= IF EXIT THEN
 4 clocks ADVANCE-NOISE 5 clocks ADVANCE-NOISE
 6 2 DO I clocks ADVANCE-WAVE LOOP
 LFO-HELD? IF 0 clocks ADVANCE-WAVE EXIT THEN
 LFO-ACTIVE? 1 WAVE-ON? AND IF
  \ Carrier period stays constant until the next source waveform step.
  BEGIN clocks WHILE
   clocks 1 WTIMER CH-FIELD @ MIN { chunk }
   0 chunk ADVANCE-WAVE 1 chunk ADVANCE-WAVE clocks chunk - TO clocks
  REPEAT
 ELSE 0 clocks ADVANCE-WAVE 1 clocks ADVANCE-WAVE THEN ;
: PSG-SYNC
 PSG-PENDING @ PSG-REMAINDER @ + 6 /MOD SWAP PSG-REMAINDER !
 0 PSG-PENDING ! PSG-RUN ;
: PSG-WRITE { val port -- }
 PSG-SYNC port 15 AND { reg } val 255 AND TO val
 reg 0= IF val 7 AND CHANNEL ! EXIT THEN
 reg 1 = IF val BALANCE ! EXIT THEN
 reg 8 = IF val LFO-FREQ ! EXIT THEN
 reg 9 = IF val LFO-CONTROL ! val 128 AND IF
  0 1 WINDEX CH-FIELD ! LFO-SOURCE-PERIOD 1 WTIMER CH-FIELD ! THEN EXIT THEN
 CHANNEL @ { ch } ch 6 >= IF EXIT THEN
 reg CASE
 2 OF val ch 2 PSG! ENDOF
 3 OF val 15 AND ch 3 PSG! ENDOF
 4 OF
  ch 4 PSG@ { old } val ch 4 PSG!
  val 64 AND old 64 AND val 64 AND 0= AND OR IF 0 ch WINDEX CH-FIELD ! THEN
  old val XOR 128 AND IF ch PERIOD ch WTIMER CH-FIELD ! THEN
 ENDOF
 5 OF val ch 5 PSG! ENDOF
 6 OF
  ch 4 PSG@ 64 AND IF val 31 AND ch 6 PSG! ELSE
   val 31 AND WAVES ch 32 * + ch WINDEX CH-FIELD @ + C!
   ch 4 PSG@ 128 AND 0= IF ch WINDEX CH-FIELD DUP @ 1+ 31 AND SWAP ! THEN
  THEN
 ENDOF
 7 OF ch 4 >= IF val 159 AND ch 7 PSG! THEN ENDOF
 ENDCASE ;
: CHANNEL-SAMPLE { ch -- sample }
 ch 4 PSG@ 128 AND 0= IF 0 EXIT THEN
 ch 4 >= ch 7 PSG@ 128 AND 0<> AND IF ch NOUT CH-FIELD @ ELSE
  ch 4 PSG@ 64 AND IF ch 6 PSG@ ELSE ch WAVE@ THEN
 THEN 16 - ;
: GAIN { ch side -- gain }
 side IF 4 ELSE 0 THEN { shift }
 BALANCE @ shift RSHIFT 15 AND CELLS BALANCE-LEVEL + @ 31 SWAP -
 ch 5 PSG@ shift RSHIFT 15 AND CELLS BALANCE-LEVEL + @ 31 SWAP - +
 31 ch 4 PSG@ 31 AND - + 31 MIN CELLS ATTENUATION + @ ;
\ Cache only derived attenuation indices; both public tables remain live.
VARIABLE PSG-GAIN-CACHE 0 PSG-GAIN-CACHE !
VARIABLE PSG-GAIN-HITS VARIABLE PSG-GAIN-MISSES
CREATE PSG-GAIN-KEYS 6 5 * CELLS ALLOT
: PSG-CACHED-GAINS { ch master-left master-right -- left right }
 ch 5 PSG@ { balance }
 balance 4 RSHIFT 15 AND CELLS BALANCE-LEVEL + @ master-left + { lk }
 balance 15 AND CELLS BALANCE-LEVEL + @ master-right + { rk }
 ch 4 PSG@ 31 AND { volume }
 PSG-GAIN-KEYS ch 5 * CELLS + { key }
 key @ lk = key CELL+ @ rk = AND key 2 CELLS + @ volume = AND IF
  1 PSG-GAIN-HITS +!
 ELSE
  lk key ! rk key CELL+ ! volume key 2 CELLS + !
  93 lk - volume - 31 MIN key 3 CELLS + !
  93 rk - volume - 31 MIN key 4 CELLS + !
  1 PSG-GAIN-MISSES +!
 THEN
 key 3 CELLS + @ CELLS ATTENUATION + @
 key 4 CELLS + @ CELLS ATTENUATION + @ ;
: S16, ( sample -- ) -32768 MAX 32767 MIN
 DUP 255 AND PCM-DATA PCM-SIZE @ + C!
 8 RSHIFT 255 AND PCM-DATA PCM-SIZE @ 1+ + C! 2 PCM-SIZE +! ;
: SAMPLE
 PCM-SIZE @ PCM-CAPACITY 4 - > IF PCM-FULL THEN
 PCM-SIZE @ PCM-CAPACITY 4 - > IF -4706 THROW THEN
 0 { left } 0 { right }
 BALANCE @ DUP 4 RSHIFT 15 AND CELLS BALANCE-LEVEL + @
 SWAP 15 AND CELLS BALANCE-LEVEL + @ { master-left master-right }
 6 0 DO
  \ CHANNEL-SAMPLE and both GAINs from one register-row address.
  I 8 * CELLS PSG-REGS + { regs } regs 4 CELLS + @ { control }
  control 128 AND IF
   I 4 >= regs 7 CELLS + @ 128 AND 0<> AND IF I NOUT CH-FIELD @ ELSE
    control 64 AND IF regs 6 CELLS + @ ELSE I WAVE@ THEN
   THEN 16 -
  ELSE 0 THEN { val }
  val IF
   PSG-GAIN-CACHE @ IF
    I master-left master-right PSG-CACHED-GAINS { lg rg }
    val lg * 32 / left + TO left val rg * 32 / right + TO right
   ELSE
   \ GAIN for both sides with the live tables: (31-master)+(31-channel)+(31-AL).
   control 31 AND { volume } regs 5 CELLS + @ { cb }
   93 master-left - cb 4 RSHIFT 15 AND CELLS BALANCE-LEVEL + @ - volume - 31 MIN
   CELLS ATTENUATION + @ val * 32 / left + TO left
   93 master-right - cb 15 AND CELLS BALANCE-LEVEL + @ - volume - 31 MIN
   CELLS ATTENUATION + @ val * 32 / right + TO right
   THEN
  THEN
 LOOP left S16, right S16, 1 SAMPLE-COUNT +! ;
: AUDIO-TICK { ticks -- }
 \ CPU calls usually stop before the next 48 kHz sample. Bound the product
 \ before multiplying; large batches retain the sample-by-sample slow path.
 ticks 448 U< IF
  SAMPLE-CLOCK @ ticks SAMPLE-RATE * + { clock }
  clock 21477270 < IF
   ticks PSG-PENDING +! clock SAMPLE-CLOCK ! EXIT
  THEN
 THEN
 BEGIN ticks WHILE
  21477270 SAMPLE-CLOCK @ - SAMPLE-RATE 1- + SAMPLE-RATE / { until-sample }
  ticks until-sample >= IF
   until-sample PSG-PENDING +!
   SAMPLE-CLOCK @ until-sample SAMPLE-RATE * + 21477270 - SAMPLE-CLOCK !
   PSG-SYNC SAMPLE ticks until-sample - TO ticks
  ELSE ticks PSG-PENDING +! ticks SAMPLE-RATE * SAMPLE-CLOCK +! 0 TO ticks THEN
 REPEAT ;
: PSG-RESET
 0 PSG-GAIN-HITS ! 0 PSG-GAIN-MISSES !
 6 0 DO -1 PSG-GAIN-KEYS I 5 * 2 + CELLS + ! LOOP
 PSG-REGS 48 CELLS ERASE WAVES 192 ERASE WINDEX 6 CELLS ERASE WTIMER 6 CELLS ERASE
 NOUT 6 CELLS ERASE 6 0 DO 1 LFSR I CELLS + ! 1 NTIMER I CELLS + ! LOOP
 0 CHANNEL ! 0 BALANCE ! 0 LFO-FREQ ! 0 LFO-CONTROL !
 0 PSG-PENDING ! 0 PSG-REMAINDER ! 0 SAMPLE-CLOCK ! 0 SAMPLE-COUNT ! 0 PCM-SIZE !
 ['] NO-PCM-SINK IS PCM-FULL ;
