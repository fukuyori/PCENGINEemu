#!/usr/bin/env python3
"""Independent per-clock state/PCM checks and discriminating PSG policy controls."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from psg_mixed_demo import MODES,make_psg_mixed_demo
spec=importlib.util.spec_from_file_location('psg_transitions',ROOT/'tests/psg-transitions.py')
pt=importlib.util.module_from_spec(spec);spec.loader.exec_module(pt)
audio=pt.audio


def expected_writes(mode):
    def wave(ch,freq,mul,seed,balance):
        return ([(0,ch),(4,64),(4,0)]+[(6,(mul*i+seed)%32) for i in range(32)]
                +[(2,freq&255),(3,freq>>8),(5,balance),(4,159)])
    if mode=='noise-winner':
        return [(1,255)]+wave(4,11,7,3,255)+[(4,223),(6,7),(7,158),(6,29),(7,156),(7,30),(4,31),(4,223),(6,12)]
    if mode=='noise-free-run':
        return ([(1,255)]+wave(4,11,7,3,240)+[(7,158)]+wave(5,11,7,3,15)+[(7,158)]
                +[(0,4),(4,31),(4,159),(7,30),(7,158)])
    freq=64 if mode=='lfo-source-dda' else 512 if mode.startswith('lfo-trigger') else 128
    depth=int(mode[-1]) if mode.startswith('lfo-trigger') else 1
    head=[(1,255)]+wave(0,freq,3,1,240)+wave(1,7,5,2,15)+[(8,3),(9,128|depth),(9,depth)]
    if mode=='lfo-source':return head+[(4,31),(4,159),(9,0)]
    if mode=='lfo-source-dda':return head+[(4,223),(6,0),(6,16),(6,31),(4,159),(9,0)]
    return head+[(9,128|depth),(9,depth),(4,31),(4,159),(9,128|depth),(9,depth),(9,0)]


class Alternative(audio.Reference):
    """Deliberately different policies; used only to prove fixture discrimination."""
    def __init__(self,policy):
        super().__init__();self.policy=policy

    def active_lfo(self):
        if self.policy=='ignore-source-on':
            return bool(self.lfo_control&3 and not self.lfo_control&128 and self.reg[0][4]&128)
        return super().active_lfo()

    def period(self,ch):
        if self.policy=='dda-modulates' and ch==0 and self.active_lfo() and self.reg[1][4]&64:
            return ((self.base_period(0)+(self.reg[1][6]-16)*[0,1,4,16][self.lfo_control&3])&4095) or 4096
        return super().period(ch)

    def clock(self):
        saved={}
        if self.policy=='pause-noise':
            for ch in (4,5):
                if not self.reg[ch][4]&128 or not self.reg[ch][7]&128:
                    saved[ch]=(self.noise_timer[ch],self.seed[ch],self.noise_out[ch])
        super().clock()
        for ch,values in saved.items():self.noise_timer[ch],self.seed[ch],self.noise_out[ch]=values

    def write(self,reg,value):
        if self.policy=='ignore-trigger' and reg==9:value&=127
        super().write(reg,value)

    def sample(self):
        if self.policy not in ('dda-priority','source-muted'):
            return super().sample()
        output=[]
        for shift in (4,0):
            total=0
            for ch in range(6):
                ctrl=self.reg[ch][4]
                if not ctrl&128 or (self.policy=='source-muted' and ch==1 and self.active_lfo()):continue
                if self.policy=='dda-priority' and ctrl&64:data=self.reg[ch][6]
                elif ch>=4 and self.reg[ch][7]&128:data=self.noise_out[ch]
                elif ctrl&64:data=self.reg[ch][6]
                else:data=self.wave[ch][self.pos[ch]]
                attenuation=31-audio.LEVELS[self.balance>>shift&15]+31-(ctrl&31)+31-audio.LEVELS[self.reg[ch][5]>>shift&15]
                total+=(data-16)*audio.GAINS[min(31,attenuation)]//32
            output.append(max(-32768,min(32767,total)))
        self.pcm+=struct.pack('<hh',*output);self.samples+=1
        self.next_sample=((self.samples+1)*audio.MASTER+audio.RATE-1)//audio.RATE


def policies(mode):
    if mode=='noise-winner':return ['dda-priority']
    if mode=='noise-free-run':return ['pause-noise']
    if mode=='lfo-source':return ['source-muted']
    if mode=='lfo-source-dda':return ['dda-modulates']
    return ['ignore-trigger','ignore-source-on']


def defined_frequencies(model):
    for ch in range(6):
        ctrl=model.reg[ch][4]
        if ctrl&128 and not ctrl&64 and not (ch>=4 and model.reg[ch][7]&128):
            if not (model.reg[ch][2]+256*model.reg[ch][3]):raise AssertionError('active wave frequency zero')
    if model.active_lfo():
        raw=(model.base_period(0)+(model.wave[1][model.pos[1]]-16)*[0,1,4,16][model.lfo_control&3])&4095
        if raw==0:raise AssertionError('undefined zero LFO-modulated wave frequency')
    for ch in (4,5):
        if model.reg[ch][7]&31==31:raise AssertionError('undefined noise frequency used')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT);p.add_argument('--sigma',default='sigma')
    p.add_argument('--mode',choices=MODES,action='append');p.add_argument('--phase',type=int,choices=range(6),action='append')
    p.add_argument('--output',type=Path,default=ROOT/'build/psg-mixed')
    p.add_argument('--gain-cache',action='store_true')
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    source=args.source.resolve()
    hashes=lambda root:{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root/'emu/pce').glob('*.fs'))}
    initial=hashes(source)
    for label,traced in [('control',False),('trace',True)]:
        pt.freeze(source,out/label,traced)
        if initial!=hashes(source) or (not traced and initial!=hashes(out/label)):
            raise RuntimeError('source changed during freeze')
    sigma=Path(shutil.which(args.sigma) or args.sigma).resolve()
    report={'scope':'selected digital DDA/noise/LFO policies, not hardware or analog validation', 'gain_cache':args.gain_cache,
            'source_sha256':initial,'instrumented_sha256':hashes(out/'trace'),
            'sigma_sha256':hashlib.sha256(sigma.read_bytes()).hexdigest(),
            'oracle_sha256':hashlib.sha256((ROOT/'tests/audio.py').read_bytes()).hexdigest(),
            'trace_harness_sha256':hashlib.sha256((ROOT/'tests/psg-transitions.py').read_bytes()).hexdigest(),
            'test_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'generator_sha256':hashlib.sha256((ROOT/'tools/psg_mixed_demo.py').read_bytes()).hexdigest(),'cases':[]}
    for mode in args.mode or MODES:
        for phase in args.phase or [0,1,5]:
            name=mode+'-'+str(phase);rom=out/(name+'.pce');rom.write_bytes(make_psg_mixed_demo(mode,phase))
            _,control,raw=pt.run(out/'control',out/(name+'-control'),rom,args.sigma,False,args.gain_cache)
            writes,final,pcm=pt.run(out/'trace',out/(name+'-trace'),rom,args.sigma,True,args.gain_cache)
            if control!=final or raw!=pcm:raise AssertionError(name+': trace changed state or PCM')
            if [(w[4],w[5]) for w in writes]!=expected_writes(mode):raise AssertionError(name+': CPU register sequence differs')
            model=audio.Reference();alternatives={p:Alternative(p) for p in policies(mode)}
            observations=[];equal_noise=0;held=0;source_off=0;both_noise_dda=0;source_dda=0
            for i,w in enumerate(writes):
                master,cycles,pc,line,reg,val=w[:6]
                if master<model.time or master%1365!=line:raise AssertionError((name,'write clock',w[:6]))
                for machine in [model,*alternatives.values()]:
                    machine.advance(master-machine.time);machine.write(reg,val)
                defined_frequencies(model)
                expected=pt.wanted_state(model)
                if w[6:]!=expected:
                    at=next((i for i,(a,b) in enumerate(zip(w[6:],expected)) if a!=b),min(len(w[6:]),len(expected)))
                    raise AssertionError((name,'write state',i,master,reg,val,at,w[6:][at:at+1],expected[at:at+1]))
                if mode=='noise-free-run' and model.reg[4][7]&31==30 and model.reg[5][7]&31==30:
                    if (model.seed[4],model.noise_timer[4],model.noise_out[4])!=(model.seed[5],model.noise_timer[5],model.noise_out[5]):
                        raise AssertionError('muted/NE-disabled noise lost its shared free-running phase')
                    equal_noise+=1
                if model.lfo_control&128:
                    if model.pos[1]!=0:raise AssertionError('held trigger advanced source position')
                    held+=1
                if model.lfo_control&3 and not model.lfo_control&128 and not model.reg[1][4]&128:
                    if model.active_lfo():raise AssertionError('LFO stayed active without source ON')
                    source_off+=1
                if model.reg[4][4]&64 and model.reg[4][7]&128:both_noise_dda+=1
                if model.active_lfo() and model.reg[1][4]&64:source_dda+=1
                observations.append({'master':master,'cycles':cycles,'pc':pc,'phase':line,'reg':reg,'value':val,
                   'position':model.pos.copy(),'wave_timer':model.timer.copy(),
                   'noise_timer':model.noise_timer[4:],'seed':model.seed[4:],'noise_out':model.noise_out[4:],
                   'control':[r[4] for r in model.reg],'lfo_control':model.lfo_control})
            for machine in [model,*alternatives.values()]:machine.advance(final[0]-machine.time)
            if final[3:]!=pt.wanted_state(model) or pcm!=model.pcm:
                raise AssertionError((name,'final state/PCM',len(pcm),len(model.pcm)))
            contrasts={policy:sum(pcm[i:i+4]!=other.pcm[i:i+4] for i in range(0,len(pcm),4)) for policy,other in alternatives.items()}
            if any(n==0 for n in contrasts.values()):raise AssertionError((name,'fixture cannot distinguish policy',contrasts))
            report['cases'].append({'name':name,'mode':mode,'nop_phase':phase,'samples':model.samples,
                'writes':len(writes),'rom_sha256':hashlib.sha256(rom.read_bytes()).hexdigest(),
                'pcm_sha256':hashlib.sha256(pcm).hexdigest(),'contrasting_frames':contrasts,
                'coverage':{'noise_equal_phase':equal_noise,'trigger_held':held,'source_off':source_off,
                            'noise_and_dda':both_noise_dda,'source_dda':source_dda},'observations':observations})
            print(name,len(writes),'writes,',model.samples,'PCM frames, contrasts',contrasts,flush=True)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(report['cases']),'mixed PSG cases passed')


if __name__=='__main__':main()
