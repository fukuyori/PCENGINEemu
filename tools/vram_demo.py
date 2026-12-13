#!/usr/bin/env python3
"""Original HuCards: VRAM write issue returns before its later consumer waits."""
import argparse
from pathlib import Path
from demo import Assembler

MODES = ('fast', 'slow')


def make_vram_demo(mode='fast', with_labels=False):
    if mode not in MODES:
        raise ValueError(mode)
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4 if mode == 'fast' else 0x54)
    a.lda(0xFF); a.emit(0x53, 1)
    a.lda(0xF8); a.emit(0x53, 2)
    a.emit(0xA2, 0xFF, 0x9A)
    for reg, value in [(5, 8), (9, 0), (10, 0x0202), (11, 7),
                       (12, 0x0F02), (13, 31), (14, 3)]:
        a.vdc(reg, value)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.store(0x0404, 0x38); a.store(0x0405, 0)
    a.vdc(0, 0x3000); a.emit(3, 2); a.transfer('source', 2, 130)
    # MAWR waits for the final source request before it changes the address.
    # The test low-byte latch is then prepared without issuing the write yet.
    a.vdc(0, 0x4200); a.emit(3, 2, 0x13, 0x78)
    a.vdc(15, 2); a.vdc(16, 0x3000); a.vdc(17, 0x4000)
    a.addr(0xAD, 0)
    a.vdc(18, 64)  # 65 DMA words own the CPU VRAM slots.
    a.emit(3, 2)
    a.label('issue-vwr-high'); a.emit(0x23, 0x56)
    a.label('busy-status'); a.addr(0xAD, 0); a.emit(0x29, 64, 0x85, 0)
    a.label('consume-vwr-low'); a.emit(0x13, 0x9A)
    a.label('idle-status'); a.addr(0xAD, 0); a.emit(0x29, 64, 0x85, 1)
    a.vdc(1, 0x4200); a.emit(3, 2)
    a.addr(0xAD, 2); a.emit(0x85, 2)
    a.addr(0xAD, 3); a.emit(0x85, 3)
    for index, wanted in enumerate([64, 0, 0x78, 0x56]):
        a.emit(0xA5, index, 0xC9, wanted); a.branch(0xD0, 'fail')
    a.store(0x2004, 0xA5); a.store(0x2005, 1)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.store(0x0404, 0xC0); a.store(0x0405, 1)
    a.emit(0x80, 0xFE)
    a.label('fail')
    a.store(0x2004, 0xA5); a.store(0x2005, 0)
    a.emit(0x80, 0xFE)
    a.label('source')
    for index in range(65):
        a.word((0x1357 + index*503) & 0xFFFF)
    image = a.finish()
    return (image, dict(a.labels)) if with_labels else image


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=MODES, default='fast')
    parser.add_argument('output', nargs='?', type=Path)
    args = parser.parse_args()
    path = args.output or Path('build/vram-' + args.mode + '.pce')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(make_vram_demo(args.mode))
    print(path)
