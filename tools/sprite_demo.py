#!/usr/bin/env python3
"""Original HuCard sprite matrix: heights by row, flips by column."""
import argparse
from pathlib import Path
from demo import Assembler


def make_sprite_demo(wide=False):
    a=Assembler(); a.emit(0x78,0xd8,0xd4)
    a.lda(0xff); a.emit(0x53,1); a.lda(0xf8); a.emit(0x53,2)
    a.emit(0xa2,0xff,0x9a)
    a.vdc(5,0); a.vdc(9,0); a.vdc(10,0x0202); a.vdc(11,31)
    a.vdc(12,0x0f02); a.vdc(13,239); a.vdc(14,3)
    a.store(0x0402,0); a.store(0x0403,0); a.transfer('palette',0x0404,1024)
    a.vdc(0,0x4000); a.emit(3,2); a.transfer('patterns',2,1024)
    a.vdc(0,0x6000); a.emit(3,2); a.transfer('satb',2,512)
    a.vdc(19,0x6000); a.vdc(15,0x10); a.vdc(5,64)
    a.emit(0x80,0xfe)
    a.label('palette')
    for index in range(512):
        color=index-304
        if 1<=color<=15:
            a.word(((color>>1)&7)<<6 | (color&7)<<3 | ((color*3)&7))
        else: a.word(0)
    a.label('patterns')
    for tile in range(8):
        for plane in range(4):
            for y in range(16):
                bits=0
                for x in range(16):
                    color=(tile+1+2*(y//4)+x//4)%16
                    if color&(1<<plane): bits|=1<<(15-x)
                a.word(bits)
    a.label('satb')
    for row in range(3):
        for flip in range(4):
            a.word(64+16+72*row); a.word(32+8+64*flip); a.word(0xfa0f)
            a.word(131 | (row<<12) | (256 if wide else 0) |
                   (2048 if flip&1 else 0) | (32768 if flip&2 else 0))
    for _ in range(256-48): a.word(0)
    return a.finish()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',nargs='?',type=Path)
    parser.add_argument('--wide',action='store_true',help='32-pixel rather than 16-pixel sprites')
    args=parser.parse_args()
    path=args.output or Path('build/sprites-'+('32' if args.wide else '16')+'.pce')
    path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(make_sprite_demo(args.wide)); print(path)
