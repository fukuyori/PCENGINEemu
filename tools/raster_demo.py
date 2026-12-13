#!/usr/bin/env python3
"""Original HuCard: split the background with an IRQ1-driven BYR write."""
import argparse
from pathlib import Path
from demo import Assembler


def make_raster_demo():
    a=Assembler(); a.emit(0x78,0xd8,0xd4)  # SEI, CLD, CSH
    a.lda(0xff); a.emit(0x53,1); a.lda(0xf8); a.emit(0x53,2)
    a.emit(0xa2,0xff,0x9a)
    a.vdc(5,0); a.vdc(9,0); a.vdc(10,0x0202)
    a.vdc(11,7); a.vdc(12,0x0f02); a.vdc(13,31); a.vdc(14,3)
    a.vdc(7,0); a.vdc(8,0)
    a.store(0x0402,0); a.store(0x0403,0)
    a.transfer('palette',0x0404,10)
    a.vdc(0,0); a.emit(3,2); a.transfer('bat',2,2048)
    a.vdc(0,0x1000); a.emit(3,2); a.transfer('patterns',2,128)
    a.vdc(6,80)  # RCR 64 is the preceding line; 80 is visible line 15.
    a.store(0x1402,5)  # Enable IRQ1, mask IRQ2 and timer.
    a.lda(0); a.emit(0x85,0)
    a.vdc(5,0x84)  # Background + raster IRQ.
    a.addr(0xad,0)  # Acknowledge status from initialization.
    a.emit(0x58,0x80,0xfe)  # CLI; BRA to itself until IRQ1.
    a.label('irq')
    a.emit(0x48)  # PHA
    a.vdc(8,0)   # Restart the vertical background counter.
    a.emit(0xe6,0)  # Count IRQs in zero page.
    a.addr(0xad,0); a.emit(0x68,0x40)  # Ack; PLA; RTI.
    a.label('palette')
    for color in [0,0x038,0x1c0,0x007,0x1f8]: a.word(color)
    a.label('bat')
    for y in range(32):
        for _ in range(32): a.word(0x100+y%4)
    a.label('patterns')
    for color in range(1,5):
        for _ in range(8): a.word((255 if color&1 else 0) | (0xff00 if color&2 else 0))
        for _ in range(8): a.word((255 if color&4 else 0) | (0xff00 if color&8 else 0))
    image=a.finish()
    image[0x1ff8:0x1ffa]=a.labels['irq'].to_bytes(2,'little')
    return image


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',nargs='?',default='build/raster.pce')
    path=Path(parser.parse_args().output)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(make_raster_demo()); print(path)
