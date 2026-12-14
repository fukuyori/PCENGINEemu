#!/usr/bin/env python3
"""Compare CPU states and instruction cycles with SingleStepTests/Mesen.

Data is downloaded only with --download, into --data (never bundled).
Bus pin/dummy access order is deliberately not compared.
"""
import argparse
import concurrent.futures
from pathlib import Path
import struct
import subprocess
ROOT=Path(__file__).resolve().parents[1]
REF='4ce378e04e243437e6f74dfe76c3cb7c70e45bf1'
BASE='https://raw.githubusercontent.com/SingleStepTests/huc6280/'

def u32(buf,pos): return struct.unpack_from('<I',buf,pos)[0]
def state(buf,pos):
    size=u32(buf,pos); pos+=4
    a,x,y,s,p,pc,*mpr=struct.unpack_from('<5BH8B',buf,pos); pos+=15
    count=u32(buf,pos); pos+=4
    ram=[struct.unpack_from('<IB',buf,pos+5*i) for i in range(count)]
    return size,dict(A=a,X=x,Y=y,SP=s,P=p,PC=pc,MPR=mpr,RAM=ram)
def decode(buf,limit):
    pos=4
    for _ in range(min(u32(buf,0),limit)):
        length=u32(buf,pos); at=pos+58
        n,initial=state(buf,at); at+=n
        n,final=state(buf,at); at+=n
        yield initial,final,u32(buf,at)
        pos+=length

HEADER=r'''
BASE @ DECIMAL VOCABULARY HUC-TEST ALSO HUC-TEST DEFINITIONS
CREATE MEMORY 2097152 ALLOT CREATE MPR 8 ALLOT
: ADDRESS DUP 65535 AND DUP 13 RSHIFT MPR + C@ 13 LSHIFT SWAP 8191 AND OR NIP ;
: BUS@ ADDRESS MEMORY + C@ ; : BUS! ADDRESS MEMORY + C! ;
: WORD@ DUP BUS@ SWAP 1+ BUS@ 8 LSHIFT OR ;
: IO! 2DROP ;
INCLUDE emu/pce/cpu.fs INCLUDE emu/pce/opcodes.fs
VARIABLE TOTAL VARIABLE FAILED VARIABLE BAD VARIABLE TEST-OP VARIABLE FIRST-BAD VARIABLE TEST-FIELD
: CHECK-VALUE ( got expected -- ) 2DUP <> IF -1 BAD ! FIRST-BAD @ 0= IF
 ." field " TEST-FIELD @ . ." got / expected " SWAP . . CR ELSE 2DROP THEN ELSE 2DROP THEN 1 TEST-FIELD +! ;
: FINISH ( -- ) 1 TOTAL +! BAD @ IF 1 FAILED +! FIRST-BAD @ 0= IF
 ." first mismatch at test " TOTAL @ . ." opcode " TEST-OP @ . CR
 ." A X Y SP P PC cycles: " A @ . X @ . Y @ . SP @ . P @ . PC @ . CYCLES @ . CR
 -1 FIRST-BAD ! THEN THEN ;
'''
def generate(data,out,limit):
    lines=[HEADER]; tests=0
    for path in sorted(data.glob('??.json.bin')):
        code=int(path.name[:2],16)
        lines.append(f'{code} TEST-OP ! 0 FIRST-BAD !')
        for ini,fin,cycles in decode(path.read_bytes(),limit):
            if code in (0x73,0xc3,0xd3,0xe3,0xf3) and cycles>200:
                continue # source datasets truncate RAM/cycle lists at 500 entries
            body=['0 BAD ! 0 TEST-FIELD ! 0 CYCLES !']
            # Keep the unrecorded MPR read latch between cases, as the generator does.
            body.extend(f'{v} {k} !' for k,v in ini.items() if k not in ('RAM','MPR'))
            body.extend(f'{v} MPR {i} + C!' for i,v in enumerate(ini['MPR']))
            body.extend(f'{v} MEMORY {addr} + C!' for addr,v in ini['RAM'])
            body.append('STEP')
            body.extend(f'{k} @ {v} CHECK-VALUE' for k,v in fin.items() if k not in ('RAM','MPR'))
            body.extend(f'MPR {i} + C@ {v} CHECK-VALUE' for i,v in enumerate(fin['MPR']))
            body.extend(f'MEMORY {addr} + C@ {v} CHECK-VALUE' for addr,v in fin['RAM'])
            body.append(f'CYCLES @ {cycles} CHECK-VALUE FINISH')
            lines.append(' '.join(body)); tests+=1
    lines.append(':NONAME DEPTH 1 <> IF ." Stack imbalance" CR -4799 THROW THEN ; EXECUTE') # saved BASE
    lines.append('TOTAL @ . ." cases, " FAILED @ . ." failures" CR')
    lines.append(':NONAME FAILED @ IF -4799 THROW THEN ; EXECUTE BYE')
    out.parent.mkdir(parents=True,exist_ok=True); out.write_text('\n'.join(lines)+'\n')
    return tests

def download(data):
    data.mkdir(parents=True,exist_ok=True)
    def fetch(name):
        target=data/name
        if target.exists(): return
        subprocess.run(['curl','-fsSL','--retry','2',BASE+REF+'/'+('v1/' if name.endswith('.bin') else '')+name,'-o',str(target)],check=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(fetch,[f'{i:02x}.json.bin' for i in range(256)]+['LICENSE','README.md']))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--data',type=Path,default=Path('/tmp/pce-vectors'))
    p.add_argument('--download',action='store_true'); p.add_argument('--limit',type=int,default=100)
    p.add_argument('--source',type=Path,default=ROOT)
    p.add_argument('--output',type=Path,default=ROOT/'build/public.fs')
    p.add_argument('--sigma',default='sigma'); args=p.parse_args()
    if args.download: download(args.data)
    out=args.output.resolve(); total=generate(args.data,out,args.limit)
    if not total: p.error('No vectors found; use --download or --data PATH')
    print(f'Generated {total} cases in {out}',flush=True)
    result=subprocess.run([args.sigma,str(out)],cwd=args.source.resolve())
    raise SystemExit(result.returncode)
