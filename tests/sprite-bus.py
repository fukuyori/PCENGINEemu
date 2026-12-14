#!/usr/bin/env python3
"""Independent A-window/D-reservation traces and device-state chunk comparisons."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
ARRAYS = [('VRAM',32768*8),('VREG',32*8),('SATB',256*8),('SD-HEADER',10*8),
          ('SD-ENTRIES',192*8),('SC-HEADERS',22*8),('SC-ENTRIES',384*8),
          ('SC-WORDS',128*8),('SC-MASKS',32*8),('SC-REVISIONS',2*8),
          ('ST-READY',2*8),('ST-SETTINGS',22*8),('SP-LINE',512*8),('BG-LINE',512*8),
          ('COLORS',512*8),('RGB',512*8),('LINE-RGB',512*8),('COLOR-EVENTS',3072*8),
          ('PSG-REGS',48*8),('WAVES',192),('WINDEX',48),('WTIMER',48),('NTIMER',48),
          ('LFSR',48),('NOUT',48),('PCM-DATA',65536)]
POINT_FIELDS = ['elapsed','calendar','phase','blocked','ready0','ready1','reads','running',
                'active','reserve_start','reserve_end','read_pending','write_pending','open_bus']


def value(address): return (address*13+0x1234)&65535

def owner_end(t,d):
    line,phase=divmod(t,1365)
    return line*1365+((phase+d-1)//d)*d


def cases():
    output=[]
    def add(name,d=4,sm=0,n=16,width=256,request='none',delay=0,action=None,last=False,enabled=True,action_at=None):
        f=(48+width)*d; b=32*d; end=1365+b+1
        if last:end=3*1365+b+1
        action_time=(action_at if action_at is not None else f+(1,2,2,4)[sm]*d+1) if action else None
        points={0,f-1,f,f+(1,2,2,4)[sm]*d-1,f+(1,2,2,4)[sm]*d,
                1364,1365,1366,1365+b-1,1365+b,end}
        finish=f+min(n*(4,4,8,16)[sm]*d,1365+b-f)
        points|={max(0,finish-1),finish,owner_end(finish,d),owner_end(finish,d)+1}
        if action_time:points|={action_time,action_time+1,action_time+4*d+1}
        if last:points|={2*1365,2*1365+f,3*1365,3*1365+b}
        output.append(dict(name=name,d=d,sm=sm,n=n,width=width,request=request,delay=delay,
                           action=action,action_time=action_time,last=last,enabled=enabled,
                           points=sorted(t for t in points if 0<=t<=end),end=end))
    for d in (2,3,4):
        for sm in range(4):
            for n in (1,16):add(f'd{d}-sm{sm}-n{n}',d,sm,n)
        for request,delay in [('read',0),('write',1),('both',(48+256)*d),('read',(48+256)*d+1)]:
            add(f'd{d}-{request}-delay{delay}',d,request=request,delay=delay)
        add(f'd{d}-first-last-two-bank',d,n=1,last=True)
        add(f'd{d}-settings-cancel',d,action='settings')
        add(f'd{d}-disabled',d,request='both',delay=1,enabled=False)
    add('d4-valid-empty',n=0)
    for request in ['read','write','both']:
        add('d2-final-read-carry-'+request,2,3,9,512,request,1408)
    add('d4-vram-dma-cancel',action='vram')
    add('d3-sat-dma-cancel',3,action='sat')
    add('d4-vram-cancel-ready',request='read',delay=1224,action='vram')
    add('d4-reset-cancel',action='reset')
    add('d2-final-carry-dma-clock0',2,3,9,512,action='vram-carry-0',action_at=1408)
    add('d2-final-carry-dma-near-ready',2,3,9,512,action='vram-carry-3',action_at=1408)
    return output


def oracle(c):
    d,sm,n=c['d'],c['sm'],c['n']; f=(48+c['width'])*d;b=32*d
    cost=(4,4,8,16)[sm]*d;step=(1,2,2,4)[sm]*d;planes=2 if sm==1 else 4
    events={};intervals=[]
    if c['enabled']:
        for target in range(3 if c['last'] else 1):
            origin=target*1365; stop=origin+1365+b
            finish=min(origin+f+n*cost,stop)
            cancel=c['action_time']
            selected=[]
            for part in range(n):
                for p in range(planes):
                    t=origin+f+part*cost+(p+1)*step
                    if t<=stop and (cancel is None or t<=cancel):
                        plane=p+2 if sm==1 else p
                        selected.append((t,0x1000+part*64+target+plane*16))
            for t,a in selected:events.setdefault(t,[]).append([1,0,a,value(a),t])
            if n:
                limit=owner_end(finish,d)
                if cancel is not None and cancel<finish:
                    limit=max(cancel,owner_end(selected[-1][0],d) if selected else 0)
                intervals.append((origin+f,limit))
    pending_r=c['request'] in ('read','both');pending_w=c['request'] in ('write','both')
    left_r=left_w=c['delay']; dma_clock=0; dma_write=False; sat_offset=0
    vram_running=sat_running=False; memory={}; trace=[]; blank=True
    reset_at=c['action_time'] if c['action']=='reset' else None
    for t in range(1,c['end']+1):
        if reset_at is not None and t>reset_at:
            continue  # reset clears queues/VRAM and invalidates all future producers
        if c['action_time']==t-1:
            vram_running=c['action']=='vram' or (c['action'] or '').startswith('vram-carry');sat_running=c['action']=='sat'
            if (c['action'] or '').startswith('vram-carry'):
                dma_clock=int(c['action'].rsplit('-',1)[1]);blank=True
        left_r=max(0,left_r-1) if pending_r else left_r
        left_w=max(0,left_w-1) if pending_w else left_w
        phase=t%1365 or 1365
        used=False
        carry_block=(c['action_time'] is not None and t>c['action_time']
                     and any(a<t<=z for a,z in intervals))
        if (vram_running or sat_running) and blank and phase>8*d and not carry_block:
            dma_clock+=1
            need=(4 if sat_running else 2)*d
            if dma_clock==need:
                dma_clock=0;used=True
                if sat_running:
                    a=0x5000+sat_offset;trace.append([0,0,a,value(a),t]);sat_offset+=1
                elif not dma_write:
                    trace.append([0,0,0x5000,value(0x5000),t]);dma_write=True
                else:
                    trace.append([0,1,0x6000,value(0x5000),t]);memory[0x6000]=value(0x5000);vram_running=False;dma_write=False
        trace+=events.get(t,[])
        blocked=any(start<t<=end for start,end in intervals)
        line=(t-1)//1365
        inside_bg=1<=line<=3 and b<=phase<f
        slot=(phase<1365 and phase>=8*d and phase%d==0 and (phase//d)%2==0
              and (inside_bg or not (sat_running or vram_running)))
        if slot and not blocked and not used:
            if pending_r and left_r==0:
                trace.append([2,0,0x7100,memory.get(0x7100,value(0x7100)),t]);pending_r=False
            elif pending_w and left_w==0:
                trace.append([2,1,0x7000,0xCAFE,t]);memory[0x7000]=0xCAFE;pending_w=False
        if t==1365:
            blank=False;vram_running=False
    return trace,intervals


def instrument(source):
    p=source/'emu/pce/video.fs';s=p.read_text()
    read=next(l for l in s.splitlines() if l.startswith(': VR@ '))
    write=next(l for l in s.splitlines() if l.startswith(': VR! '))
    s=s.replace(read,read.replace(': VR@ ',': SB-RAW@ ',1)+r'''
VARIABLE SB-ON VARIABLE SB-OWNER
DEFER SB-TIME : SB-NO-TIME 0 ; ' SB-NO-TIME IS SB-TIME
: SB-NOTE { owner op address val -- }
 SB-ON @ IF ." TRACE " owner . op . address . val . SB-TIME . CR THEN ;
: VR@ DUP SB-RAW@ 2DUP SB-OWNER @ 0 2SWAP SB-NOTE NIP ;''')
    s=s.replace(write,write.replace(': VR! ',': SB-RAW! ',1)+r'''
: VR! { val address -- } SB-OWNER @ 1 address val SB-NOTE val address SB-RAW! ;''')
    p.write_text(s)
    p=source/'emu/pce/sprite-fetch.fs';s=p.read_text()
    marker='SF-BANK @ SF-PART @ plane SC-READ-PLANE'
    if s.count(marker)!=1:raise RuntimeError('SF read marker changed')
    p.write_text(s.replace(marker,'1 SB-OWNER ! '+marker+' 0 SB-OWNER !'))
    p=source/'emu/pce/vram.fs';s=p.read_text()
    for marker in ['1 REG@ VR@ VREAD !','CPU-WRITE-DATA @ 0 REG@ VR!']:
        if s.count(marker)!=1:raise RuntimeError('CPU service marker changed')
        s=s.replace(marker,'2 SB-OWNER ! '+marker+' 0 SB-OWNER !')
    p.write_text(s)


def fields(source):
    names=[]
    for p in sorted((source/'emu/pce').glob('*.fs')):
        if p.name=='play.fs':continue
        code='\n'.join(l.split('\\',1)[0] for l in p.read_text().splitlines())
        for n in re.findall(r'\bVARIABLE\s+(\S+)',code):
            if n not in names and not n.startswith(('FRAME-','WAIT-','POLL-','SB-')):names.append(n)
    return names


def driver(source,out,c,mode,names):
    setup=f'''RESET 0 SB-ON ! {int(c['enabled'])} ST-ENABLED !
{ {2:2,3:1,4:0}[c['d']]} CCONTROL ! $0202 10 REG! {c['width']//8-1} 11 REG!
2 13 REG! DISPLAY-SIZE 64 5 REG! 64 DISPLAY-ENABLE ! {c['sm']*4} MWR-LATCH !
VISIBLE-START 1- SCANLINE ! 0 DMA-BURST ! -1 DMA-BLANK !
32768 0 DO I 13 * $1234 + 65535 AND I VR! LOOP
{c['n']} 0 ?DO 64 SATB I 4 * CELLS + ! 32 I 16 * + SATB I 4 * 1+ CELLS + !
 $80 I 2* + {int(c['sm']==1)} OR SATB I 4 * 2 + CELLS + ! LOOP
$7000 0 REG! $7100 1 REG! $CAFE CPU-WRITE-DATA !
{int(c['request'] in ('read','both'))} CPU-READ-PENDING !
{int(c['request'] in ('write','both'))} CPU-WRITE-PENDING !
{c['delay']} CPU-READ-LEFT ! {c['delay']} CPU-WRITE-LEFT !
0 SB-ELAPSED ! -1 SB-ON !
'''
    body=[]
    for point in c['points']:
        body.append(f'{point} SB-ADVANCE SB-SAVE')
        if c['action_time']==point:
            body.append({'settings':'$0203 10 REG!',
                         'vram':'$5000 16 REG! $6000 17 REG! 0 18 REG! 2 15 REG! VRAM-DMA',
                         'sat':'$5000 19 REG! 1 15 REG! SAT-DMA',
                         'reset':'RESET',
                         'vram-carry-0':'-1 DMA-BLANK ! $5000 16 REG! $6000 17 REG! 0 18 REG! 2 15 REG! VRAM-DMA',
                         'vram-carry-3':'-1 DMA-BLANK ! $5000 16 REG! $6000 17 REG! 0 18 REG! 2 15 REG! VRAM-DMA 3 VRAM-CLOCK !'}[c['action']])
    checks=['0 TIMED-PALETTE ! 0 ST-RENDER? 0= SB-ASSERT']
    if c['action']:
        prior_reads=[e for e in oracle(c)[0] if e[0]==1]
        expected_reads=0 if c['action']=='reset' else len(prior_reads)
        expected_mask=15 if len(prior_reads)>=4 else 1
        checks += ['-1 TIMED-PALETTE ! 0 ST-RENDER? 0= SB-ASSERT 0 TIMED-PALETTE !',
                   '0 ST-R @ 0= SB-ASSERT SF-RUNNING @ 0= SB-ASSERT ST-ACTIVE @ 0= SB-ASSERT',
                   f'SF-READS @ {expected_reads} = SB-ASSERT']
        if c['action'] != 'reset':
            checks += [f'0 0 SC-M @ {expected_mask} = SB-ASSERT',
                       f'0 0 0 SC-W @ {value(0x1000)} = SB-ASSERT']
    if c['n']==0:
        checks += ['0 SC-VALID? SB-ASSERT 0 SD-H-COUNT SC-H @ 0= SB-ASSERT',
                   '0 ST-R @ -1 = SB-ASSERT']
    if c['last']:
        checks += ['0 1 0 2 SC-MATCH? SB-ASSERT 1 1 0 1 SC-MATCH? SB-ASSERT',
                   '0 ST-R @ -1 = SB-ASSERT 1 ST-R @ -1 = SB-ASSERT']
    body += checks
    scalar='\n'.join(f'{n} @ SB-CELL' for n in names)
    arrays='\n'.join(f'{n} {size} SB-FD @ WRITE-FILE THROW' for n,size in ARRAYS)
    return '''INCLUDE emu/pce/pce.fs ALSO PCE DEFINITIONS
VARIABLE SB-ELAPSED VARIABLE SB-FD
: SB-ASSERT 0= IF -4890 THROW THEN ;
CREATE SB-BUFFER 1 CELLS ALLOT
: SB-CELL SB-BUFFER ! SB-BUFFER 1 CELLS SB-FD @ WRITE-FILE THROW ;
: SB-CLOCK SB-OWNER @ 1 = IF ST-ORIGIN @ SF-READ-CLOCK @ + ELSE ST-BUS-CLOCK @ THEN ;
' SB-CLOCK IS SB-TIME
: SB-ADVANCE { target -- }
 BEGIN SB-ELAPSED @ target < WHILE
 '''+('1' if mode==0 else '97' if mode==1 else 'target SB-ELAPSED @ -')+''' target SB-ELAPSED @ - MIN DUP DEVICE-TICK SB-ELAPSED +!
 REPEAT ;
: SB-SAVE
 '''+scalar+'\n'+arrays+'''
 ." POINT " SB-ELAPSED @ . ST-BUS-CLOCK @ . LINE-CLOCK @ . ST-CPU-BLOCKED? .
 0 ST-R @ . 1 ST-R @ . SF-READS @ . SF-RUNNING @ . ST-ACTIVE @ .
 ST-RESERVE-START @ . ST-RESERVE-END @ . CPU-READ-PENDING @ . CPU-WRITE-PENDING @ . VRAM-OPEN @ . CR ;
S" '''+str(out)+'''" W/O BIN CREATE-FILE THROW SB-FD !
: SB-SCENE
'''+setup+'\n; SB-SCENE\n: SB-RUN\n'+'\n'.join(body)+'''
; SB-RUN SB-FD @ CLOSE-FILE THROW DEPTH . BYE
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT);p.add_argument('--sigma',default='sigma')
    p.add_argument('--case',action='append');p.add_argument('--output',type=Path,default=ROOT/'build/sprite-bus')
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    source=out/'source'
    if source.exists():shutil.rmtree(source)
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    initial={p.name:digest(p) for p in (args.source/'emu/pce').glob('*.fs')}
    shutil.copytree(args.source/'emu/pce',source/'emu/pce')
    if initial!={p.name:digest(p) for p in (source/'emu/pce').glob('*.fs')} or initial!={p.name:digest(p) for p in (args.source/'emu/pce').glob('*.fs')}:
        raise RuntimeError('source changed while freezing')
    names=fields(source);instrument(source)
    size=len(names)*8+sum(n for _,n in ARRAYS)
    report={'source_sha256':initial,'scalar_fields':names,'arrays':ARRAYS,'scope':'A-window/D-reservation reference model, not hardware validation','cases':[]}
    chosen=[c for c in cases() if not args.case or c['name'] in args.case]
    if not chosen:p.error('no matching cases')
    for c in chosen:
        reference=None;reference_trace=None;stats=[]
        expected,intervals=oracle(c)
        for mode in range(3):
            binary=out/(c['name']+f'-{mode}.bin');script=source/'test.fs'
            script.write_text(driver(source,binary,c,mode,names))
            result=subprocess.run([args.sigma,str(script)],cwd=source,capture_output=True,text=True,timeout=60)
            (out/(c['name']+f'-{mode}.log')).write_text(result.stdout+result.stderr)
            if result.returncode or result.stdout.splitlines()[-1].strip()!='0':raise RuntimeError(result.stdout+result.stderr)
            trace=[list(map(int,l.split()[1:])) for l in result.stdout.splitlines() if l.startswith('TRACE ')]
            points=[dict(zip(POINT_FIELDS,map(int,l.split()[1:]))) for l in result.stdout.splitlines() if l.startswith('POINT ')]
            data=binary.read_bytes()
            if len(data)!=size*len(c['points']):raise AssertionError((c['name'],'snapshot bytes',len(data),size))
            if trace!=expected:
                at=next((i for i,(a,b) in enumerate(zip(trace,expected)) if a!=b),min(len(trace),len(expected)))
                raise AssertionError((c['name'],mode,'read/write trace',at,trace[at:at+2],expected[at:at+2]))
            if reference is None:reference=data;reference_trace=trace
            elif data!=reference:
                at=next(i for i,(a,b) in enumerate(zip(data,reference)) if a!=b);offset=at%size
                field=names[offset//8] if offset<len(names)*8 else 'device memory'
                raise AssertionError((c['name'],mode,'chunk state',at//size,field,offset))
            if trace!=reference_trace:raise AssertionError('chunk trace differs')
            for point in points:
                reads=[e for e in expected if e[1]==0 and e[4]<=point['elapsed']]
                last_open=reads[-1][3] if reads else 0
                if c['action']=='reset' and point['elapsed']>c['action_time']:last_open=0
                if point['open_bus']!=last_open:
                    raise AssertionError((c['name'],'read history/open bus rollback',point,last_open))
                if c['enabled'] and c['action']!='reset':
                    blocked=any(a<point['elapsed']<=b for a,b in intervals)
                    if bool(point['blocked'])!=blocked:raise AssertionError((c['name'],'D carry',point,intervals))
            if (c['action'] or '').startswith('vram-carry'):
                index=c['points'].index(1409)
                offset=index*size+names.index('VRAM-CLOCK')*8
                counter=int.from_bytes(data[offset:offset+8],'little',signed=True)
                expected_counter=int(c['action'].rsplit('-',1)[1])
                if counter!=expected_counter:
                    raise AssertionError((c['name'],'DMA clock advanced inside prior SF dot',counter))
                dma=[e for e in trace if e[0]==0]
                if len(dma)!=2 or dma[0][4]!=(1410 if expected_counter else 1413):
                    raise AssertionError((c['name'],'DMA carry not exercised',dma))
            stats.append({'mode':mode,'snapshot_sha256':digest(binary),'points':points})
        report['cases'].append({'config':c,'trace':expected,'reservation_intervals':intervals,'modes':stats})
        print(c['name'],len(expected),'bus events; scalar/97-master/large states identical',flush=True)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(chosen),'bus scenarios passed')


if __name__=='__main__':main()
