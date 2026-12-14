#!/usr/bin/env python3
"""Compare raw PSG PCM with a slow, per-clock reference model.

The Forth engine skips timer events in bulk. This oracle advances one oscillator
clock at a time, and samples at exact rational master-clock deadlines. It checks
our digital model, not an analog recording from a physical chip.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
ROOT=Path(__file__).resolve().parents[1]
MASTER=21477270
RATE=48000
LEVELS=[0,3,5,7,9,11,13,15,16,19,21,23,25,27,29,31]
GAINS=[round(8192*10**(-1.5*i/20)) for i in range(31)]+[0]


class Reference:
    def __init__(self):
        self.reg=[[0]*8 for _ in range(6)]
        self.wave=[[0]*32 for _ in range(6)]
        self.pos=[0]*6; self.timer=[0]*6
        self.noise_timer=[1]*6; self.seed=[1]*6; self.noise_out=[0]*6
        self.channel=0; self.balance=0; self.lfo_frequency=0; self.lfo_control=0
        self.time=0; self.next_clock=6; self.next_sample=(MASTER+RATE-1)//RATE
        self.samples=0; self.pcm=bytearray()

    def active_lfo(self):
        return (self.lfo_control&3)!=0 and (self.lfo_control&128)==0 and all(self.reg[i][4]&128 for i in [0,1])

    def base_period(self,ch): return (self.reg[ch][2]+256*self.reg[ch][3]) or 4096

    def period(self,ch):
        p=self.base_period(ch)
        if self.active_lfo():
            if ch==0: p=((p+(self.wave[1][self.pos[1]]-16)*[0,1,4,16][self.lfo_control&3])&4095) or 4096
            if ch==1: p*=self.lfo_frequency or 256
        return p

    def clock(self):
        for ch in [4,5]:
            self.noise_timer[ch]-=1
            if self.noise_timer[ch]==0:
                period=31-(self.reg[ch][7]&31)
                self.noise_timer[ch]=period*64 if period else 32
                bits=self.seed[ch]
                self.noise_out[ch]=31 if bits&1 else 0
                feedback=sum((bits>>i)&1 for i in [0,1,11,12,17])%2
                self.seed[ch]=(bits>>1)|(feedback<<17)
        for ch in range(6):
            control=self.reg[ch][4]
            if not control&128 or control&64: continue
            if ch>=4 and self.reg[ch][7]&128: continue
            if ch==1 and self.lfo_control&128 and self.lfo_control&3: continue
            self.timer[ch]-=1
            if self.timer[ch]==0:
                self.pos[ch]=(self.pos[ch]+1)%32
                self.timer[ch]=self.period(ch)

    def sample(self):
        output=[]
        for shift in [4,0]:
            total=0
            for ch in range(6):
                ctrl=self.reg[ch][4]
                if not ctrl&128: continue
                if ch>=4 and self.reg[ch][7]&128: data=self.noise_out[ch]
                elif ctrl&64: data=self.reg[ch][6]
                else: data=self.wave[ch][self.pos[ch]]
                attenuation=(31-LEVELS[(self.balance>>shift)&15])+(31-(ctrl&31))+(31-LEVELS[(self.reg[ch][5]>>shift)&15])
                total+=(data-16)*GAINS[min(31,attenuation)]//32
            output.append(max(-32768,min(32767,total)))
        self.pcm+=struct.pack('<hh',*output)
        self.samples+=1
        self.next_sample=((self.samples+1)*MASTER+RATE-1)//RATE

    def advance(self,ticks):
        end=self.time+ticks
        while min(self.next_clock,self.next_sample)<=end:
            at=min(self.next_clock,self.next_sample)
            if self.next_clock==at: self.clock(); self.next_clock+=6
            if self.next_sample==at: self.sample()
        self.time=end

    def write(self,reg,value):
        value&=255
        if reg==0: self.channel=value&7; return
        if reg==1: self.balance=value; return
        if reg==8: self.lfo_frequency=value; return
        if reg==9:
            self.lfo_control=value
            if value&128:
                self.pos[1]=0; self.timer[1]=self.base_period(1)*(self.lfo_frequency or 256)
            return
        ch=self.channel
        if ch>=6: return
        if reg in [2,5]: self.reg[ch][reg]=value
        elif reg==3: self.reg[ch][3]=value&15
        elif reg==4:
            old=self.reg[ch][4]; self.reg[ch][4]=value
            if value&64 or (old&64 and not value&64): self.pos[ch]=0
            if (old^value)&128: self.timer[ch]=self.period(ch)
        elif reg==6:
            if self.reg[ch][4]&64: self.reg[ch][6]=value&31
            else:
                self.wave[ch][self.pos[ch]]=value&31
                if not self.reg[ch][4]&128: self.pos[ch]=(self.pos[ch]+1)%32
        elif reg==7 and ch>=4: self.reg[ch][7]=value&159


def cases():
    all_cases={}
    def wave_setup(ch,period,data,volume=31,balance=255):
        return [(0,0,ch),(0,4,64),(0,4,0)]+[(0,6,x) for x in data]+[(0,2,period&255),(0,3,period>>8),(0,5,balance),(0,4,128|volume)]
    all_cases['six-waves']=[(0,1,255)]
    for ch,period in enumerate([1,2,37,127,4095,0]):
        all_cases['six-waves']+=wave_setup(ch,period,[(i*(ch+1))%32 for i in range(32)],31-ch*2,[240,15,136,254,239,255][ch])
    all_cases['six-waves'] += [(100001,2,9),(1531,0,6),(910,4,255),(1601,1,136),(120007,None,0)]
    all_cases['live-wave']=wave_setup(0,128,list(range(32)))+[(0,1,255),(1200,6,31),(77,6,0),(5009,2,17),(211,6,5),(601,4,0),(23,6,28),(0,4,159),(120007,None,0)]
    all_cases['dda']=[(0,1,255),(0,5,240),(0,4,223)]
    for i,value in enumerate([0,31,16,5,29,7,12,1]): all_cases['dda'].append((103+i*13,6,value))
    all_cases['dda'] += [(731,4,0),(0,6,3),(131,4,223),(0,5,15),(100007,None,0)]
    all_cases['noise']=[(0,1,255)]
    for ch in [4,5]:
        all_cases['noise']+=wave_setup(ch,11,list(range(32)),31,240 if ch==4 else 15)
        all_cases['noise'] += [(0,7,159 if ch==4 else 128)]
    all_cases['noise'] += [(100001,0,4),(3,4,0),(30001,7,158),(1001,4,159),(160007,0,5),(0,7,129),(90001,None,0)]
    for mode in [1,2,3]:
        events=[(0,1,255)]+wave_setup(0,[128,64,256][mode-1],list(range(32)),31)
        events+=wave_setup(1,7,[(i*7)%32 for i in range(32)],24)
        events += [(0,8,5),(0,9,128|mode),(199,9,mode),(180001,8,0),(12001,9,128|mode),(12001,9,mode),(30001,None,0)]
        all_cases['lfo-'+str(mode)]=events
    all_cases['lfo-zero-wrap']=[(0,1,255)]+wave_setup(0,16,list(range(32)))+wave_setup(1,5,[0]*32,0)
    all_cases['lfo-zero-wrap'] += [(0,9,1),(170001,None,0),(0,0,1),(0,4,0),(20001,None,0)]
    sweep=[(0,1,255),(0,5,255),(0,4,223),(0,6,31)]
    for master in range(16):
        for channel in range(16):
            sweep.extend([(0,1,master*16+(15-master)),(0,5,channel*16+(15-channel))])
            for amplitude in range(32):
                sweep.extend([(0,4,192|amplitude),(0,6,31 if amplitude%2==0 else 0),(448,None,0)])
    all_cases['balance-sweep']=sweep
    rng=random.Random(6280)
    events=[]
    for _ in range(600):
        reg=rng.choice([0,1,2,3,4,5,6,7,8,9]); value=rng.randrange(256)
        events.append((rng.randrange(901),reg,value))
    events.append((30001,None,0)); all_cases['register-trace']=events
    return all_cases


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--sigma',default='sigma')
    parser.add_argument('--source',type=Path,default=ROOT)
    parser.add_argument('--output',type=Path,default=ROOT/'build/audio')
    parser.add_argument('--gain-cache',action='store_true');args=parser.parse_args()
    out=args.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    report=[]
    for name,events in cases().items():
        model=Reference()
        code=['INCLUDE emu/pce/pce.fs ALSO PCE PSG-RESET']
        if args.gain_cache:code.append('1 PSG-GAIN-CACHE !')
        for ticks,reg,value in events:
            model.advance(ticks)
            if ticks: code.append(f'{ticks} AUDIO-TICK')
            if reg is not None:
                model.write(reg,value); code.append(f'{value} {reg} PSG-WRITE')
        pcm=out/(name+'.pcm'); script=out/(name+'.fs')
        code.extend(['PSG-SYNC',f'S" {pcm}" W/O BIN CREATE-FILE THROW',
                     'DUP >R PCM-DATA PCM-SIZE @ ROT WRITE-FILE THROW R> CLOSE-FILE THROW','BYE'])
        script.write_text('\n'.join(code)+'\n')
        subprocess.run([args.sigma,str(script)],cwd=args.source.resolve(),check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=30)
        actual=pcm.read_bytes(); expected=bytes(model.pcm)
        if actual!=expected:
            at=next((i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b),min(len(actual),len(expected)))
            raise AssertionError(f'{name}: mismatch near stereo frame {at//4}; sizes {len(actual)} / {len(expected)}')
        item={'case':name,'samples':model.samples,'master_ticks':model.time,'gain_cache':args.gain_cache,'pcm_sha256':hashlib.sha256(actual).hexdigest()}
        report.append(item); print(name,':',model.samples,'stereo frames matched')
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(sum(x['samples'] for x in report),'stereo frames matched in',len(report),'cases')


if __name__=='__main__': main()
