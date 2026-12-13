#!/usr/bin/env python3
"""Assemble an original, redistributable HuC6280 demo HuCard (no external assembler)."""
import argparse
from pathlib import Path
class Assembler:
    def __init__(self): self.code=bytearray(); self.labels={}; self.fixups=[]
    @property
    def pc(self): return 0xe000+len(self.code)
    def emit(self,*data): self.code.extend(data)
    def word(self,n): self.emit(n&255,n>>8)
    def label(self,name): self.labels[name]=self.pc
    def addr(self,opcode,target):
        self.emit(opcode)
        if isinstance(target,str): self.fixups.append((len(self.code),target,False)); self.word(0)
        else: self.word(target)
    def branch(self,opcode,target): self.emit(opcode); self.fixups.append((len(self.code),target,True)); self.emit(0)
    def lda(self,n): self.emit(0xa9,n)
    def store(self,addr,n): self.lda(n); self.addr(0x8d,addr)
    def vdc(self,reg,n): self.emit(3,reg,0x13,n&255,0x23,n>>8)
    def transfer(self,source,dest,length):
        self.emit(0xe3); self.fixups.append((len(self.code),source,False)); self.word(0); self.word(dest); self.word(length)
    def finish(self):
        for at,label,relative in self.fixups:
            value=self.labels[label]
            if relative:
                value-=0xe000+at+1
                assert -128<=value<128,(label,value)
                self.code[at]=value&255
            else: self.code[at:at+2]=value.to_bytes(2,'little')
        assert len(self.code)<0x1ff6
        image=self.code+bytearray([0xea])*(8192-len(self.code))
        for at in range(0x1ff6,0x2000,2): image[at:at+2]=(0xe000).to_bytes(2,'little')
        return image

def make_demo():
    a=Assembler(); a.emit(0x78,0xd8,0xd4) # SEI CLD CSH
    a.lda(0xff); a.emit(0x53,1); a.lda(0xf8); a.emit(0x53,2)
    a.emit(0xa2,0xff,0x9a) # LDX #255 TXS
    a.vdc(5,0); a.vdc(9,0); a.vdc(10,0x0202); a.vdc(11,31)
    a.vdc(12,0x0f02); a.vdc(13,239); a.vdc(14,3)
    a.store(0x0402,0); a.store(0x0403,0)
    a.transfer('palette',0x0404,1024)
    a.vdc(0,0); a.emit(3,2); a.transfer('bat',2,2048)
    a.vdc(0,0x1000); a.emit(3,2); a.transfer('tiles',2,64)
    a.vdc(0,0x4000); a.emit(3,2); a.transfer('sprite',2,128)
    a.vdc(0,0x6000); a.emit(3,2); a.transfer('sat',2,512)
    a.vdc(19,0x6000); a.vdc(15,0x10) # repeat SATB DMA
    a.vdc(5,0xc8)
    a.store(0x0800,0); a.store(0x0801,0xff); a.store(0x0804,0)
    a.emit(0xa2,0); a.label('wave_loop'); a.addr(0xbd,'wave'); a.addr(0x8d,0x0806)
    a.emit(0xe8,0xe0,32); a.branch(0xd0,'wave_loop')
    a.store(0x0802,0xfe); a.store(0x0803,0); a.store(0x0805,0xff); a.store(0x0804,0x94)
    a.lda(0); a.emit(0x85,0); a.lda(144); a.emit(0x85,1)
    a.label('wait'); a.addr(0xad,0); a.emit(0x29,32); a.branch(0xf0,'wait')
    a.emit(0xe6,0) # INC scroll
    a.emit(3,7,0xa5,0); a.addr(0x8d,2); a.emit(0x23,0)
    a.store(0x1000,1); a.addr(0xad,0x1000); a.emit(0x29,2); a.branch(0xd0,'not_right'); a.emit(0xe6,1)
    a.label('not_right'); a.addr(0xad,0x1000); a.emit(0x29,8); a.branch(0xd0,'not_left'); a.emit(0xc6,1)
    a.label('not_left'); a.vdc(0,0x6001); a.emit(3,2,0xa5,1); a.addr(0x8d,2); a.emit(0x23,0)
    a.store(0x1000,0); a.addr(0xad,0x1000); a.emit(0x29,1); a.branch(0xd0,'quiet')
    a.store(0x0804,0x94); a.addr(0x4c,'wait')
    a.label('quiet'); a.store(0x0804,0x80); a.addr(0x4c,'wait')
    a.label('wave'); a.emit(*([31]*16+[0]*16))
    a.label('palette')
    palette=[0]*512
    for p in range(16):
        palette[p*16+1]=((p%7+1)<<3)|(((p*3)%7+1)<<6)|(p%7+1)
        palette[p*16+2]=0x1ff
    palette[257]=0x38; palette[258]=0x1ff
    for color in palette: a.word(color)
    a.label('bat')
    for y in range(32):
        for x in range(32): a.word(0x100+((x//4+y//4)%2) | (((x//4+y//4)%16)<<12))
    a.label('tiles')
    for tile in range(2):
        for y in range(8): a.word(0x00aa if (y+tile)%2 else 0x0055)
        for y in range(8): a.word(0)
    a.label('sprite')
    for plane in range(4):
        for row in range(16):
            if plane==0: a.word(0xffff if row in (0,15) else 0x8001)
            elif plane==1: a.word(0 if row in (0,15) else 0x7ffe)
            else: a.word(0)
    a.label('sat'); a.word(160); a.word(144); a.word(0x200); a.word(0x80)
    for _ in range(252): a.word(0)
    return a.finish()

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('output',nargs='?',default='build/demo.pce'); args=parser.parse_args()
    path=Path(args.output); path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(make_demo()); print(path)
