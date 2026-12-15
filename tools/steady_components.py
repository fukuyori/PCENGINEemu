#!/usr/bin/env python3
"""Fixed-source steady component timings, with separate inline-disabled profile deltas."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
REVISION='623924eebf7ac24c8419a360cb9d3244df3a93c6'

def sha(data): return hashlib.sha256(data).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT/'build/poll-performance-source')
    p.add_argument('--revision',default=REVISION,help='commit whose emu/pce must match --source; with --from-git, copied from git')
    p.add_argument('--from-git',action='store_true',help='take emu/pce bytes from --revision instead of --source')
    p.add_argument('--poll-engine',type=int,choices=(0,1),default=1,help='POLL-ENGINE value (0 is the source default/adopted, 1 is the recorded OFF baseline)')
    p.add_argument('--pong',type=Path,default=ROOT/'build/homebrew-research/freem_pong/bin/freempong.pce')
    p.add_argument('--sigma',default='sigma')
    p.add_argument('--output',type=Path,default=ROOT/'build/steady-components')
    p.add_argument('--frames',type=int,default=60)
    p.add_argument('--runs',type=int,default=3)
    p.add_argument('--warmup',type=int,default=10)
    p.add_argument('--profile-frames',type=int,default=1,help='frames counted after warmup in the profile delta')
    p.add_argument('--profile-only',action='store_true')
    p.add_argument('--timing-only',action='store_true')
    args=p.parse_args()
    if min(args.frames,args.runs)<1 or args.warmup<0: p.error('invalid counts')
    out=args.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    source=out/'source'; core=args.source.resolve()/'emu/pce'
    names=subprocess.check_output(['git','ls-tree','-r','--name-only',args.revision,'emu/pce'],cwd=ROOT,text=True).splitlines()
    expected={Path(n).name:subprocess.check_output(['git','show',args.revision+':'+n],cwd=ROOT) for n in names}
    originals=expected if args.from_git else {x.name:x.read_bytes() for x in core.glob('*.fs')}
    if originals!=expected: raise AssertionError('fixed source is not '+args.revision)
    for name,data in originals.items():
        target=source/'emu/pce'/name; target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists() and target.read_bytes()!=data: raise AssertionError('output source changed')
        target.write_bytes(data)
    sys.path.insert(0,str(ROOT/'tools'))
    spec=importlib.util.spec_from_file_location('bench',ROOT/'tools/benchmark.py')
    bench=importlib.util.module_from_spec(spec);spec.loader.exec_module(bench);bench.ROOT=source
    sigma=Path(shutil.which(args.sigma) or args.sigma).resolve()
    path=out/'report.json'
    report=json.loads(path.read_text()) if path.exists() else {
        'source_root':'git:'+args.revision if args.from_git else str(args.source.resolve()),'source_revision':args.revision,
        'source_sha256':{name:sha(data) for name,data in originals.items()},
        'sigma_path':str(sigma),'sigma_sha256':sha(sigma.read_bytes()),'platform':platform.platform(),
        'frames':args.frames,'runs':args.runs,'warmup':args.warmup,
        'runtime_modes':{'FRAME-ENGINE':0,'WAIT-ENGINE':0,'POLL-ENGINE':args.poll_engine,'RENDER-FAST':1,'ST-ENABLED':0},
        'timing_scope':'normal inline-enabled headless core; each diagnostic variant warms up with itself; no window/host audio',
        'profile_frames':args.profile_frames,
        'profile_scope':'separate --profile, inline disabled; warmup+profile_frames minus warmup-only operation/call deltas, not timing',
        'workloads':{}}
    def script(variant,rom,frames):
        text=bench.script(variant,rom,frames)
        text=text.replace("RESET ' DRAIN IS PCM-FULL", f"RESET ' DRAIN IS PCM-FULL 0 FRAME-ENGINE ! 0 WAIT-ENGINE ! {args.poll_engine} POLL-ENGINE ! 1 RENDER-FAST ! 0 ST-ENABLED !",1)
        text=text.replace(': MEASURE\n',f': WARM {args.warmup} 0 ?DO RUN-FRAME DRAIN LOOP ; WARM\n: MEASURE\n',1)
        return text.replace(f' {frames} 0 DO RUN-FRAME DRAIN LOOP',f' {frames} 0 ?DO RUN-FRAME DRAIN LOOP',1)
    def invoke(folder,label,text,profile=False):
        driver=folder/(label+'.fs');driver.write_text(text)
        run=subprocess.run([str(sigma),*(['--profile'] if profile else []),str(driver)],cwd=source,capture_output=True,text=True,timeout=120)
        (folder/(label+'.stdout')).write_text(run.stdout);(folder/(label+'.stderr')).write_text(run.stderr)
        if run.returncode: raise RuntimeError(run.stdout+run.stderr)
        line=next(x for x in run.stdout.splitlines() if x.startswith('BENCH '))
        values=list(map(int,line.split()[1:]))
        if len(values)!=12 or values[-1]!=0: raise AssertionError('invalid state/stack')
        entries={}
        if profile:
            for line in run.stderr.splitlines():
                m=re.match(r'\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+)',line)
                if m:
                    calls,own,total,word,_=m.groups();entries[word]={'calls':int(calls),'self':int(own),'total':int(total)}
            if not entries: raise AssertionError('empty profile')
        return values,entries
    images=[('demo',bench.make_demo()),('six-waves',bench.make_audio_demo('wave')),('freem-pong',args.pong.resolve().read_bytes())]
    for name,image in images:
        folder=out/name;folder.mkdir(exist_ok=True)
        rom=folder/(name+'.pce');rom.write_bytes(image)
        work=report['workloads'].setdefault(name,{'rom_sha256':sha(image),'rom_bytes':len(image),'variants':{}})
        if not args.profile_only:
            full=None
            for variant in bench.VARIANTS:
                seconds=[]; states=[]
                for i in range(args.runs):
                    values,_=invoke(folder,variant+'-'+str(i),script(variant,rom,args.frames))
                    seconds.append(values[0]/1e6);states.append(values[1:])
                if any(s!=states[0] for s in states):raise AssertionError('nondeterministic '+name+'/'+variant)
                if full is None:full=states[0]
                median=statistics.median(seconds)
                work['variants'][variant]={'seconds':seconds,'median_seconds':median,'fps':args.frames/median,
                    'end_state':states[0],'cpu_matches_full':states[0][:9]==full[:9]}
                print(name,variant,seconds,flush=True)
                path.write_text(json.dumps(report,indent=2)+'\n')
        if not args.timing_only:
            base,before=invoke(folder,'profile-warmup',script('full',rom,0),True)
            end,after=invoke(folder,'profile-one-more',script('full',rom,args.profile_frames),True)
            control,_=invoke(folder,'profile-state-control',script('full',rom,args.profile_frames))
            if end[1:]!=control[1:]:raise AssertionError('profile changed emulated end state')
            delta=[]
            for word in set(before)|set(after):
                a=before.get(word,{});b=after.get(word,{})
                item={'word':word,**{k:b.get(k,0)-a.get(k,0) for k in ['calls','self','total']}}
                if any(item[k] for k in ['calls','self','total']):delta.append(item)
            work['profile_delta']=sorted(delta,key=lambda x:x['self'],reverse=True)
            work['profile_boundary_states']={'warmup':base[1:],'one_more':end[1:]}
            print(name,'steady profile delta recorded',flush=True)
            path.write_text(json.dumps(report,indent=2)+'\n')
    report['measurement_tool_sha256']=sha(Path(__file__).read_bytes())
    report['benchmark_tool_sha256']=sha((ROOT/'tools/benchmark.py').read_bytes())
    path.write_text(json.dumps(report,indent=2)+'\n')
    print(path)

if __name__=='__main__':main()
