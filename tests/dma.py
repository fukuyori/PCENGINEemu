#!/usr/bin/env python3
"""Observe CPU-recorded DMA status and a green pass frame from an original ROM."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from dma_demo import make_dma_demo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--play', type=Path, default=Path('emu/pce/play.fs'))
    args = parser.parse_args()
    folder = ROOT / 'build' / 'dma'; folder.mkdir(parents=True, exist_ok=True)
    rom = folder / 'flags.pce'; ppm = folder / 'flags.ppm'
    rom.write_bytes(make_dma_demo())
    script = folder / 'flags.fs'
    script.write_text('''TRUE CONSTANT NO-PLAY-START
S" ''' + str(args.play.resolve()) + '''" INCLUDED ALSO PCE DEFINITIONS
: DRAIN 0 PCM-SIZE ! ;
NEXT-ARG LOAD-ROM RESET ' DRAIN IS PCM-FULL
: RUN 5 0 DO RUN-FRAME DRAIN LOOP ; RUN
S" ''' + str(ppm) + '''" DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM
: RESULT ." RESULT " 6 0 DO RAM I + C@ . LOOP CR ; RESULT
." COPIES " $4100 VR@ . $4200 VR@ . CR
: VERIFIED DEPTH IF -4799 THROW THEN ; VERIFIED BYE
''')
    run = subprocess.run([args.sigma, str(script), str(rom)], cwd=ROOT,
                         text=True, capture_output=True, timeout=30)
    if run.returncode:
        raise RuntimeError(run.stdout + run.stderr)
    result_line = next(line for line in run.stdout.splitlines() if line.startswith('RESULT '))
    recorded = list(map(int, result_line.split()[1:]))
    copies_line = next(line for line in run.stdout.splitlines() if line.startswith('COPIES '))
    copies = list(map(int, copies_line.split()[1:]))
    magic, size, maxval, pixels = ppm.read_bytes().split(b'\n', 3)
    if (magic, size, maxval) != (b'P6', b'64 32', b'255'):
        raise AssertionError(('PPM geometry', magic, size, maxval))
    wanted_pixels = bytes([0, 255, 0]) * (64*32)
    mismatched = sum(pixels[i:i+3] != wanted_pixels[i:i+3] for i in range(0, len(pixels), 3))
    report = {'cpu_status_bytes': recorded[:4], 'done_marker': recorded[4],
              'pass_flag': recorded[5], 'copied_words': copies,
              'pixels': 2048, 'mismatched_pixels': mismatched,
              'image_sha256': hashlib.sha256(pixels).hexdigest(),
              'scope': 'completion flag gating and status acknowledgement; not DMA duration'}
    (folder / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print('DMA CPU status:', recorded, 'copies:', copies,
          'green-screen pixel mismatches:', mismatched, flush=True)
    if recorded != [0, 0, 16, 0, 0xA5, 1] or copies != [0x1234, 0x1234]:
        raise AssertionError('DMA status gating/acknowledgement or copy failed')
    if pixels != wanted_pixels:
        raise AssertionError('DMA ROM did not render its green pass frame')
    print('DMA ROM CPU status and 2048 pass pixels matched, 0 failures')


if __name__ == '__main__':
    main()
