#!/usr/bin/env python3
"""Original CPU-driven wave-RAM and DDA transition HuCards."""
import argparse
from pathlib import Path
from demo import Assembler

MODES = ('active-wave', 'off-wave', 'dda-transitions')
WAVE = [(7*i+3) % 32 for i in range(32)]


def make_psg_transition_demo(mode='active-wave', phase=0):
    if mode not in MODES or not 0 <= phase <= 5:
        raise ValueError((mode, phase))
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4)
    a.lda(255); a.emit(0x53, 1)
    a.lda(248); a.emit(0x53, 2)
    a.emit(0xA2, 255, 0x9A)
    def write(reg, value): a.store(0x0800+reg, value)
    def delay(n): a.emit(*([0xEA]*n))
    write(0, 2); write(1, 255); write(4, 64); write(4, 0)
    for value in WAVE: write(6, value)
    write(2, 13); write(3, 0); write(5, 255)
    if mode == 'active-wave':
        write(4, 159); delay(67+phase)
        write(6, 30); write(6, 1); delay(103)
        write(6, 18); write(4, 31)
        write(6, 17); write(6, 9); write(4, 159)
        delay(149); write(6, 28)
    elif mode == 'off-wave':
        delay(67+phase)
        for value in [29, 6, 24, 11, 2]: write(6, value)
        write(4, 159); delay(103); write(4, 31)
        for value in [19, 8, 25]: write(6, value)
        write(4, 159); delay(149)
    else:
        write(4, 31); write(6, 23)
        write(4, 159); delay(67+phase)
        write(4, 223); write(6, 27); delay(103)
        write(4, 95); write(6, 5); delay(37)
        write(4, 31); write(6, 21)
        write(4, 159); delay(41)
        write(4, 31); write(4, 95); write(6, 29)
        write(4, 223); delay(53); write(4, 159)
        delay(149); write(6, 12)
    a.store(0x2000, 0xA5)
    a.emit(0x80, 0xFE)
    return a.finish()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=MODES, default='active-wave')
    p.add_argument('--phase', type=int, choices=range(6), default=0)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(make_psg_transition_demo(args.mode, args.phase))
    print(args.output)
