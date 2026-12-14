\ Compile-time peripheral body; requires a local named ticks.
\ Not a standalone module. Shared without adding a scalar runtime call.
 HV-ENSURE ticks TIMER-TICK ticks AUDIO-TICK
 LINE-CLOCK @ ticks + DUP 1365 < IF ticks LINE-CLOCK @ CPU-VRAM-BUS-TICK ELSE DROP
  LINE-CLOCK @ { phase }
  BEGIN ticks WHILE
   1365 phase - ticks MIN { chunk } chunk phase CPU-VRAM-BUS-TICK
   phase chunk + TO phase
   phase 1365 = IF VIDEO-LINE 0 TO phase THEN
   ticks chunk - TO ticks
  REPEAT phase
 THEN
 DUP SCROLL-THROUGH LINE-CLOCK !
