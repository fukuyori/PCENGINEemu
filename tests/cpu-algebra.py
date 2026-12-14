#!/usr/bin/env python3
"""Exhaustive independent NZ/IRQ truth tables, optionally against frozen core."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline',type=Path)
    p.add_argument('--candidate',type=Path,default=ROOT)
    p.add_argument('--sigma',default='sigma')
    p.add_argument('--output',type=Path,default=ROOT/'build/cpu-algebra')
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    pairs=[(value,flags) for flags in range(256) for value in range(256)]
    pairs += [(v,f) for v in (-65537,-257,-256,-1,256,257,65535,65536,65537,1<<40)
              for f in (256,65280,-1,-256,1<<40)]
    irqs=[(f,t,v,m) for f in (0,4,255,251,-1,256) for t in (0,1,2,4,7,-1)
          for v in (0,-1,1,2) for m in range(8)]
    expected=bytearray()
    for value,flags in pairs:
        byte=value%256
        # Truth-table bits; preserve every other flag, including upper bits.
        want=flags & ~130
        if byte==0:want |= 2
        if byte>=128:want |= 128
        expected.extend(struct.pack('<qq',byte,want))
    for f,t,v,m in irqs:
        vector=0 if f&4 else 65530 if t&~m&4 else 65528 if v and not m&2 else 0
        expected.extend(struct.pack('<8q',vector,f,t,v,m,123456,789,42))
    report={'nz_cases':len(pairs),'irq_cases':len(irqs),'scope':'NZ byte/result/all flags and IRQ truth table with non-destructive state, including raw upper/negative values','variants':{}}
    variants=[('before',args.baseline)] if args.baseline else []
    variants.append(('after',args.candidate))
    for label,root in variants:
        root=root.resolve();folder=out/label;core=folder/'emu/pce'
        core.mkdir(parents=True,exist_ok=True)
        hashes={}
        for q in sorted((root/'emu/pce').glob('*.fs')):
            data=q.read_bytes();(core/q.name).write_bytes(data);hashes[q.name]=hashlib.sha256(data).hexdigest()
        target=folder/'state.bin'
        text='INCLUDE emu/pce/pce.fs ALSO PCE DEFINITIONS\n'
        text+=f'CREATE CA-DATA {len(expected)} ALLOT VARIABLE CA-AT CA-DATA CA-AT !\n'
        text+=': CA, CA-AT @ ! 8 CA-AT +! ;\n'
        text+=': CA-NZ { value flags -- } flags P ! value NZ CA, P @ CA, ;\n'
        text+=': CA-ALL 256 0 DO 256 0 DO I J CA-NZ LOOP LOOP ; CA-ALL\n'
        text+='\n'.join(f'{v} {f} CA-NZ' for v,f in pairs[65536:])+'\n'
        text+=': CA-IRQ { f t v m -- } f P ! t TIMER-IRQ ! v VIRQ ! m IRQ-MASK ! '
        text+='123456 MASTER-CLOCK ! 789 CYCLES ! 42 VSTATUS ! IRQ-VECTOR CA, '
        text+='P @ CA, TIMER-IRQ @ CA, VIRQ @ CA, IRQ-MASK @ CA, MASTER-CLOCK @ CA, CYCLES @ CA, VSTATUS @ CA, ;\n'
        text+='\n'.join(f'{f} {t} {v} {m} CA-IRQ' for f,t,v,m in irqs)+'\n'
        text+=f'S" {target}" W/O BIN CREATE-FILE THROW CONSTANT CA-FD\n'
        text+=f'CA-DATA {len(expected)} CA-FD WRITE-FILE THROW CA-FD CLOSE-FILE THROW DEPTH . BYE\n'
        driver=folder/'run.fs';driver.write_text(text)
        run=subprocess.run([args.sigma,str(driver)],cwd=folder,capture_output=True,text=True,timeout=60)
        (folder/'stdout.txt').write_text(run.stdout+run.stderr)
        if run.returncode or run.stdout.strip()!='0':raise RuntimeError(run.stdout+run.stderr)
        data=target.read_bytes()
        if data!=expected:
            pos=next((i for i,(a,b) in enumerate(zip(data,expected)) if a!=b),min(len(data),len(expected)))
            raise AssertionError((label,'independent truth-table mismatch',pos))
        report['variants'][label]={'source_sha256':hashes,'bytes':len(data),'result_sha256':hashlib.sha256(data).hexdigest()}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(pairs),'NZ and',len(irqs),'IRQ truth-table cases passed')


if __name__=='__main__':main()
