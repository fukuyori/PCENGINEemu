#!/usr/bin/env python3
"""Original HuCards for horizontal/vertical register and frame-length observations."""
import argparse
from pathlib import Path
from demo import Assembler

MODES=('static-262','static-263','horizontal','horizontal-width','vertical','frame-lines')
COLORS=(0x049,0x038,0x1C0,0x007,0x1F8)


def make_video_geometry_demo(mode='static-262',divisor=4):
    if mode not in MODES or divisor not in (2,3,4):raise ValueError((mode,divisor))
    a=Assembler();a.emit(0x78,0xD8,0xD4)
    a.lda(255);a.emit(0x53,1);a.lda(248);a.emit(0x53,2);a.emit(0xA2,255,0x9A)
    dcc={4:0,3:1,2:2}[divisor]
    a.store(0x0400,dcc|(4 if mode=='static-263' else 0))
    for reg,value in [(5,0),(9,0),(10,0x0202),(11,0x0307),(12,0x0F02),(13,31),(14,3),(7,0),(8,0)]:
        a.vdc(reg,value)
    a.store(0x0402,0);a.store(0x0403,0);a.transfer('palette',0x0404,len(COLORS)*2)
    a.vdc(0,0);a.emit(3,2);a.transfer('bat',2,2048)
    a.vdc(0,0x1000);a.emit(3,2);a.transfer('tiles',2,128)
    a.store(0x2000,0);a.store(0x2001,0);a.store(0x2002,0)
    if mode.startswith('static'):
        a.vdc(5,128);a.emit(0x80,0xFE)
    else:
        a.vdc(6,80);a.store(0x1402,5);a.vdc(5,0x8C)
        a.addr(0xAD,0);a.emit(0x58,0x80,0xFE)
        a.label('irq');a.emit(0x48);a.addr(0xAD,0);a.addr(0x8D,0x2001)
        a.emit(0x29,32);a.branch(0xF0,'raster')
        a.addr(0xEE,0x2000);a.emit(0x68,0x40)
        a.label('raster');a.addr(0xAD,0x2002);a.branch(0xF0,'mutate');a.emit(0x68,0x40)
        a.label('mutate')
        # Write after the original 64-dot display. No equal-boundary hardware claim.
        a.emit(*([0xEA]*150))
        if mode=='horizontal':
            a.vdc(10,0x0402);a.vdc(11,0x0507)
        elif mode=='horizontal-width':
            a.vdc(11,0x030F)
        elif mode=='vertical':
            a.vdc(12,0x1F02);a.vdc(13,47);a.vdc(14,7)
        else:a.store(0x0400,dcc|4)
        a.store(0x2002,0xA5)
        a.label('return');a.emit(0x68,0x40)
    a.label('palette')
    for c in COLORS:a.word(c)
    a.label('bat')
    for y in range(32):
        for x in range(32):a.word(0x100+(x+y)%4)
    a.label('tiles')
    for color in range(1,5):
        for _ in range(8):a.word((255 if color&1 else 0)|(0xFF00 if color&2 else 0))
        for _ in range(8):a.word((255 if color&4 else 0)|(0xFF00 if color&8 else 0))
    image=a.finish()
    if not mode.startswith('static'):image[0x1FF8:0x1FFA]=a.labels['irq'].to_bytes(2,'little')
    return image


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=MODES,default='static-262')
    p.add_argument('--divisor',type=int,choices=(2,3,4),default=4)
    p.add_argument('output',type=Path)
    args=p.parse_args();args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_bytes(make_video_geometry_demo(args.mode,args.divisor));print(args.output)
