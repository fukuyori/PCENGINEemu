#!/usr/bin/env python3
"""Exercise a user-supplied Chris Covell CPU_Test ROM, without bundling its data.

Captures all eight RAM/ROM pages and reports color-edge positions. These metrics
are diagnostic, not an assertion of hardware timing accuracy.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('rom',type=Path)
    parser.add_argument('--sigma',default='sigma')
    parser.add_argument('--source',type=Path,default=ROOT)
    parser.add_argument('--output',type=Path,default=ROOT/'build')
    parser.add_argument('--hv',type=int,choices=(0,1),default=0)
    parser.add_argument('--analyze-only',action='store_true',help='analyze existing captures without rerunning the ROM')
    parser.add_argument('--settle-frames',type=int,default=20)
    args=parser.parse_args()
    if not args.rom.is_file(): parser.error('ROM file does not exist')
    if not 1<=args.settle_frames<=600: parser.error('settle frames must be 1..600')
    source=args.source.resolve()
    out=args.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    rom_hash=hashlib.sha256(args.rom.read_bytes()).hexdigest()
    if args.analyze_only:
        report=out/'compat-report.json'
        if not report.is_file() or json.loads(report.read_text()).get('rom_sha256')!=rom_hash or json.loads(report.read_text()).get('hv_enabled',0)!=args.hv:
            parser.error('existing captures must have a report for the same ROM hash')
    lines=['TRUE CONSTANT NO-PLAY-START INCLUDE emu/pce/play.fs ALSO PCE DEFINITIONS',
           ': FRAMES 0 ?DO RUN-FRAME 0 PCM-SIZE ! LOOP ;',
           ': PRESS BUTTONS ! 5 FRAMES 0 BUTTONS ! '+str(args.settle_frames)+' FRAMES ;',
           ': SNAP DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM ;',
           f'NEXT-ARG LOAD-ROM RESET {args.hv} HV-ENABLED ! 120 FRAMES']
    paths=[]
    for mode in ['ram','rom']:
        for page in ['2','3','4','5','6','7','8','x']:
            relative=str(out/f'cpu-test-{mode}-{page}.ppm'); paths.append(relative)
            lines.append(f'S" {relative}" SNAP')
            lines.append(f'." Captured {mode}-{page} at frame " FRAME# @ . CR')
            if page!='x': lines.append('32 PRESS')  # The ROM clamps at its last page.
        if mode=='ram':
            lines.extend(['128 PRESS']*7)  # Return to page 2 before switching mode.
            lines.append('4 PRESS')  # SELECT switches RAM/ROM mode.
    lines.extend([':NONAME DEPTH IF -4799 THROW THEN ; EXECUTE','BYE'])
    script=out/'compat.fs'; script.write_text('\n'.join(lines)+'\n')
    if not args.analyze_only:
        subprocess.run([args.sigma,str(script),str(args.rom.resolve())],cwd=source,check=True,timeout=180)
    result={'rom_sha256':rom_hash,'hv_enabled':args.hv,'captures':[]}
    if not args.analyze_only:
        result['source_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in sorted((source/'emu/pce').glob('*.fs'))}
    header_keys=[]
    for relative in paths:
        magic,size,maxval,pixels=Path(relative).read_bytes().split(b'\n',3)
        w,h=map(int,size.split())
        if magic!=b'P6' or maxval!=b'255' or len(pixels)!=w*h*3:
            raise ValueError(f'Invalid capture: {relative}')
        header=b''.join(pixels[(y*w+24)*3:(y*w+min(w,224))*3] for y in range(16,min(h,32)))
        header_keys.append(hashlib.sha256(header).hexdigest())
        edges=[]
        for y in range(64,min(h,185)):
            row=pixels[y*w*3:(y+1)*w*3]
            changes=[x for x in range(1,w) if row[x*3:x*3+3]!=row[(x-1)*3:x*3]]
            if len(changes)==1: edges.append(changes[0])
        item={'file':relative,'width':w,'height':h,'single_edge_rows':len(edges),
              'edge_min':min(edges) if edges else None,'edge_max':max(edges) if edges else None,
              'image_sha256':hashlib.sha256(pixels).hexdigest()}
        result['captures'].append(item)
        print(Path(relative).stem,':',len(edges),'single-edge rows; range',item['edge_min'],item['edge_max'])
    if len(set(header_keys))!=16:
        raise ValueError('The ROM did not show 16 distinct mode/page headers; inspect the captures')
    (out/'compat-report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(out/'compat-report.json')


if __name__=='__main__': main()
