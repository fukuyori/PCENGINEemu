#!/usr/bin/env python3
"""Compare zero/blank rows with a frozen renderer, including exact VRAM reads."""
import argparse
import hashlib
import importlib.util
import json
import struct
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('render', ROOT/'tests/render.py')
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)
FIXTURE = r'''
: VE-LINE { width-kind kind timed mono -- }
 VIDEO-RESET mono CCONTROL !
 FIX-WIDTHS width-kind CELLS + @ WIDTH !
 32 0 DO $100 I 1 AND + I VR! LOOP
 kind 3 = kind 5 >= OR IF 8 0 DO $00FF $1000 I + VR! LOOP THEN
 kind 5 >= IF 32 0 DO kind 5 = IF $10100 ELSE $1F100 THEN VRAM I CELLS + ! LOOP THEN
 kind 1 = IF $038 ELSE 0 THEN 0 COLOR! $1C0 1 COLOR!
 RGB LINE-RGB 512 CELLS MOVE
 kind 2 < IF 0 ELSE kind 4 = IF 192 ELSE 128 THEN THEN 5 REG!
 5 REG@ DISPLAY-ENABLE ! 0 MWR-LATCH ! timed TIMED-PALETTE !
 timed IF 100 LINE-CLOCK ! $007 1 COLOR! THEN
 PIXELS MAX-W MAX-H * CELLS $A5 FILL FRAME-RGB MAX-W MAX-H * 4 * $A5 FILL
 0 FIX-READS ! 0 FIX-READ-HASH ! 0 7 RENDER-LINE 7 FIX-RECORD
 1 FIX-CASE +! ;
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', type=Path, default=ROOT)
    p.add_argument('--candidate',type=Path,default=ROOT)
    p.add_argument('--extra-palette-cases',action='store_true')
    p.add_argument('--check-pair-table',action='store_true')
    p.add_argument('--sigma', default='sigma')
    p.add_argument('--output', type=Path, default=ROOT/'build/video-erase')
    args = p.parse_args(); out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    common = {q.name:q.read_bytes() for q in (args.candidate/'emu/pce').glob('*.fs')}
    kinds=7 if args.extra_palette_cases else 5;count=12*kinds*4
    report = {'cases':count, 'scope':'blank and zero rows, mono, timed events, 12 widths and row sentinels; exact VRAM read sequence',
              'common_source_sha256':{name:hashlib.sha256(data).hexdigest() for name,data in common.items() if name!='video.fs'}, 'variants':{}}
    results = {}
    for label in ('before', 'after'):
        folder = out/label; core = folder/'emu/pce'; core.mkdir(parents=True, exist_ok=True)
        for name,data in common.items(): (core/name).write_bytes(data)
        video = (args.baseline/'emu/pce/video.fs').read_bytes() if label == 'before' else common['video.fs']
        (core/'video.fs').write_text(render.instrument_video(video.decode()))
        target = folder/'state.bin'
        # Explicit cases avoid depending on nested loop index extensions.
        calls = '\n'.join(f'{w} {k} {t} {m} VE-LINE' for w in range(12)
                          for k in range(kinds) for t in (0,-1) for m in (0,128))
        text = 'INCLUDE emu/pce/pce.fs\n'+render.FIXTURE+FIXTURE
        text += f'\nS" {target}" W/O BIN CREATE-FILE THROW FIX-FD !\n'
        text += f'[DEFINED] VIDEO-ERASE [IF] {int(label == "after")} VIDEO-ERASE ! [THEN]\n'
        # Reset clears counters; collect each case's coverage before the next reset.
        text += 'VARIABLE VE-ZEROS VARIABLE VE-ROWS\n: VE-TEST\n'
        for call in calls.splitlines():
            text += call+'\n'
            if label == 'after':
                text += 'VIDEO-ZERO-TILES @ VE-ZEROS +! VIDEO-ERASE-ROWS @ VE-ROWS +!\n'
        text += '; VE-TEST FIX-FD @ CLOSE-FILE THROW\n'
        if label=='after' and args.check_pair_table:
            table=folder/'pair-table.bin'
            text+=f'S" {table}" W/O BIN CREATE-FILE THROW FIX-FD ! BG-PAIR-TABLE 65536 FIX-FD @ WRITE-FILE THROW FIX-FD @ CLOSE-FILE THROW\n'
        text += 'DEPTH . FIX-CASE @ . VE-ZEROS @ . VE-ROWS @ . BYE\n'
        driver=folder/'run.fs';driver.write_text(text)
        run=subprocess.run([args.sigma,str(driver)],cwd=folder,capture_output=True,text=True,timeout=60)
        (folder/'stdout.txt').write_text(run.stdout+run.stderr)
        fields=run.stdout.split()
        if run.returncode or len(fields)!=4 or fields[:2]!=['0',str(count)]:raise RuntimeError(run.stdout+run.stderr)
        if label=='after' and min(map(int,fields[2:]))<=0:raise AssertionError('optimization not exercised')
        results[label]=target.read_bytes()
        report['variants'][label]={'video_sha256':hashlib.sha256(video).hexdigest(), 'result_sha256':hashlib.sha256(results[label]).hexdigest(), 'bytes':len(results[label]), 'zero_tiles':int(fields[2]), 'black_rows':int(fields[3])}
    if results['before']!=results['after']:raise AssertionError('row/fetch/state/sentinel difference')
    if args.check_pair_table:
        wanted=b''.join(struct.pack('<qq',(byte&15)|(palette*16) if byte&15 else 0,
                                    (byte>>4)|(palette*16) if byte>>4 else 0)
                        for palette in range(16) for byte in range(256))
        if table.read_bytes()!=wanted:raise AssertionError('independent pair expansion table mismatch')
        report['pair_table_entries']=4096
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(count,'blank/zero row cases, state, sentinels and exact VRAM reads matched')


if __name__=='__main__':main()
