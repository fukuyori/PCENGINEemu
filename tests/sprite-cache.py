#!/usr/bin/env python3
"""Run static-cache assertions with VRAM tracing in an isolated core copy."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sigma', default='sigma')
    p.add_argument('--output', type=Path, default=ROOT/'build/sprite-cache')
    args = p.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    source = out/'source'
    if source.exists():
        shutil.rmtree(source)
    shutil.copytree(ROOT/'emu/pce', source/'emu/pce')
    (source/'tests').mkdir()
    for filename in ['sprites.fs', 'sprite-cache.fs']:
        shutil.copyfile(ROOT/'tests'/filename, source/'tests'/filename)
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted((source/'emu/pce').glob('*.fs'))}
    video = source/'emu/pce/video.fs'
    text = video.read_text()
    marker = ': VR@ '
    if text.count(marker) != 1:
        raise RuntimeError('VRAM trace marker changed')
    text = text.replace(marker, '''VARIABLE SC-TRACE-COUNT VARIABLE SC-TRACE-ENABLED
CREATE SC-TRACE-ADDRESSES 64 CELLS ALLOT
: SC-TRACE-READ ( address -- address )
 SC-TRACE-ENABLED @ IF
  SC-TRACE-COUNT @ 64 >= IF -4798 THROW THEN
  DUP SC-TRACE-ADDRESSES SC-TRACE-COUNT @ CELLS + ! 1 SC-TRACE-COUNT +!
 THEN ;
: VR@ SC-TRACE-READ ''')
    video.write_text(text)
    definitions = (ROOT/'tests/run.fs').read_text().split(': TEST-BUS')[0]
    driver = definitions + '''
: VD! 0 VDC! DUP 255 AND 2 VDC! 8 RSHIFT 3 VDC! ;
INCLUDE tests/sprites.fs
INCLUDE tests/sprite-cache.fs
TEST-SPRITE-CACHE DEPTH 0 S" stack balance" CHECK
CHECKS @ . FAILURES @ . BYE
'''
    script = source/'test.fs'; script.write_text(driver)
    run = subprocess.run([args.sigma, str(script)], cwd=source,
                         capture_output=True, text=True, timeout=120)
    (out/'stdout.txt').write_text(run.stdout+run.stderr)
    words = run.stdout.split()
    if run.returncode or len(words) != 2 or words[1] != '0':
        raise RuntimeError(run.stdout+run.stderr)
    report = {'checks': int(words[0]), 'failures': 0, 'source_sha256': hashes,
              'instrumented_video_sha256': hashlib.sha256(video.read_bytes()).hexdigest(),
              'scope': 'optional static snapshot; original renderer remains unchanged',
              'read_contract': 'cropped sprite: cache 4 plane reads, original renderer 0; cache drawing 0',
              'assertion_sha256': hashlib.sha256((source/'tests/sprite-cache.fs').read_bytes()).hexdigest()}
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(report['checks'], 'checks passed, including exact isolated VRAM read addresses')


if __name__ == '__main__':
    main()
