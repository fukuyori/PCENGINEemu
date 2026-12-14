#!/usr/bin/env python3
"""Independent candidate-A capture oracle, original CPU ROMs, and disabled goldens."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from video_geometry_demo import MODES,make_video_geometry_demo
FIELDS=['raw_hsr','raw_hdr','raw_vpr','raw_vdr','raw_vcr','control','hsr','hdr','vpr','vdr','vcr',
        'hstart','hdots','vstart','vdw','lines','width','height','divisor','hvalid','vvalid','generation']
STATE=r'''
: VG-STATE
 10 REG@ . 11 REG@ . 12 REG@ . 13 REG@ . 14 REG@ . CCONTROL @ .
 HV-HSR @ . HV-HDR @ . HV-VPR @ . HV-VDR @ . HV-VCR @ .
 HV-HSTART . HV-HDOTS . HV-VSTART . HV-VDW . HV-FRAME-LINES .
 WIDTH @ . HEIGHT @ . DOT-DIVISOR . HV-HVALID @ . HV-VVALID @ . HV-GENERATION @ . ;
: VG-PORT { val port -- }
 port 3 AND 2 >= VSELECT @ 10 15 WITHIN AND IF
  ." WRITE " MASTER-CLOCK @ . FRAME# @ . SCANLINE @ . LINE-CLOCK @ . CYCLES @ . PC @ .
  VSELECT @ . val . VG-STATE CR
 THEN ;
: VG-VCE { val port -- }
 port 7 AND 0= IF ." CONTROL " MASTER-CLOCK @ . FRAME# @ . SCANLINE @ . LINE-CLOCK @ .
 CYCLES @ . PC @ . 0 . val . VG-STATE CR THEN ;
: VG-SR { val port -- }
 port 3 AND 0= IF ." STATUS " MASTER-CLOCK @ . FRAME# @ . SCANLINE @ . LINE-CLOCK @ .
 CYCLES @ . PC @ . 0 . val . VG-STATE CR THEN ;
: VG-LINE { edge -- }
 ." LINE " edge . FRAME# @ . SCANLINE @ . VG-STATE CR ;
' VG-PORT IS VG-WRITE-TRACE ' VG-VCE IS VG-CONTROL-TRACE
' VG-SR IS VG-STATUS-TRACE ' VG-LINE IS VG-LINE-TRACE
'''


def replace(s,a,b):
    if s.count(a)!=1:raise RuntimeError('trace marker changed: '+a)
    return s.replace(a,b)


def instrument(source):
    p=source/'emu/pce/system.fs';s=p.read_text()
    s=replace(s,': PERIPHERAL-CODE ','''DEFER VG-WRITE-TRACE DEFER VG-CONTROL-TRACE DEFER VG-STATUS-TRACE DEFER VG-LINE-TRACE
: VG-NO-PAIR 2DROP ; : VG-NO-LINE DROP ;
' VG-NO-PAIR IS VG-WRITE-TRACE ' VG-NO-PAIR IS VG-CONTROL-TRACE
' VG-NO-PAIR IS VG-STATUS-TRACE ' VG-NO-LINE IS VG-LINE-TRACE
: PERIPHERAL-CODE ''')
    s=replace(s,'0 OF val port VDC! ENDOF','0 OF val port VDC! val port VG-WRITE-TRACE ENDOF')
    s=replace(s,'1 OF val port VCE! ENDOF','1 OF val port VCE! val port VG-CONTROL-TRACE ENDOF')
    s=replace(s,'0 OF port VDC@ ENDOF','0 OF port VDC@ DUP port VG-STATUS-TRACE ENDOF')
    p.write_text(s)
    p=source/'emu/pce/peripheral-body.fs';s=p.read_text()
    s=replace(s,'phase 1365 = IF VIDEO-LINE 0 TO phase THEN',
              'phase 1365 = IF VIDEO-LINE MASTER-CLOCK @ ticks - chunk + VG-LINE-TRACE 0 TO phase THEN')
    p.write_text(s)


def picture(width,height):
    colors=[0x038,0x1C0,0x007,0x1F8];data=bytearray()
    for y in range(height):
        for x in range(width):
            c=colors[(x//8+y//8)%4]
            data.extend(((c>>3&7)*255//7,(c>>6&7)*255//7,(c&7)*255//7))
    return bytes(data)


def observe(source,folder,rom,enabled,sigma,traced):
    folder.mkdir(parents=True,exist_ok=True);ppm=folder/'frame.ppm'
    text='TRUE CONSTANT NO-PLAY-START INCLUDE emu/pce/play.fs ALSO PCE DEFINITIONS\n'
    text+=STATE if traced else STATE.split(': VG-PORT')[0]
    text+=f'''
S" {rom}" LOAD-ROM RESET {enabled} HV-ENABLED ! 1 FRAME-ENGINE !
: DRAIN 0 PCM-SIZE ! ; ' DRAIN IS PCM-FULL
: EXECUTE-ROM 5 0 DO RUN-FRAME DRAIN LOOP ; EXECUTE-ROM
S" {ppm}" DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM
: FINAL ." FINAL " FRAME# @ . MASTER-CLOCK @ . CYCLES @ . PC @ . A @ . X @ . Y @ . SP @ . P @ .
SAMPLE-COUNT @ . RAM C@ . RAM 2 + C@ . VG-STATE CR ; FINAL
DEPTH . BYE
'''
    driver=folder/'run.fs';driver.write_text(text)
    r=subprocess.run([sigma,str(driver)],cwd=source,capture_output=True,text=True,timeout=60)
    (folder/'stdout.txt').write_text(r.stdout+r.stderr)
    if r.returncode or r.stdout.splitlines()[-1].strip()!='0':raise RuntimeError(r.stdout+r.stderr)
    records={k.lower():[list(map(int,l.split()[1:])) for l in r.stdout.splitlines() if l.startswith(k+' ')]
             for k in ['WRITE','CONTROL','STATUS','LINE','FINAL']}
    return records,ppm.read_bytes()


def capture_oracle(events):
    writes=sorted([(r[0],i,r[8:]) for i,r in enumerate(events['write']+events['control'])])
    def raw_before(t):
        raw=[0,31,0,239,0,0]
        for clock,_,state in writes:
            if clock>=t:break
            raw=state[:6]
        return raw
    current_v=[0,239,0];current_lines=262;frame=0;host=[256,240];previous_edge=0
    for record in events['line']:
        edge,new_frame,scan=record[:3];state=dict(zip(FIELDS,record[3:]))
        raw=raw_before(edge)
        if edge-previous_edge!=1365:raise AssertionError(('line duration',edge,previous_edge))
        previous_edge=edge
        if new_frame!=frame:
            if new_frame!=frame+1 or scan!=0:raise AssertionError(('frame identity',record[:3]))
            current_v=raw[2:5];current_lines=263 if raw[5]&4 else 262
            host=[min(((raw[1]&127)+1)*8,512),min((raw[3]&511)+1,256)]
            frame=new_frame
        expected={'hsr':raw[0],'hdr':raw[1],'vpr':current_v[0],'vdr':current_v[1],
                  'vcr':current_v[2],'lines':current_lines,'width':host[0],'height':host[1]}
        expected.update(hstart=((raw[0]&31)+1+(raw[0]>>8&127)+1)*8*state['divisor'],
                        hdots=((raw[1]&127)+1)*8,vstart=(current_v[0]&31)+(current_v[0]>>8&255)+3,
                        vdw=(current_v[1]&511)+1)
        for key,value in expected.items():
            if state[key]!=value:raise AssertionError(('capture',edge,new_frame,scan,key,state[key],value))
        if not state['hvalid'] or not state['vvalid']:raise AssertionError('snapshot invalid after timed execution')
    # Validate the old frame used its captured line count before the new capture.
    prior_frame=0;prior_scan=0;limit=262
    for r in events['line']:
        _,f,s=r[:3]
        wanted=prior_scan+1
        if wanted==limit:
            if (f,s)!=(prior_frame+1,0):raise AssertionError(('fixed frame length',f,s,limit))
            limit=dict(zip(FIELDS,r[3:]))['lines']
        elif (f,s)!=(prior_frame,wanted):raise AssertionError(('scanline progression',r[:3],prior_frame,wanted))
        prior_frame,prior_scan=f,s


def interrupt_oracle(events, mode):
    """Check CPU-observed SR against the documented existing line-end IRQ phase."""
    raster=blank=0
    for record in events['status']:
        state=dict(zip(FIELDS,record[8:]));flags=record[7]&63
        if flags&4:
            raster+=1
            if record[2]!=state['vstart']+16:
                raise AssertionError(('CPU raster observation',record[:8],state))
        if flags&32:
            blank+=1
            if record[2]!=state['vstart']+state['height']+1:
                raise AssertionError(('CPU VBlank observation',record[:8],state))
    if not mode.startswith('static') and (not raster or not blank):
        raise AssertionError(('missing IRQ observations',mode,raster,blank))
    # The mutation is deliberately late in an active scanline, away from endpoints.
    changed=[]
    for record in events['write']+events['control']:
        state=dict(zip(FIELDS,record[8:]))
        if record[2]==state['vstart']+16:
            changed.append(record)
    if not mode.startswith('static'):
        if not changed:raise AssertionError(('missing late CPU write',mode))
        first=min(changed,key=lambda r:r[0]);state=dict(zip(FIELDS,first[8:]))
        if first[3]<=48*state['divisor']+64*state['divisor']:
            raise AssertionError(('mutation did not follow old display end',first[:8]))
    return {'raster_reads':raster,'vblank_reads':blank,'late_mutation_writes':len(changed)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT);p.add_argument('--sigma',default='sigma')
    p.add_argument('--mode',choices=MODES,action='append');p.add_argument('--divisor',type=int,choices=(2,3,4),action='append')
    p.add_argument('--output',type=Path,default=ROOT/'build/video-geometry')
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    hashes=lambda root:{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root/'emu/pce').glob('*.fs'))}
    initial=hashes(args.source)
    for label in ['control','trace']:
        dest=out/label
        if dest.exists():shutil.rmtree(dest)
        shutil.copytree(args.source/'emu/pce',dest/'emu/pce')
        if hashes(dest)!=initial or hashes(args.source)!=initial:raise RuntimeError('source changed while freezing')
    instrument(out/'trace')
    # The unit includes bootstrap, low/high boundary order, RESET, RCR/ACK, length, crop and RAW helpers.
    unit_dir=out/'control';(unit_dir/'tests').mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'tests/video-geometry.fs',unit_dir/'tests/video-geometry.fs')
    unit=unit_dir/'unit.fs'
    unit.write_text('''INCLUDE emu/pce/pce.fs ALSO PCE DEFINITIONS
VARIABLE CHECKS VARIABLE FAILURES
: CHECK { got want a n -- } 1 CHECKS +! got want <> IF 1 FAILURES +! a n TYPE got . want . CR THEN ;
: EQ S" value" CHECK ;
INCLUDE tests/video-geometry.fs TEST-VIDEO-GEOMETRY DEPTH 0 S" stack" CHECK
CHECKS @ . FAILURES @ . BYE
''')
    r=subprocess.run([args.sigma,str(unit)],cwd=unit_dir,capture_output=True,text=True,timeout=60)
    (out/'unit.log').write_text(r.stdout+r.stderr)
    if r.returncode or len(r.stdout.split())!=2 or r.stdout.split()[1]!='0':raise RuntimeError(r.stdout+r.stderr)
    report={'scope':'limited reference-model A, not exact period counters or hardware waveform',
            'source_sha256':initial,'unit_checks':int(r.stdout.split()[0]),'cases':[]}
    for mode in args.mode or MODES:
        for divisor in args.divisor or (2,3,4):
            name=mode+'-d'+str(divisor);rom=out/(name+'.pce');rom.write_bytes(make_video_geometry_demo(mode,divisor))
            for enabled in (0,1):
                control,ppm=observe(out/'control',out/(name+f'-hv{enabled}-control'),rom,enabled,args.sigma,False)
                trace,seen=observe(out/'trace',out/(name+f'-hv{enabled}-trace'),rom,enabled,args.sigma,True)
                if control['final']!=trace['final'] or ppm!=seen:raise AssertionError(name+': instrumentation changed output')
                width=128 if mode=='horizontal-width' else 64;height=48 if mode=='vertical' else 32
                magic,size,maximum,pixels=ppm.split(b'\n',3)
                if (magic,size,maximum)!=(b'P6',f'{width} {height}'.encode(),b'255') or pixels!=picture(width,height):
                    raise AssertionError((name,enabled,'stable independent image'))
                if not mode.startswith('static') and trace['final'][0][11]!=0xA5:
                    raise AssertionError(name+': CPU mutation routine did not execute')
                if enabled:capture_oracle(trace)
                irq=interrupt_oracle(trace,mode)
                report['cases'].append({'name':name,'enabled':enabled,'rom_sha256':hashlib.sha256(rom.read_bytes()).hexdigest(),
                    'image_sha256':hashlib.sha256(pixels).hexdigest(),'pixels':width*height,'irq':irq,'events':trace,
                    'boot_difference':'HV1 keeps initial VPR until frame1; HV0 preserves original live behavior'})
                print(name,'HV'+str(enabled),'capture/write/RGB observations passed',flush=True)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(report['cases']),'H/V ROM variants and',report['unit_checks'],'unit checks passed')


if __name__=='__main__':main()
