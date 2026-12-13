#!/usr/bin/env python3
"""Original HuCard: distinguish staged SATB completion from fixed four-line delay."""
import argparse
from pathlib import Path
from demo import Assembler


def make_satb_demo():
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4)  # Keep SEI set; status is polled by the CPU.
    a.lda(0xFF); a.emit(0x53, 1)
    a.lda(0xF8); a.emit(0x53, 2)
    a.emit(0xA2, 0xFF, 0x9A)
    for reg, value in [(5, 8), (9, 0), (10, 0x0202), (11, 7),
                       (12, 0x0F02), (13, 31), (14, 3)]:
        a.vdc(reg, value)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.store(0x0404, 0x38); a.store(0x0405, 0)
    a.vdc(0, 0x6000); a.emit(3, 2); a.transfer('source', 2, 512)
    a.addr(0xAD, 0)  # Clear initialization status before reserving SATB DMA.
    a.vdc(15, 1); a.vdc(19, 0x6000)
    a.label('wait-vblank')
    a.addr(0xAD, 0); a.emit(0x29, 32)
    a.branch(0xF0, 'wait-vblank')

    def status(index):
        a.addr(0xAD, 0); a.emit(0x29, 8, 0x85, index)

    status(0)
    # 4800 master clocks: after 256 * 4 * 4 = 4096 clocks, before the old
    # fixed 4 * 1365 = 5460 clocks. The harness observes both read times.
    a.emit(*([0xEA] * 800))
    status(1)
    status(2)
    for index, wanted in enumerate([0, 8, 0]):
        a.emit(0xA5, index, 0xC9, wanted); a.branch(0xD0, 'fail')
    a.store(0x2003, 0xA5); a.store(0x2004, 1)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.store(0x0404, 0xC0); a.store(0x0405, 1)
    a.emit(0x80, 0xFE)
    a.label('fail')
    a.store(0x2003, 0xA5); a.store(0x2004, 0)
    a.emit(0x80, 0xFE)
    a.label('source')
    for index in range(256):
        a.word((0x3300 + index*197) & 0xFFFF)
    return a.finish()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=Path, default=Path('build/satb-timing.pce'))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(make_satb_demo())
    print(args.output)
