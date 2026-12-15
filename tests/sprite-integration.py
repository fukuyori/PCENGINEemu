#!/usr/bin/env python3
"""Compare shared sprite-bus execution with the current strict scalar engine."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('event_batching',ROOT/'tests/event-batching.py')
eb=importlib.util.module_from_spec(spec);spec.loader.exec_module(eb)
from sprite_fetch_demo import make_sprite_fetch_demo, CASES as ROM_CASES
rom_spec=importlib.util.spec_from_file_location('sprite_rom_fixture',ROOT/'tests/sprite-fetch-rom.py')
rom_fixture=importlib.util.module_from_spec(rom_spec);rom_spec.loader.exec_module(rom_fixture)
EXTRA_ARRAYS=[('ROM',8192),('OPEN-BUS',8192),('SD-HEADER',80),('SD-ENTRIES',1536),
              ('SC-HEADERS',176),('SC-ENTRIES',3072),('SC-WORDS',1024),('SC-MASKS',256),
              ('SC-REVISIONS',16),('ST-READY',16),('ST-SETTINGS',176)]
OBS=['SI-CB-ENABLED','SI-CB-ACTIVE','SI-CB-READS','SI-CB-CALENDAR','SI-CB-END','SI-CB-BUSY']
PRELUDE=r'''
VARIABLE SI-PCM-FD
VARIABLE SI-CB-ENABLED VARIABLE SI-CB-ACTIVE VARIABLE SI-CB-READS
VARIABLE SI-CB-CALENDAR VARIABLE SI-CB-END VARIABLE SI-CB-BUSY
: SI-ASSERT 0= IF -4889 THROW THEN ;
: SI-NOTE EB-NOTE-CALLBACK
 ST-ENABLED @ SI-CB-ENABLED ! ST-ACTIVE @ SI-CB-ACTIVE ! SF-READS @ SI-CB-READS !
 ST-BUS-CLOCK @ SI-CB-CALENDAR ! ST-RESERVE-END @ SI-CB-END ! CPU-VRAM-BUSY SI-CB-BUSY ! ;
: SI-DRAIN PCM-DATA PCM-SIZE @ SI-PCM-FD @ WRITE-FILE THROW 0 PCM-SIZE ! ;
: SI-SINK SI-NOTE SI-DRAIN ;
: SI-ENABLE SI-NOTE SI-DRAIN -1 ST-ENABLED ! ;
: SI-DISABLE SI-NOTE SI-DRAIN 0 ST-ENABLED ! ;
: SI-CANCEL SI-NOTE SI-DRAIN ST-CANCEL ;
: SI-FAIL SI-NOTE -4781 THROW ;
: SI-CANCEL-FAIL SI-NOTE ST-CANCEL -4784 THROW ;
: SI-RESET SI-NOTE SI-DRAIN RESET EB-EXPECT-HOOKS ;
: SI-NEST SI-NOTE SI-DRAIN EB-CALLBACKS @ 1 = IF RUN-FRAME THEN EB-CHECK-HOOKS ;
: SI-STEP SI-NOTE SI-DRAIN MACHINE-STEP EB-CHECK-HOOKS ;
: SI-REBIND
 SI-NOTE SI-DRAIN ['] EB-OBS-IO@ IS IO@ ['] EB-OBS-IO! IS IO!
 ['] EB-BLOCK-TICK IS BLOCK-TICK ['] SI-SINK IS PCM-FULL EB-EXPECT-HOOKS ;
: SI-REBIND-FAIL SI-REBIND -4783 THROW ;
: SI-SCENE
 1 FAST ! 2 CCONTROL ! $0202 10 REG! 31 11 REG! 31 13 REG! DISPLAY-SIZE
 64 5 REG! 64 DISPLAY-ENABLE ! 12 9 REG! 12 MWR-LATCH !
 VISIBLE-START 1- SCANLINE ! 0 DMA-BURST ! -1 DMA-BLANK !
 16 0 DO
  64 SATB I 4 * CELLS + ! 32 I 16 * + SATB I 4 * 1+ CELLS + !
  $200 I 2* + SATB I 4 * 2 + CELLS + ! 128 SATB I 4 * 3 + CELLS + !
  4 0 DO 16 0 DO
   K 15 MOD 1+ 1 J LSHIFT AND IF $FFFF ELSE 0 THEN
   $4000 K 64 * + J 16 * + I + VR!
  LOOP LOOP
 LOOP
 512 0 DO I 37 * 511 AND I COLOR! LOOP
 RGB LINE-RGB 512 CELLS MOVE 0 COLOR-COUNT !
 0 0 PSG-WRITE 255 1 PSG-WRITE 255 5 PSG-WRITE 223 4 PSG-WRITE 31 6 PSG-WRITE ;
: SI-CLEANUP
 CPU-ACTIVE @ 0= SI-ASSERT FRAME-TOP-DEPTH @ 0= SI-ASSERT
 FRAME-LIVE @ 0= SI-ASSERT FRAME-PENDING @ 0= SI-ASSERT
 WAIT-ACTIVE @ 0= SI-ASSERT ;
: SI-ENGINE
 ." ENGINE " FRAME# @ . FRAME-BATCH-ENTRIES @ . FRAME-SCALAR-ENTRIES @ .
 WAIT-BRA-BULKS @ .
 [DEFINED] POLL-BULKS [IF] POLL-BULKS @ . [ELSE] 0 . [THEN]
 ST-ENABLED @ . ST-ACTIVE @ . ST-BUS-CLOCK @ . ST-RESERVE-END @ . CR ;
'''


def image(poll=False):
    rom=bytearray([0xEA]*8192)
    code=b'\xad\x00\x00\x29\x20\xf0\xf9\x80\xfe' if poll else b'\x80\xfe'
    rom[:len(code)]=code
    for at in range(0x1FF6,0x2000,2):rom[at:at+2]=b'\x00\xe0'
    return rom


def scenarios():
    frame='4 0 DO RUN-FRAME SI-CLEANUP EB-SAVE SI-DRAIN SI-ENGINE LOOP MACHINE-STEP EB-SAVE'
    catch="['] RUN-FRAME CATCH EB-RESULT ! SI-CLEANUP EB-SAVE SI-ENGINE"
    cases=[]
    def add(name,setup,body=frame,poll=False,kind='optional'):
        cases.append((name,image(poll),setup,body,kind))
    add('disabled-bra','0 ST-ENABLED !',kind='bra')
    add('disabled-poll','0 ST-ENABLED ! 255 MPR C!',poll=True,kind='poll')
    add('enabled-bra','-1 ST-ENABLED !',kind='scalar')
    add('enabled-poll','-1 ST-ENABLED ! 255 MPR C!',poll=True,kind='scalar')
    add('enabled-cpu-bsy','-1 ST-ENABLED ! -1 CPU-WRITE-PENDING ! 1000 CPU-WRITE-LEFT ! '
        '$7000 0 REG! $CAFE CPU-WRITE-DATA ! 65532 PCM-SIZE !',
        'CPU-VRAM-BUSY 64 = SI-ASSERT '+frame+' CPU-VRAM-BUSY 0= SI-ASSERT',kind='scalar')
    add('active-only','-1 ST-ENABLED ! 0 0 0 ST-BEGIN SI-ASSERT 0 ST-ENABLED !',kind='first-scalar')
    add('carry-only','0 ST-ENABLED ! 0 ST-RESERVE-START ! 1 ST-RESERVE-END !',kind='first-scalar')
    for name,sink,enabled,fill,kind in [
        ('callback-enable','SI-ENABLE',0,65536,'optional'),
        ('callback-disable','SI-DISABLE',1,65536,'first-scalar'),
        ('callback-cancel','SI-CANCEL',1,65532,'scalar'),
        ('callback-reset','SI-RESET',1,65536,'scalar'),
        ('callback-nested','SI-NEST',1,65532,'scalar'),
        ('callback-public-step','SI-STEP',1,65532,'scalar'),
        ('callback-rebind','SI-REBIND',1,65532,'scalar')]:
        add(name,f'{enabled} ST-ENABLED ! {fill} PCM-SIZE ! ' +f"' {sink} IS PCM-FULL",kind=kind)
    for name,sink in [('callback-throw','SI-FAIL'),('callback-cancel-throw','SI-CANCEL-FAIL'),
                      ('callback-rebind-throw','SI-REBIND-FAIL')]:
        add(name,"-1 ST-ENABLED ! 65532 PCM-SIZE ! ' "+sink+' IS PCM-FULL',catch,kind='scalar')
    add('public-step-zero','-1 ST-ENABLED !',
        '616 DEVICE-TICK EB-SAVE SF-READS @ 1 = SI-ASSERT ST-ACTIVE @ SI-ASSERT '
        'CPU-VRAM-BUSY 0= SI-ASSERT 0 VDC@ 64 AND 0= SI-ASSERT '
        '0 DEVICE-TICK EB-SAVE 16 0 DO MACHINE-STEP SI-CLEANUP LOOP EB-SAVE '
        '0 DEVICE-TICK EB-SAVE SI-ENGINE',kind='public')
    cases.append(('rom-long-sm3',make_sprite_fetch_demo('long16-sm3'),'-1 ST-ENABLED !',
                  '5 0 DO RUN-FRAME SI-CLEANUP EB-SAVE SI-DRAIN SI-ENGINE LOOP MACHINE-STEP EB-SAVE','rom'))
    return cases


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT);p.add_argument('--sigma',default='sigma')
    p.add_argument('--case',action='append');p.add_argument('--output',type=Path,default=ROOT/'build/sprite-integration')
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    source=out/'source'
    if source.exists():shutil.rmtree(source)
    hashes=eb.source_hashes(args.source.resolve());shutil.copytree(args.source.resolve()/'emu/pce',source/'emu/pce')
    if hashes!=eb.source_hashes(source) or hashes!=eb.source_hashes(args.source.resolve()):
        raise RuntimeError('source changed while freezing')
    names=[n for n in eb.scalars(source) if not n.startswith(('WAIT-','POLL-','SPIN-'))]+eb.EXTRA+OBS
    eb.ARRAYS=eb.ARRAYS+EXTRA_ARRAYS
    size=len(names)*8+sum(n for _,n in eb.ARRAYS)
    report={'scope':'current shared-bus scalar equivalence, not old pixel-read timing or hardware validation',
            'pcm_scope':'full emitted bytes, including explicitly prefilled zeros in early-callback fixtures',
            'source_sha256':hashes,'scalar_fields':names,'arrays':eb.ARRAYS,'cases':[]}
    selected=[c for c in scenarios() if not args.case or c[0] in args.case]
    if not selected:p.error('no cases selected')
    for name,rom,setup,body,kind in selected:
        reference=None;reference_pcm=None
        stats=[]
        for mode in [1,0,2]:
            folder=out/(name+'-'+str(mode));folder.mkdir(exist_ok=True)
            image_path=folder/'test.pce';image_path.write_bytes(rom)
            state,pcm=folder/'state.bin',folder/'sound.pcm'
            prepare=(f'S" {pcm}" W/O BIN CREATE-FILE THROW SI-PCM-FD ! '
                     "' SI-SINK IS PCM-FULL 0 WAIT-ENGINE ! "
                     '[DEFINED] POLL-ENGINE [IF] 0 POLL-ENGINE ! [THEN] '+
                     ('' if kind=='rom' else 'SI-SCENE ')+setup)
            finish=' SI-DRAIN SI-PCM-FD @ CLOSE-FILE THROW '
            text=eb.driver(image_path,state,names,prepare,body+finish,mode,True)
            text=text.replace(eb.PRELUDE,eb.PRELUDE+PRELUDE)
            driver=folder/'driver.fs';driver.write_text(text)
            result=subprocess.run([args.sigma,str(driver)],cwd=source,capture_output=True,text=True,timeout=60)
            (folder/'stdout.txt').write_text(result.stdout+result.stderr)
            lines=result.stdout.splitlines()
            if result.returncode or lines[-1].split()[-1:]!=['0']:raise RuntimeError(name+'\n'+result.stdout+result.stderr)
            engines=[list(map(int,l.split()[1:])) for l in lines if l.startswith('ENGINE ')]
            data=state.read_bytes();raw=pcm.read_bytes()
            if not data or len(data)%size:raise AssertionError((name,'snapshot size',len(data),size))
            if reference is None:reference=data;reference_pcm=raw
            elif data!=reference or raw!=reference_pcm:
                if data!=reference:
                    at=next((i for i,(a,b) in enumerate(zip(data,reference)) if a!=b),min(len(data),len(reference)))
                    offset=at%size;field=names[offset//8] if offset<len(names)*8 else 'device memory'
                    raise AssertionError((name,mode,'state',at//size,field,offset))
                raise AssertionError((name,mode,'PCM'))
            if mode==0 and kind=='bra' and engines[-1][3]<1:raise AssertionError('ST0 BRA did not accelerate')
            if mode==0 and kind=='poll' and engines[-1][4]<1:raise AssertionError('ST0 poll did not accelerate')
            if mode!=1 and kind in {'scalar','rom'} and any(e[1] or e[3] or e[4] for e in engines):
                raise AssertionError((name,mode,'ST1 entered an accelerated engine',engines))
            if kind=='first-scalar' and engines[0][1:5]!=[0,1,0,0]:
                raise AssertionError((name,mode,'first active/carry frame was not scalar',engines[0]))
            if kind=='public' and any(e[1] or e[3] or e[4] for e in engines):raise AssertionError('public STEP/zero entered engine')
            observations=[]
            for base in range(0,len(data),size):
                observations.append({n:int.from_bytes(data[base+names.index(n)*8:base+names.index(n)*8+8],
                                                      'little',signed=True) for n in eb.EXTRA+OBS})
            if name in ['callback-cancel','callback-nested','callback-public-step','callback-throw',
                        'callback-cancel-throw','callback-rebind-throw','enabled-cpu-bsy']:
                if observations[0]['SI-CB-ACTIVE']==0 or observations[0]['SI-CB-READS']<1:
                    raise AssertionError((name,'callback did not observe active sprite fetch'))
            if name=='enabled-cpu-bsy' and observations[0]['SI-CB-BUSY']!=64:
                raise AssertionError('CPU pending was not visible as BSY during fetch')
            if name.startswith('callback-') and observations[0]['SI-CB-ACTIVE'] and observations[0]['SI-CB-BUSY']:
                raise AssertionError('sprite fetch alone incorrectly set BSY')
            if name in {'disabled-bra','disabled-poll','enabled-bra','enabled-poll','enabled-cpu-bsy'}:
                offset=len(names)*8
                for array,length in eb.ARRAYS:
                    if array=='FRAME-RGB':break
                    offset+=length
                record=data[-size:]
                for y in range(32):
                    for x in range(256):
                        color=(256+(x//16)%15+1)*37&511 if y<16 else 0
                        rgb=((color>>3&7)*255//7<<16)|((color>>6&7)*255//7<<8)|(color&7)*255//7
                        at=offset+(y*512+x)*4
                        if int.from_bytes(record[at:at+4],'little')!=rgb:
                            raise AssertionError((name,mode,'independent sufficient-window RGB',x,y))
            if kind=='rom':
                offset=len(names)*8
                for array,length in eb.ARRAYS:
                    if array=='FRAME-RGB':break
                    offset+=length
                record=data[-size:];pixels=bytearray()
                for y in range(32):
                    for x in range(256):
                        at=offset+(y*512+x)*4
                        rgb=int.from_bytes(record[at:at+4],'little')
                        pixels.extend(((rgb>>16)&255,(rgb>>8)&255,rgb&255))
                if pixels!=rom_fixture.expected(ROM_CASES['long16-sm3']):
                    raise AssertionError('CPU configuration ROM sufficient-window image mismatch')
            stats.append({'frame_engine':mode,'engines':engines,'observations':observations})
        report['cases'].append({'name':name,'scenario_kind':kind,
                                 'rom_sha256':hashlib.sha256(rom).hexdigest(),
                                 'fixture_pcm_prefill_bytes':65536 if '65536 PCM-SIZE' in setup else 65532 if '65532 PCM-SIZE' in setup else 0,
                                 'snapshots':len(reference)//size,'modes':stats,
                                 'sha256':hashlib.sha256(reference).hexdigest(),'pcm_bytes':len(reference_pcm),
                                 'pcm_sha256':hashlib.sha256(reference_pcm).hexdigest()})
        print(name,'FRAME1/AUTO/FRAME2 state, callback and PCM matched',flush=True)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(selected),'sprite-engine integration cases passed')


if __name__=='__main__':main()
