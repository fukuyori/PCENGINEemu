#!/usr/bin/env python3
"""Original HuCards: CPU late-scanline CM switches in both directions."""
import argparse
from pathlib import Path
from demo import Assembler

MODES = ('cg0-cg1', 'cg1-cg0')
PALETTE = (0, 0x038, 0x1C0, 0x007, 0x1FF, 0x1C7, 0x03F, 0x1F8,
           0x092, 0x124, 0x16D, 0x0DB, 0x1B6, 0x049, 0x0E4, 0x11B)


def make_mwr_demo(mode='cg0-cg1', with_labels=False, *, delay=150, divisor=4, consumer=False):
    if mode not in MODES:
        raise ValueError(mode)
    if divisor not in (2, 3, 4) or not 0 <= delay <= 300:
        raise ValueError((divisor, delay))
    first = 131 if mode == 'cg1-cg0' else 3
    second = 3 if mode == 'cg1-cg0' else 131
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4)
    a.lda(0xFF); a.emit(0x53, 1)
    a.lda(0xF8); a.emit(0x53, 2)
    a.emit(0xA2, 0xFF, 0x9A)
    if divisor != 4:
        a.store(0x0400, {3: 1, 2: 2}[divisor])
    for reg, value in [(5, 0), (9, first), (10, 0x0202), (11, 7),
                       (12, 0x0F02), (13, 31), (14, 3), (7, 0), (8, 0)]:
        a.vdc(reg, value)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.transfer('palette', 0x0404, 224)
    a.vdc(0, 0); a.emit(3, 2); a.transfer('bat', 2, 2048)
    a.vdc(0, 0x1000); a.emit(3, 2); a.transfer('patterns', 2, 64)
    a.vdc(6, 80); a.store(0x1402, 5); a.vdc(5, 0x8C)
    a.addr(0xAD, 0); a.emit(0x58, 0x80, 0xFE)
    a.label('irq')
    a.emit(0x48); a.addr(0xAD, 0); a.emit(0x29, 4)
    a.branch(0xD0, 'late')
    a.vdc(9, first)  # VBlank resets CM for the next complete picture.
    a.emit(0x68, 0x40)
    a.label('late')
    # The model's RCR80 handler starts in picture row 16. Delay far beyond
    # this 64-pixel picture's phase448 end, but remain in the same scanline.
    a.emit(*([0xEA] * delay))
    if consumer:
        a.label('probe-issue'); a.vdc(1, 0x1000)
        a.label('probe-consume'); a.emit(0x13, 0)  # MARR low consumes its pending read.
    a.emit(3, 9)
    a.label('late-cm-write'); a.emit(0x13, second, 0x23, 0)
    a.emit(0x68, 0x40)
    a.label('palette')
    for index in range(112):
        a.word(0x049 if index == 0 else PALETTE[index-96] if index >= 96 else 0)
    a.label('bat')
    for row in range(32):
        for col in range(32):
            a.word(0x6100 + ((row + col) % 2))
    a.label('patterns')
    for tile in range(2):
        for pair in range(2):
            for y in range(8):
                word = 0
                for x in range(8):
                    color = (x + 3*y + 5*tile) % 16
                    for plane in range(2):
                        if color & (1 << (pair*2 + plane)):
                            word |= 1 << (7-x + plane*8)
                a.word(word)
    image = a.finish()
    image[0x1FF8:0x1FFA] = a.labels['irq'].to_bytes(2, 'little')
    return (image, dict(a.labels)) if with_labels else image


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=MODES, default='cg0-cg1')
    parser.add_argument('output', nargs='?', type=Path)
    args = parser.parse_args()
    path = args.output or Path('build/mwr-' + args.mode + '.pce')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(make_mwr_demo(args.mode))
    print(path)
