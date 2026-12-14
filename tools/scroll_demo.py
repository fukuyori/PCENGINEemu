#!/usr/bin/env python3
"""Original HuCards: late BXR/BYR writes must not recolor earlier pixels."""
import argparse
from pathlib import Path
from demo import Assembler

MODES = ('bxr', 'byr')
COLORS = (0, 0x038, 0x1C0, 0x007, 0x1F8)


def make_scroll_demo(mode='bxr', *, delay=150, divisor=4, consumer=False, with_labels=False):
    if mode not in MODES:
        raise ValueError(mode)
    if divisor not in (2, 3, 4) or not 0 <= delay <= 300:
        raise ValueError((divisor, delay))
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4)  # SEI, CLD, CSH
    a.lda(0xFF); a.emit(0x53, 1)
    a.lda(0xF8); a.emit(0x53, 2)
    a.emit(0xA2, 0xFF, 0x9A)
    if divisor != 4:
        a.store(0x0400, {3: 1, 2: 2}[divisor])
    for reg, value in [(5, 0), (9, 0), (10, 0x0202), (11, 7),
                       (12, 0x0F02), (13, 31), (14, 3), (7, 0), (8, 0)]:
        a.vdc(reg, value)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.transfer('palette', 0x0404, len(COLORS) * 2)
    a.vdc(0, 0); a.emit(3, 2); a.transfer('bat', 2, 2048)
    a.vdc(0, 0x1000); a.emit(3, 2); a.transfer('patterns', 2, 128)
    a.vdc(6, 80)  # IRQ at the end of picture row 15; handler runs in row 16.
    a.store(0x1402, 5)
    a.vdc(5, 0x8C)  # Background + raster and VBlank IRQs.
    a.addr(0xAD, 0)  # Clear initialization status.
    a.emit(0x58, 0x80, 0xFE)
    a.label('irq')
    a.emit(0x48)  # PHA; read/ack status, then distinguish raster from VBlank.
    a.addr(0xAD, 0); a.emit(0x29, 4)
    a.branch(0xD0, 'late')
    a.vdc(7 if mode == 'bxr' else 8, 0)
    a.emit(0x68, 0x40)
    a.label('late')
    # 900 master clocks at high speed. The 64-pixel display ends at phase 448.
    # The write is late in row 16, well away from the provisional latch boundary.
    a.emit(*([0xEA] * delay))
    if consumer:
        a.label('probe-issue'); a.vdc(1, 0x1000)
        a.label('probe-consume'); a.emit(0x13, 0)  # MARR low consumes its pending read.
    a.label('sweep-write')
    a.vdc(7 if mode == 'bxr' else 8, 8 if mode == 'bxr' else 0)
    a.emit(0x68, 0x40)
    a.label('palette')
    for color in COLORS:
        a.word(color)
    a.label('bat')
    for y in range(32):
        for x in range(32):
            a.word(0x100 + ((x % 2) if mode == 'bxr' else (y % 4)))
    a.label('patterns')
    for color in range(1, 5):
        for _ in range(8):
            a.word((255 if color & 1 else 0) | (0xFF00 if color & 2 else 0))
        for _ in range(8):
            a.word((255 if color & 4 else 0) | (0xFF00 if color & 8 else 0))
    image = a.finish()
    image[0x1FF8:0x1FFA] = a.labels['irq'].to_bytes(2, 'little')
    return (image, dict(a.labels)) if with_labels else image


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=MODES, default='bxr')
    parser.add_argument('output', nargs='?', type=Path)
    args = parser.parse_args()
    path = args.output or Path('build/scroll-' + args.mode + '.pce')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(make_scroll_demo(args.mode))
    print(path)
