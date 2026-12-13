#!/usr/bin/env python3
"""Original HuCards for six wave voices, timer-driven DDA, noise and LFO."""
import argparse
from pathlib import Path
from demo import Assembler
MODES=['wave','dda','noise','lfo']
WAVE=list(range(0,32,2))+list(range(31,0,-2))


def make_audio_demo(mode='wave'):
    if mode not in MODES: raise ValueError(mode)
    a=Assembler(); a.emit(0x78,0xd8,0xd4)
    a.lda(0xff); a.emit(0x53,1); a.lda(0xf8); a.emit(0x53,2)
    a.emit(0xa2,0xff,0x9a)
    a.vdc(5,0); a.vdc(10,0x0202); a.vdc(11,31)
    a.vdc(12,0x0f02); a.vdc(13,239); a.vdc(14,3)
    color=[0x010,0x080,0x002,0x092][MODES.index(mode)]
    a.store(0x0402,0); a.store(0x0403,0)
    a.store(0x0404,color&255); a.store(0x0405,color>>8)
    a.store(0x0801,255)
    def channel(ch,period,volume,balance=255,enabled=True):
        a.store(0x0800,ch); a.store(0x0804,64); a.store(0x0804,0)
        for value in WAVE: a.store(0x0806,value)
        a.store(0x0802,period&255); a.store(0x0803,period>>8)
        a.store(0x0805,balance); a.store(0x0804,(128 if enabled else 0)|volume)
    if mode=='wave':
        for ch,period in enumerate([254,226,202,190,169,151]):
            channel(ch,period,24-ch,240 if ch%2==0 else 15)
    elif mode=='noise':
        for ch,nf in [(4,27),(5,29)]:
            channel(ch,0,24,240 if ch==4 else 15)
            a.store(0x0807,128|nf)
    elif mode=='lfo':
        channel(0,254,24); channel(1,256,0)
        a.store(0x0808,64); a.store(0x0809,130); a.store(0x0809,2)
    else:
        a.store(0x0800,0); a.store(0x0805,255)
        a.store(0x0804,223); a.store(0x0806,16)
        a.store(0x1402,3)  # Enable timer IRQ; mask IRQ1/IRQ2.
        a.store(0x0c00,0); a.store(0x0c01,1)
        a.emit(0xa2,0,0x58)  # LDX #0; CLI
    a.emit(0x80,0xfe)
    if mode=='dda':
        a.label('irq'); a.emit(0x48)  # PHA; X is the persistent waveform position.
        a.addr(0xbd,'wave'); a.addr(0x8d,0x0806)
        a.emit(0xe8,0x8a,0x29,31,0xaa)  # INX; TXA; AND #31; TAX
        a.addr(0x9c,0x1403); a.emit(0x68,0x40)  # Ack timer; PLA; RTI
        a.label('wave'); a.emit(*WAVE)
    image=a.finish()
    if mode=='dda': image[0x1ffa:0x1ffc]=a.labels['irq'].to_bytes(2,'little')
    return image


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--mode',choices=MODES,default='wave')
    parser.add_argument('output',nargs='?',type=Path); args=parser.parse_args()
    path=args.output or Path('build/audio-'+args.mode+'.pce')
    path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(make_audio_demo(args.mode)); print(path)
