\ Register-level regressions use the public PSG interface and fixed expected data.
: RAMP-WAVE 32 0 DO I 6 PSG-WRITE LOOP ;
: CONSTANT-WAVE ( value -- ) 32 0 DO DUP 6 PSG-WRITE LOOP DROP ;
: NOISE-ONE
 PSG-RESET 4 0 PSG-WRITE $9F 7 PSG-WRITE $9F 4 PSG-WRITE SAMPLE ;
: TEST-PSG-REGISTERS
 PSG-RESET RAMP-WAVE 128 2 PSG-WRITE $9F 4 PSG-WRITE
 1200 AUDIO-TICK
 WINDEX @ 1 S" playback advances the shared wave address" CHECK
 31 6 PSG-WRITE WAVES 1+ C@ 31 S" writes during playback update the current sample" CHECK
 WINDEX @ 1 S" live wave write does not advance its address" CHECK
 0 4 PSG-WRITE 7 6 PSG-WRITE
 WAVES 1+ C@ 7 S" stopped writes continue at the playback address" CHECK
 WPOS @ 2 S" stopped write increments the shared address" CHECK
 WINDEX @ 2 S" playback and write counters are the same counter" CHECK
 PSG-RESET $40 4 PSG-WRITE 5 6 PSG-WRITE
 0 4 PSG-WRITE 3 6 PSG-WRITE $DF 4 PSG-WRITE
 0 CHANNEL-SAMPLE -11 S" wave writes preserve the separate DDA latch" CHECK
 PSG-RESET 16 CONSTANT-WAVE $9F 4 PSG-WRITE
 1 0 PSG-WRITE 31 CONSTANT-WAVE $9F 4 PSG-WRITE 1 9 PSG-WRITE
 1 CHANNEL-SAMPLE 15 S" LFO source remains audible" CHECK
 PSG-RESET $9F 7 PSG-WRITE 0 7 PSG@ 0 S" channels zero to three have no noise register" CHECK
 ['] NOISE-ONE CATCH 0 S" noise generation does not underflow the stack" CHECK
 PSG-RESET $FF 1 PSG-WRITE $0F 5 PSG-WRITE $DF 4 PSG-WRITE
 0 1 GAIN 0 S" zero side balance is silent" CHECK
 PSG-RESET PCM-CAPACITY PCM-SIZE !
 ['] SAMPLE CATCH -4706 S" a full PCM buffer cannot silently discard audio" CHECK
 PSG-RESET ;
: TEST-PSG-CLOCKS
 PSG-RESET 0 2 PSG-WRITE 0 3 PSG-WRITE 0 PERIOD 4096 EQ
 RAMP-WAVE 2 2 PSG-WRITE $9F 4 PSG-WRITE
 11 AUDIO-TICK PSG-SYNC WINDEX @ 0 EQ PSG-REMAINDER @ 5 EQ
 1 AUDIO-TICK PSG-SYNC WINDEX @ 1 EQ PSG-REMAINDER @ 0 EQ
 1 2 PSG-WRITE 6 AUDIO-TICK PSG-SYNC WINDEX @ 1 S" frequency write preserves current timer remainder" CHECK
 6 AUDIO-TICK PSG-SYNC WINDEX @ 2 EQ
 6 AUDIO-TICK PSG-SYNC WINDEX @ 3 EQ
 0 4 PSG-WRITE 600 AUDIO-TICK PSG-SYNC WINDEX @ 3 S" stopped waveform timer does not advance" CHECK
 0 2 PSG-WRITE 0 3 PSG-WRITE 0 PERIOD 4096 EQ
 PSG-RESET 4 NOISE-PERIOD 1984 EQ
 4 0 PSG-WRITE 31 7 PSG-WRITE 4 NOISE-PERIOD 32 EQ
 6 AUDIO-TICK PSG-SYNC LFSR 4 CELLS + @ $20000 EQ NOUT 4 CELLS + @ 31 EQ
 192 AUDIO-TICK PSG-SYNC LFSR 4 CELLS + @ $30000 S" noise feedback includes bit seventeen" CHECK
 NOUT 4 CELLS + @ 0 EQ
 $9F 4 PSG-WRITE LFSR 4 CELLS + @ $30000 S" key-on does not reseed noise" CHECK
 0 4 PSG-WRITE 192 AUDIO-TICK PSG-SYNC
 LFSR 4 CELLS + @ $38000 S" noise keeps running when channel is disabled" CHECK
 PSG-RESET ;
: TEST-PSG-LFO
 PSG-RESET 16 2 PSG-WRITE RAMP-WAVE $9F 4 PSG-WRITE
 1 0 PSG-WRITE 0 CONSTANT-WAVE $80 4 PSG-WRITE
 1 9 PSG-WRITE 0 PERIOD 4096 S" LFO zero result uses 4096 clocks" CHECK
 1 PERIOD 1048576 S" zero LFO frequency means divider 256" CHECK
 2 9 PSG-WRITE 0 PERIOD 4048 S" LFO mode two uses fourfold signed offset" CHECK
 3 9 PSG-WRITE 0 PERIOD 3856 S" LFO mode three uses sixteenfold signed offset" CHECK
 $83 9 PSG-WRITE 0 PERIOD 16 S" LFO trigger suppresses modulation" CHECK
 1000 PSG-RUN WINDEX CELL+ @ 0 S" LFO trigger holds source waveform at zero" CHECK
 1 CHANNEL-SAMPLE -16 S" held LFO source remains audible" CHECK
 1 9 PSG-WRITE 0 PERIOD 4096 EQ
 1 0 PSG-WRITE 0 4 PSG-WRITE 0 PERIOD 16 S" disabled source cannot modulate carrier" CHECK
 PSG-RESET 4 0 PSG-WRITE 31 7 PSG-WRITE
 4194241 PSG-RUN LFSR 4 CELLS + @ 1 S" eighteen-bit noise polynomial repeats after 131071 shifts" CHECK
 4 NTIMER CH-FIELD @ 32 EQ PSG-RESET ;
: NON-DRAINING-SINK ;
: TEST-PSG-BUFFER
 PSG-RESET PCM-CAPACITY PCM-SIZE ! ['] NON-DRAINING-SINK IS PCM-FULL
 ['] SAMPLE CATCH -4706 S" non-consuming PCM hook cannot overrun the buffer" CHECK
 PCM-SIZE @ PCM-CAPACITY EQ SAMPLE-COUNT @ 0 S" failed PCM append does not count a lost sample" CHECK
 PSG-RESET ;
