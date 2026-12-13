#!/usr/bin/env python3
"""Original HuCard: sample CPU status before and after a 64-word VRAM DMA."""
import argparse
from pathlib import Path
from demo import Assembler


def make_dma_timing_demo():
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4)  # SEI, CLD, CSH: no IRQ handler is needed.
    a.lda(0xFF); a.emit(0x53, 1)
    a.lda(0xF8); a.emit(0x53, 2)
    a.emit(0xA2, 0xFF, 0x9A)
    for reg, value in [(5, 0), (9, 0), (10, 0x0202), (11, 7),
                       (12, 0x0F02), (13, 31), (14, 3)]:
        a.vdc(reg, value)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.store(0x0404, 0x38); a.store(0x0405, 0)  # Red until all checks pass.
    a.vdc(0, 0x4000); a.emit(3, 2); a.transfer('source', 2, 128)
    a.vdc(15, 2); a.vdc(16, 0x4000); a.vdc(17, 0x4100)
    a.addr(0xAD, 0)  # Acknowledge status before starting the measured transfer.
    a.vdc(18, 63)

    def status(index):
        a.addr(0xAD, 0); a.emit(0x29, 16, 0x85, index)

    status(0)  # Still running: an immediate transfer incorrectly returns DV=16.
    # 1800 master clocks, comfortably beyond the selected /4 model's 1024.
    # These waits do not assert a hardware-exact completion boundary.
    a.emit(*([0xEA] * 300))
    status(1)
    status(2)  # The previous read acknowledged DV.
    # Read all completed data back through CPU VDC ports into ordinary RAM.
    # No VRAM data access is attempted while DMA is still running.
    a.vdc(1, 0x4100); a.emit(3, 2)
    a.emit(0xF3); a.word(2); a.word(0x2100); a.word(128)  # TAI
    for index, wanted in enumerate([0, 16, 0]):
        a.emit(0xA5, index, 0xC9, wanted); a.branch(0xD0, 'fail')
    a.emit(0xA2, 0)
    a.label('check-data')
    a.addr(0xBD, 0x2100); a.addr(0xDD, 'source')  # LDA RAM,X; CMP ROM,X
    a.branch(0xD0, 'fail')
    a.emit(0xE8, 0xE0, 128); a.branch(0xD0, 'check-data')
    a.store(0x2003, 0xA5); a.store(0x2004, 1)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.store(0x0404, 0xC0); a.store(0x0405, 1)
    a.emit(0x80, 0xFE)
    a.label('fail')
    a.store(0x2003, 0xA5); a.store(0x2004, 0)
    a.emit(0x80, 0xFE)
    a.label('source')
    for index in range(64):
        a.word((0x1234 + index*257) & 0xFFFF)
    return a.finish()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=Path, default=Path('build/dma-timing.pce'))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(make_dma_timing_demo())
    print(args.output)
