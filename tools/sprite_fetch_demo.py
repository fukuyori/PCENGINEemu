#!/usr/bin/env python3
"""Original observation HuCards separating evaluation overflow from fetch-window candidates."""
import argparse
from pathlib import Path
from demo import Assembler

CASES = {
    'eval16-normal': {'count': 16, 'sm': 0, 'divisor': 4, 'width': 256},
    'eval17-normal': {'count': 17, 'sm': 0, 'divisor': 4, 'width': 256},
    'short16-sm0': {'count': 16, 'sm': 0, 'divisor': 4, 'width': 272},
    'long16-sm3': {'count': 16, 'sm': 3, 'divisor': 2, 'width': 256},
    'short16-sm3': {'count': 16, 'sm': 3, 'divisor': 2, 'width': 512},
    'normal16-sm1': {'count': 16, 'sm': 1, 'divisor': 4, 'width': 256},
    'normal16-sm2': {'count': 16, 'sm': 2, 'divisor': 3, 'width': 256},
}
PALETTE = (0, 0x038, 0x1C0, 0x007, 0x1FF, 0x1C7, 0x03F, 0x1F8,
           0x092, 0x124, 0x16D, 0x0DB, 0x1B6, 0x049, 0x0E4, 0x11B)


def make_sprite_fetch_demo(case='eval16-normal'):
    config = CASES[case]
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4)
    a.lda(255); a.emit(0x53, 1)
    a.lda(248); a.emit(0x53, 2)
    a.emit(0xA2, 255, 0x9A)
    a.store(0x0400, {4: 0, 3: 1, 2: 2}[config['divisor']])
    for register, value in [(5, 0), (9, config['sm']*4), (10, 0x0202),
                            (11, 0x0300 | (config['width']//8-1)),
                            (12, 0x0F02), (13, 31), (14, 3)]:
        a.vdc(register, value)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.transfer('palette', 0x0404, 1024)
    a.vdc(0, 0x4000); a.emit(3, 2); a.transfer('patterns', 2, config['count']*128)
    a.vdc(0, 0x6000); a.emit(3, 2); a.transfer('satb', 2, 512)
    a.vdc(19, 0x6000); a.vdc(15, 16)
    a.store(0x2000, 0); a.store(0x2003, 0)
    a.vdc(5, 0x4A)  # Sprite, evaluation overflow and VBlank flags; SEI stays set.
    a.store(0x2004, 0xA5)  # Host may now trace the deliberate VRAM marker writes.
    a.label('poll')
    a.addr(0xAD, 0); a.addr(0x8D, 0x2001)
    a.emit(0x29, 2); a.addr(0x0D, 0x2000); a.addr(0x8D, 0x2000)
    a.addr(0xAD, 0x2001); a.emit(0x29, 32); a.branch(0xF0, 'poll')
    # Same-value plane write in VBlank: measures request vs actual queued commit
    # without changing the reference image or claiming a hardware fetch edge.
    a.vdc(0, 0x4000); a.emit(3, 2)
    first_word = sum(1 << (15-x) for x in range(16)
                     if ((1+x//4) % 15+1) & 1)
    a.emit(0x13, first_word & 255, 0x23, first_word >> 8)
    a.addr(0xEE, 0x2003); a.addr(0x4C, 'poll')
    a.label('palette')
    for index in range(512):
        a.word(0x049 if index == 0 else PALETTE[index-256] if 256 <= index < 272 else 0)
    a.label('patterns')
    for sprite in range(config['count']):
        for plane in range(4):
            for y in range(16):
                word = sum(1 << (15-x) for x in range(16)
                           if ((1+sprite+x//4+y//4) % 15+1) & (1 << plane))
                a.word(word)
    a.label('satb')
    for sprite in range(64):
        if sprite < config['count']:
            x = sprite*(config['width']//16) if sprite < 16 else config['width']-16
            a.word(72); a.word(32+x); a.word(0x200+2*sprite); a.word(128)
        else:
            for _ in range(4):
                a.word(0)
    return a.finish()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case', choices=CASES, default='eval16-normal')
    p.add_argument('output', type=Path)
    args = p.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(make_sprite_fetch_demo(args.case))
    print(args.output)
