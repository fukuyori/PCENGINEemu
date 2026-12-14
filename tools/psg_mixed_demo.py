#!/usr/bin/env python3
"""Original DDA/noise/LFO interaction ROMs, with defined nonzero frequencies."""
import argparse
from pathlib import Path
from demo import Assembler

MODES=('noise-winner','lfo-source','lfo-source-dda','lfo-trigger-1','lfo-trigger-2','lfo-trigger-3','noise-free-run')


def make_psg_mixed_demo(mode='noise-winner',phase=0):
    if mode not in MODES or phase not in range(6):raise ValueError((mode,phase))
    a=Assembler();a.emit(0x78,0xD8,0xD4)
    a.lda(255);a.emit(0x53,1);a.lda(248);a.emit(0x53,2);a.emit(0xA2,255,0x9A)
    def write(r,v):a.store(0x0800+r,v)
    def delay(n):a.emit(*([0xEA]*n))
    def wave(ch,freq,factor,seed,balance):
        write(0,ch);write(4,64);write(4,0)
        for i in range(32):write(6,(i*factor+seed)%32)
        write(2,freq&255);write(3,freq>>8);write(5,balance);write(4,159)
    write(1,255)
    if mode=='noise-winner':
        wave(4,11,7,3,255)
        write(4,223);write(6,7);delay(500+phase)
        write(7,158);delay(1000);write(6,29);delay(1000)
        write(7,156);delay(800);write(7,30);delay(500)
        write(4,31);delay(300);write(4,223);write(6,12);delay(500)
    elif mode=='noise-free-run':
        wave(4,11,7,3,240);write(7,158)
        wave(5,11,7,3,15);write(7,158)
        delay(400+phase);write(0,4);write(4,31);delay(1500)
        write(4,159);delay(300);write(7,30);delay(1500)
        write(7,158);delay(300)
    else:
        carrier=64 if mode=='lfo-source-dda' else 512 if mode.startswith('lfo-trigger') else 128
        wave(0,carrier,3,1,240);wave(1,7,5,2,15)
        write(8,3)
        depth=int(mode[-1]) if mode.startswith('lfo-trigger') else 1
        write(9,128|depth);delay(501+phase);write(9,depth)
        if mode=='lfo-source':
            delay(503);write(4,31);delay(901);write(4,159);delay(509)
            write(9,0);delay(307)
        elif mode=='lfo-source-dda':
            delay(503);write(4,223);write(6,0);delay(503)
            write(6,16);delay(509);write(6,31);delay(511)
            write(4,159);delay(513);write(9,0);delay(307)
        else:
            delay(503);write(9,128|depth);write(9,depth);write(4,31)
            delay(901);write(4,159);delay(509)
            write(9,128|depth);delay(511);write(9,depth);delay(513)
            write(9,0);delay(307)
    a.store(0x2000,0xA5);a.emit(0x80,0xFE)
    return a.finish()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=MODES,default='noise-winner')
    p.add_argument('--phase',type=int,choices=range(6),default=0)
    p.add_argument('output',type=Path)
    args=p.parse_args();args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_bytes(make_psg_mixed_demo(args.mode,args.phase));print(args.output)
