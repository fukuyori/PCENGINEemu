#!/usr/bin/env python3
"""Original HuCard: active-display DMA suspension and VBlank resumption."""
import argparse
from pathlib import Path
from demo import Assembler


def make_dma_window_demo(with_labels=False):
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4)  # SEI: poll flags, never dispatch an IRQ handler.
    a.lda(0xFF); a.emit(0x53, 1)
    a.lda(0xF8); a.emit(0x53, 2)
    a.emit(0xA2, 0xFF, 0x9A)
    for reg, value in [(5, 0), (9, 0), (10, 0x0202), (11, 7),
                       (12, 0x0F02), (13, 31), (14, 3), (6, 80)]:
        a.vdc(reg, value)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.store(0x0404, 0x38); a.store(0x0405, 0)
    a.vdc(0, 0x4000); a.emit(3, 2); a.transfer('source', 2, 128)
    # VRAM BAT/pattern zero stays transparent. Background enable still keeps
    # the VDC out of BURST mode; palette zero provides the visible pass color.
    a.vdc(5, 0x8C)
    a.vdc(15, 2); a.vdc(16, 0x4000); a.vdc(17, 0x4100)
    a.addr(0xAD, 0)

    def wait_flag(mask, label):
        a.label(label)
        a.addr(0xAD, 0); a.emit(0x29, mask); a.branch(0xF0, label)

    # Waiting for VBlank followed by RCR80 guarantees a frame boundary with
    # background enabled before starting in picture row 16.
    wait_flag(32, 'first-vblank')
    wait_flag(4, 'next-raster')
    a.vdc(18, 63)
    a.emit(*([0xEA] * 300))  # Longer than free-running DMA; still visible.
    a.label('early-status')
    a.addr(0xAD, 0); a.emit(0x29, 16, 0x85, 0)
    # The adopted model unlocks DMA with the VBlank notification. The status
    # read detecting bit32 must still see DV clear; it cannot consume a
    # completion that occurred before blanking was announced.
    wait_flag(32, 'dma-vblank')
    a.emit(*([0xEA] * 300))  # Enough blanking clocks for the 64-word transfer.
    a.label('late-status')
    a.addr(0xAD, 0); a.emit(0x29, 16, 0x85, 1)
    a.label('ack-status')
    a.addr(0xAD, 0); a.emit(0x29, 16, 0x85, 2)
    a.vdc(1, 0x4100); a.emit(3, 2)
    a.emit(0xF3); a.word(2); a.word(0x2100); a.word(128)
    for index, wanted in enumerate([0, 16, 0]):
        a.emit(0xA5, index, 0xC9, wanted); a.branch(0xD0, 'fail')
    a.emit(0xA2, 0)
    a.label('check-data')
    a.addr(0xBD, 0x2100); a.addr(0xDD, 'source'); a.branch(0xD0, 'fail')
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
        a.word((0x2468 + index*313) & 0xFFFF)
    image = a.finish()
    return (image, dict(a.labels)) if with_labels else image


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=Path, default=Path('build/dma-windows.pce'))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(make_dma_window_demo())
    print(args.output)
