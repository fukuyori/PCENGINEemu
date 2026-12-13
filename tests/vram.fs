\ Port semantics and installed-VRAM boundaries; no timing assumptions about slots.
: TEST-VRAM-PORTS
 VIDEO-RESET
 $1234 10 VR! $5678 11 VR! 10 1 VD! CPU-WAIT-ALL 1 REG@ 11 EQ
 5 0 VDC! 2 VDC@ $34 EQ 3 VDC@ $12 EQ
 1 REG@ 11 S" high-byte reads increment MARR only with register two selected" CHECK
 2 0 VDC! 3 VDC@ $12 EQ CPU-WAIT-ALL 1 REG@ 12 EQ 2 VDC@ $78 EQ
 1 VDC@ 0 S" unused VDC port reads zero" CHECK
 20 0 VD! 2 0 VDC! $34 2 VDC!
 5 0 VDC! $AA 2 VDC! 2 0 VDC! $12 3 VDC! CPU-WAIT-ALL
 20 VR@ $1234 S" VWR low-byte latch survives other register writes" CHECK
 0 REG@ 21 EQ ;
: TEST-VRAM-BOUNDS
 VIDEO-RESET $1111 0 VR! $ABCD 16 VR!
 $8000 0 VD! $DEAD 2 VD! CPU-WAIT-ALL 0 VR@ $1111 S" CPU write above installed VRAM is ignored" CHECK
 0 REG@ $8001 S" ignored write still advances MAWR" CHECK
 $FFFF 0 VD! $EEEE 2 VD! $2222 2 VD! CPU-WAIT-ALL
 0 VR@ $2222 S" MAWR wraps at sixteen bits rather than installed capacity" CHECK
 0 REG@ 1 EQ
 16 VR@ $ABCD EQ $8000 VR@ $ABCD S" unmapped VRAM read uses provisional open-bus latch" CHECK
 $5678 100 VR! 100 16 VD! $8000 17 VD! 0 18 VD! FINISH-VRAM-DMA
 0 VR@ $2222 S" DMA destination above installed VRAM does not alias zero" CHECK
 17 REG@ $8001 EQ 18 REG@ $FFFF EQ
 100 VR@ DROP $8000 16 VD! 200 17 VD! 0 18 VD! FINISH-VRAM-DMA
 200 VR@ $5678 S" DMA reads beyond installed VRAM do not mirror its start" CHECK
 $4321 $7FFF VR! $7FFF 0 VD! $1234 2 VD! $FFFF 2 VD! CPU-WAIT-ALL
 $7FFF VR@ $1234 EQ 0 VR@ $2222 EQ 0 REG@ $8001 EQ ;
