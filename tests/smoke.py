#!/usr/bin/env python3
"""CLI, cartridge loader and original ROM end-to-end checks (standard library only)."""
from pathlib import Path
import hashlib
import os
import struct
import subprocess
import sys
import tempfile
import wave
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from demo import make_demo
from raster_demo import make_raster_demo
from sprite_demo import make_sprite_demo
from audio_demo import make_audio_demo, MODES
SIGMA=os.environ.get('SIGMA','sigma')
checks=0

def check(flag,message):
    global checks
    checks+=1
    if not flag: raise AssertionError(message)
def run(args,good=True):
    r=subprocess.run([SIGMA,'emu/pce/play.fs',*map(str,args)],cwd=ROOT,capture_output=True,text=True,timeout=30)
    check((r.returncode==0)==good,(args,r.stdout,r.stderr))
    return r

def capture(folder,rom,tag):
    ppm=folder/(tag+'.ppm'); wav=folder/(tag+'.wav')
    r=run(['--headless','--frames','5','--ppm',ppm,'--wav',wav,rom])
    check('Frames: 5' in r.stdout,'frame limit')
    raw=ppm.read_bytes(); magic,size,maxval,pixels=raw.split(b'\n',3)
    check((magic,size,maxval)==(b'P6',b'256 240',b'255'),'PPM header')
    check(len(pixels)==256*240*3,'PPM size')
    colors=set(zip(*[iter(pixels)]*3))
    check(len(colors)>=8,'rendered tile palettes')
    # A red frame and white interior belong to the SATB sprite, at x112..127, y96..111.
    def pixel(x,y): return tuple(pixels[(y*256+x)*3:(y*256+x)*3+3])
    check(pixel(112,96)==(255,0,0),'sprite border')
    check(pixel(113,97)==(255,255,255),'sprite interior')
    with wave.open(str(wav),'rb') as f:
        check((f.getnchannels(),f.getsampwidth(),f.getframerate())==(2,2,48000),'WAV format')
        check(f.getnframes()==3996,'sample clock')
        raw_pcm=f.readframes(f.getnframes())
        samples=struct.unpack('<'+'h'*(len(raw_pcm)//2),raw_pcm)
        check(min(samples)<0<max(samples),'audible waveform')
        check(samples[::2]==samples[1::2],'centered stereo balance')
    return hashlib.sha256(pixels).hexdigest(),hashlib.sha256(raw_pcm).hexdigest()

with tempfile.TemporaryDirectory(prefix='pce-smoke-') as directory:
    d=Path(directory); rom=d/'original demo.pce'; rom.write_bytes(make_demo())
    a=capture(d,rom,'first'); b=capture(d,rom,'again'); check(a==b,'deterministic replay')
    headed=d/'header.pce'; headed.write_bytes(bytes(512)+rom.read_bytes())
    check(capture(d,headed,'header')==a,'512-byte copier header')
    non_power=d/'three-banks.pce'; non_power.write_bytes(rom.read_bytes()*3)
    check(capture(d,non_power,'three-banks')==a,'non-power-of-two HuCard loads and runs')
    for count in [0,1,8191,8193,24577,1048576+8192]:
        bad=d/'bad.pce'; bad.write_bytes(bytes(count)); run(['--headless','--frames','1',bad],False)
    run(['--headless',d/'missing.pce'],False)
    for args in [[],['--wat'],['--frames'],['--frames','0',rom],['--frames','-1',rom],
                 ['--frames','abc',rom],['--scale','7',rom],['--ppm'],[rom,rom]]: run(args,False)
    check('Usage:' in run(['--help']).stdout,'help')
    check('Frames: 60' in run(['--headless',rom]).stdout,'headless default limit')
    run(['--headless','--frames','1','--wav',d/'missing-dir'/'out.wav',rom],False)
    run(['--headless','--frames','1','--ppm',d/'missing-dir'/'out.ppm',rom],False)
    # The library keeps ROM protection, RAM aliases, and the input protocol in Forth.
    script=d/'input.fs'
    script.write_text('''INCLUDE emu/pce/pce.fs ALSO PCE
S" '''+str(rom)+'''" LOAD-ROM RESET
: FRAMES 5 0 DO RUN-FRAME 0 PCM-SIZE ! LOOP ;
FRAMES 32 BUTTONS ! FRAMES
RAM 1+ C@ 144 <= IF -4799 THROW THEN
: STACK-CHECK DEPTH 0<> IF -4799 THROW THEN ; STACK-CHECK
BYE
'''.replace('RAM 1+ C@ 144 <= IF -4799 THROW THEN',': MOVED? RAM 1+ C@ 144 <= IF -4799 THROW THEN ; MOVED?'))
    r=subprocess.run([SIGMA,str(script)],cwd=ROOT,capture_output=True,text=True,timeout=30)
    check(r.returncode==0,('ROM responds to Right input',r.stdout,r.stderr))
    raster=d/'raster.pce'; raster.write_bytes(make_raster_demo())
    raster_ppm=d/'raster.ppm'
    run(['--headless','--frames','3','--ppm',raster_ppm,raster])
    magic,size,maxval,pixels=raster_ppm.read_bytes().split(b'\n',3)
    check((magic,size,maxval)==(b'P6',b'64 32',b'255'),'raster ROM geometry')
    red=bytes([255,0,0]); green=bytes([0,255,0]); blue=bytes([0,0,255])
    # IRQ at the end of row 15 writes BYR in row 16 at phase 63..84,
    # after the provisional Y latch at phase 56. Rows 17..23 use BG rows 1..7.
    reference=b''.join(color*64 for color in [red]*8+[green]*8+[blue]+[red]*7+[green]*8)
    check(pixels==reference,'IRQ1/RTI scroll split matches every reference pixel')
    raster_hash=hashlib.sha256(pixels).hexdigest()
    for wide in [False,True]:
        sprite_rom=d/('sprite32.pce' if wide else 'sprite16.pce')
        sprite_rom.write_bytes(make_sprite_demo(wide)); sprite_ppm=sprite_rom.with_suffix('.ppm')
        run(['--headless','--frames','3','--ppm',sprite_ppm,sprite_rom])
        magic,size,maxval,pixels=sprite_ppm.read_bytes().split(b'\n',3)
        check((magic,size,maxval)==(b'P6',b'256 240',b'255'),'sprite matrix geometry')
        expected=bytearray(256*240*3)
        # Manual base-tile alignment for 16/32/64 heights at raw tile number $107.
        bases=[6,4,0] if wide else [7,5,1]
        for row,height in enumerate([16,32,64]):
            for flip in range(4):
                width=32 if wide else 16
                for y in range(height):
                    for x in range(width):
                        sx=width-1-x if flip&1 else x; sy=height-1-y if flip&2 else y
                        tile=bases[row]+2*(sy//16)+sx//16
                        color=(tile+1+2*((sy%16)//4)+(sx%16)//4)%16
                        if color:
                            rgb=bytes([(color&7)*255//7,((color>>1)&7)*255//7,((color*3)&7)*255//7])
                            at=((16+row*72+y)*256+8+flip*64+x)*3; expected[at:at+3]=rgb
        check(pixels==expected,'all sprite matrix pixels match independent reference')
        print('sprite'+str(32 if wide else 16)+' image sha256:',hashlib.sha256(pixels).hexdigest())
    stream=d/'stream.wav'; stream_script=d/'stream.fs'
    stream_script.write_text('''TRUE CONSTANT NO-PLAY-START
INCLUDE emu/pce/play.fs ALSO PCE
S" '''+str(stream)+'''" DUP WAV-LEN ! WAV-NAME SWAP MOVE
OPEN-WAVE PSG-RESET ' SEND-SOUND IS PCM-FULL
255 1 PSG-WRITE 255 5 PSG-WRITE 223 4 PSG-WRITE 31 6 PSG-WRITE
21477270 AUDIO-TICK SEND-SOUND CLOSE-WAVE
: VERIFIED PCM-SIZE @ 0<> WAV-BYTES @ 192000 <> OR SAMPLE-COUNT @ 48000 <> OR IF -4799 THROW THEN ;
VERIFIED BYE
''')
    r=subprocess.run([SIGMA,str(stream_script)],cwd=ROOT,capture_output=True,text=True,timeout=30)
    check(r.returncode==0,('streaming PCM drain',r.stdout,r.stderr))
    with wave.open(str(stream),'rb') as f:
        check(f.getnframes()==48000,'full second WAV retains all sample frames')
        check(f.readframes(48000)==struct.pack('<hh',3840,3840)*48000,'PCM drains preserve every sample in order')
    restart_script=d/'restart.fs'
    restart_wavs=[d/f'restart-{i}.wav' for i in range(3)]
    restart_rom=d/'restart.pce'; restart_rom.write_bytes(make_demo())
    restart_script.write_text('''TRUE CONSTANT NO-PLAY-START
INCLUDE emu/pce/play.fs ALSO PCE
: ASSERT ( flag -- ) 0= IF -4799 THROW THEN ;
: CLEAN AUDIO-HANDLE @ WAV-FD @ OR OPENED @ OR 0= ASSERT ;
S" '''+str(restart_rom)+'''" DUP ROM-LEN ! ROM-NAME SWAP MOVE
-1 HEADLESS ! 2 LIMIT !
S" '''+str(restart_wavs[0])+'''" DUP WAV-LEN ! WAV-NAME SWAP MOVE
PCE-PLAY CLEAN FRAME# @ 2 = ASSERT
-1 STOPPED !
S" '''+str(restart_wavs[1])+'''" DUP WAV-LEN ! WAV-NAME SWAP MOVE
PCE-PLAY CLEAN FRAME# @ 2 = ASSERT STOPPED @ 0= ASSERT
S" '''+str(d/'missing'/'screen.ppm')+'''" DUP PPM-LEN ! PPM-NAME SWAP MOVE
S" '''+str(restart_wavs[2])+'''" DUP WAV-LEN ! WAV-NAME SWAP MOVE
' PCE-PLAY CATCH 0<> ASSERT CLEAN
0 PPM-LEN !
S" '''+str(d/'missing'/'sound.wav')+'''" DUP WAV-LEN ! WAV-NAME SWAP MOVE
' PCE-PLAY CATCH 0<> ASSERT CLEAN
0 WAV-LEN ! PCE-PLAY CLEAN
1 AUDIO-HANDLE ! ' PCE-PLAY CATCH -4707 = ASSERT 0 AUDIO-HANDLE !
DEPTH 0= ASSERT BYE
''')
    r=subprocess.run([SIGMA,str(restart_script)],cwd=ROOT,capture_output=True,text=True,timeout=30)
    check(r.returncode==0,('session restart and failure cleanup',r.stdout,r.stderr))
    recordings=[p.read_bytes() for p in restart_wavs]
    check(recordings[0]==recordings[1]==recordings[2],'restart WAV header and samples reset; error finalizes WAV')
    with wave.open(str(restart_wavs[1]),'rb') as f:
        check(f.getnframes()>0 and f.getnframes()*4+44==len(recordings[1]),'restarted WAV data length matches header')
    for mode in MODES:
        audio_rom=d/('audio-'+mode+'.pce'); audio_rom.write_bytes(make_audio_demo(mode))
        audio_wav=audio_rom.with_suffix('.wav')
        run(['--headless','--frames','20','--wav',audio_wav,audio_rom])
        with wave.open(str(audio_wav),'rb') as f:
            check((f.getnchannels(),f.getsampwidth(),f.getframerate())==(2,2,48000),'audio ROM PCM format')
            samples=struct.unpack('<'+'h'*(f.getnframes()*2),f.readframes(f.getnframes()))
        left=samples[::2]; right=samples[1::2]
        check(min(left)<0<max(left) and min(right)<0<max(right),'audio ROM generates bipolar stereo')
        check(max(map(abs,samples))<32767,'audio ROM is not clipped')
        check((left!=right)==(mode in ['wave','noise']),'audio ROM channel balance')
        if mode=='dda':
            sound=left[4096:]; crossings=sum(a<=0<b for a,b in zip(sound,sound[1:]))
            frequency=crossings*48000/len(sound)
            check(210<frequency<225,'timer IRQ drives DDA near 218 Hz')
            print('timer DDA frequency:',round(frequency,2),'Hz')
    print('raster image sha256:',raster_hash)
    print('image sha256:',a[0]); print('PCM sha256:',a[1])
print(f'{checks} integration checks, 0 failures')
