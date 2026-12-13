#!/usr/bin/env python3
"""Original HuCard: record gated VRAM-DMA completion flags through CPU I/O."""
import argparse
from pathlib import Path
from demo import Assembler


def make_dma_demo():
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4)  # Keep SEI set: observe status without any handler.
    a.lda(0xFF); a.emit(0x53, 1)
    a.lda(0xF8); a.emit(0x53, 2)
    a.emit(0xA2, 0xFF, 0x9A)
    for reg, value in [(5, 0), (9, 0), (10, 0x0202), (11, 7),
                       (12, 0x0F02), (13, 31), (14, 3)]:
        a.vdc(reg, value)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.store(0x0404, 0x38); a.store(0x0405, 0)  # Red until the test passes.
    a.vdc(0, 0x4000); a.vdc(2, 0x1234)
    a.addr(0xAD, 0)  # Acknowledge any initialization status.

    def wait():
        # Generous margin for a future staged one-word DMA. Timing is not the
        # assertion here; both display layers remain disabled throughout.
        a.emit(*([0xEA] * 100))

    def status(index):
        a.addr(0xAD, 0); a.emit(0x29, 16, 0x85, index)

    a.vdc(15, 0)
    a.vdc(16, 0x4000); a.vdc(17, 0x4100); a.vdc(18, 0)
    wait(); status(0)  # Disabled completion must not leave DV pending.
    a.vdc(15, 2)
    wait(); status(1)  # Enabling later must not replay that completion.
    a.vdc(16, 0x4000); a.vdc(17, 0x4200); a.vdc(18, 0)
    wait(); status(2)  # A new enabled completion sets DV.
    status(3)         # The previous status read acknowledged it.
    for index, wanted in enumerate([0, 0, 16, 0]):
        a.emit(0xA5, index, 0xC9, wanted)
        a.branch(0xD0, 'fail')
    a.store(0x2004, 0xA5); a.store(0x2005, 1)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.store(0x0404, 0xC0); a.store(0x0405, 1)  # Green pass screen.
    a.emit(0x80, 0xFE)
    a.label('fail')
    a.store(0x2004, 0xA5); a.store(0x2005, 0)
    a.emit(0x80, 0xFE)
    return a.finish()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=Path, default=Path('build/dma-flags.pce'))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(make_dma_demo())
    print(args.output)
