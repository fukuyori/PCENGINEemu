#!/usr/bin/env python3
"""Original HuCards for static MWR background and sprite plane selection."""
import argparse
from pathlib import Path
from demo import Assembler

MODES = ('bg-cg0', 'bg-cg1', 'sp-pair0', 'sp-pair1')
PALETTE = (0, 0x038, 0x1C0, 0x007, 0x1FF, 0x1C7, 0x03F, 0x1F8,
           0x092, 0x124, 0x16D, 0x0DB, 0x1B6, 0x049, 0x0E4, 0x11B)


def make_modes_demo(mode='bg-cg0'):
    if mode not in MODES:
        raise ValueError(mode)
    background = mode.startswith('bg-')
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4)
    a.lda(0xFF); a.emit(0x53, 1)
    a.lda(0xF8); a.emit(0x53, 2)
    a.emit(0xA2, 0xFF, 0x9A)
    mwr = (3 | (128 if mode == 'bg-cg1' else 0)) if background else 4
    for reg, value in [(5, 0), (9, mwr), (10, 0x0202), (11, 7),
                       (12, 0x0F02), (13, 31), (14, 3), (7, 0), (8, 0)]:
        a.vdc(reg, value)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.transfer('palette', 0x0404, 1024)
    if background:
        a.vdc(0, 0); a.emit(3, 2); a.transfer('bat', 2, 2048)
        a.vdc(0, 0x1000); a.emit(3, 2); a.transfer('patterns', 2, 64)
        a.vdc(5, 128)
    else:
        a.vdc(0, 0x4000); a.emit(3, 2); a.transfer('patterns', 2, 128)
        a.vdc(0, 0x6000); a.emit(3, 2); a.transfer('satb', 2, 512)
        a.vdc(19, 0x6000); a.vdc(15, 16); a.vdc(5, 64)
    a.emit(0x80, 0xFE)
    a.label('palette')
    for index in range(512):
        if index == 0:
            a.word(0x049)
        elif 48 <= index < 64:
            a.word(PALETTE[index - 48])
        elif 288 <= index < 304:
            a.word(PALETTE[index - 288])
        else:
            a.word(0)
    if background:
        a.label('bat')
        for row in range(32):
            for col in range(32):
                a.word(0x3100 + ((row + col) % 2))
        a.label('patterns')
        for tile in range(2):
            for pair in range(2):
                for y in range(8):
                    word = 0
                    for x in range(8):
                        color = (x + 2*y + 5*tile) % 16
                        for plane in range(2):
                            if color & (1 << (pair*2 + plane)):
                                word |= 1 << (7 - x + plane*8)
                    a.word(word)
    else:
        a.label('patterns')
        for plane in range(4):
            for y in range(16):
                word = 0
                for x in range(16):
                    color = (x//2 + 3*(y//2)) % 16
                    if color & (1 << plane):
                        word |= 1 << (15-x)
                a.word(word)
        a.label('satb')
        for flip in range(4):
            a.word(72); a.word(32 + flip*16)
            a.word(0x0200 | (mode == 'sp-pair1'))
            a.word(130 | (2048 if flip & 1 else 0) | (32768 if flip & 2 else 0))
        for _ in range(256-16):
            a.word(0)
    return a.finish()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=MODES, default='bg-cg0')
    parser.add_argument('output', nargs='?', type=Path)
    args = parser.parse_args()
    path = args.output or Path('build/modes-' + args.mode + '.pce')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(make_modes_demo(args.mode))
    print(path)
