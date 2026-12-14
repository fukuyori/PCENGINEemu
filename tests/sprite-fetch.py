#!/usr/bin/env python3
"""Isolated explicit sprite-fetch edges and exact VRAM-read assertions."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--output', type=Path, default=ROOT/'build/sprite-fetch-edges')
    args = parser.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    source = out/'source'
    if source.exists():
        shutil.rmtree(source)
    initial = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted((ROOT/'emu/pce').glob('*.fs'))}
    shutil.copytree(ROOT/'emu/pce', source/'emu/pce')
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted((source/'emu/pce').glob('*.fs'))}
    current = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted((ROOT/'emu/pce').glob('*.fs'))}
    if hashes != initial or current != initial:
        raise RuntimeError('source changed during freeze')
    (source/'tests').mkdir()
    shutil.copyfile(ROOT/'tests/sprite-fetch.fs', source/'tests/sprite-fetch.fs')
    video = source/'emu/pce/video.fs'; text = video.read_text()
    marker = ': VR@ '
    if text.count(marker) != 1:
        raise RuntimeError('VRAM trace marker changed')
    video.write_text(text.replace(marker, '''VARIABLE SFT-TRACE-COUNT VARIABLE SFT-TRACE-ON
CREATE SFT-TRACE-ADDR 64 CELLS ALLOT
: SFT-TRACE ( address -- address )
 SFT-TRACE-ON @ IF
  SFT-TRACE-COUNT @ 64 >= IF -4798 THROW THEN
  DUP SFT-TRACE-COUNT @ CELLS SFT-TRACE-ADDR + ! 1 SFT-TRACE-COUNT +!
 THEN ;
: VR@ SFT-TRACE '''))
    driver = '''INCLUDE emu/pce/pce.fs
ALSO PCE DEFINITIONS
VARIABLE CHECKS VARIABLE FAILURES
: EQ { got expected -- } 1 CHECKS +! got expected <> IF
 1 FAILURES +! ." mismatch " got . expected . CR THEN ;
INCLUDE tests/sprite-fetch.fs
TEST-SPRITE-FETCH DEPTH 0 EQ
CHECKS @ . FAILURES @ . BYE
'''
    script = source/'test.fs'; script.write_text(driver)
    run = subprocess.run([args.sigma, str(script)], cwd=source,
                         capture_output=True, text=True, timeout=30)
    (out/'stdout.txt').write_text(run.stdout+run.stderr)
    words = run.stdout.split()
    if run.returncode or len(words) != 2 or words[1] != '0':
        raise AssertionError(run.stdout+run.stderr)
    report = {'checks': int(words[0]), 'failures': 0, 'source_sha256': hashes,
              'assertion_sha256': hashlib.sha256((source/'tests/sprite-fetch.fs').read_bytes()).hexdigest(),
              'instrumented_video_sha256': hashlib.sha256(video.read_bytes()).hexdigest(),
              'scope': 'explicit aligned windows; not hardware timing validation'}
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(report['checks'], 'explicit fetch checks passed with exact read addresses')


if __name__ == '__main__':
    main()
