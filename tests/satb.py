#!/usr/bin/env python3
"""CPU SATB status around the adopted staged transfer, with complete SATB data."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from satb_demo import make_satb_demo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--play', type=Path, default=Path('emu/pce/play.fs'))
    args = parser.parse_args()
    folder = ROOT / 'build' / 'satb'; folder.mkdir(parents=True, exist_ok=True)
    rom = folder / 'timing.pce'; ppm = folder / 'timing.ppm'
    rom.write_bytes(make_satb_demo())
    script = folder / 'timing.fs'
    script.write_text('''TRUE CONSTANT NO-PLAY-START
S" ''' + str(args.play.resolve()) + '''" INCLUDED ALSO PCE DEFINITIONS
VARIABLE SATB-TRACE-START
: DRAIN 0 PCM-SIZE ! ;
: TRACE-IO@ { port -- val }
 port MACHINE-IO@
 port 0= IF
  DUP 32 AND SATB-TRACE-START @ 0= AND IF
   MASTER-CLOCK @ LINE-CLOCK @ - SATB-TRACE-START !
   ." START " SATB-TRACE-START @ . CR
  THEN
  SATB-TRACE-START @ IF
   ." STATUS " MASTER-CLOCK @ SATB-TRACE-START @ - . DUP 8 AND . CR
  THEN
 THEN ;
NEXT-ARG LOAD-ROM RESET ' DRAIN IS PCM-FULL ' TRACE-IO@ IS IO@
: RUN 5 0 DO RUN-FRAME DRAIN LOOP ; RUN
S" ''' + str(ppm) + '''" DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM
: RESULT ." RESULT " 5 0 DO RAM I + C@ . LOOP CR ; RESULT
: DUMP-SATB ." SATB " 256 0 DO SATB I CELLS + @ . LOOP CR ; DUMP-SATB
: VERIFIED DEPTH IF -4799 THROW THEN ; VERIFIED BYE
''')
    r = subprocess.run([args.sigma, str(script), str(rom)], cwd=ROOT,
                       text=True, capture_output=True, timeout=30)
    if r.returncode:
        raise RuntimeError(r.stdout + r.stderr)
    lines = r.stdout.splitlines()
    recorded = list(map(int, next(line for line in lines if line.startswith('RESULT ')).split()[1:]))
    copied = list(map(int, next(line for line in lines if line.startswith('SATB ')).split()[1:]))
    statuses = [list(map(int, line.split()[1:])) for line in lines if line.startswith('STATUS ')]
    starts = [int(line.split()[1]) for line in lines if line.startswith('START ')]
    wanted = [(0x3300 + i*197) & 0xFFFF for i in range(256)]
    magic, size, maxval, pixels = ppm.read_bytes().split(b'\n', 3)
    if (magic, size, maxval) != (b'P6', b'64 32', b'255'):
        raise AssertionError(('PPM geometry', magic, size, maxval))
    wanted_pixels = bytes([0, 255, 0]) * 2048
    mismatched = sum(pixels[i:i+3] != wanted_pixels[i:i+3] for i in range(0, len(pixels), 3))
    report = {'cpu_status_bytes': recorded[:3], 'done_marker': recorded[3], 'pass_flag': recorded[4],
              'vblank_line_start_master_clocks': starts, 'status_elapsed_clocks_and_ds': statuses,
              'satb_words': len(copied), 'satb_matches': copied == wanted,
              'image_sha256': hashlib.sha256(pixels).hexdigest(), 'pixels': 2048,
              'mismatched_pixels': mismatched,
              'scope': 'adopted 4096-clock staged completion versus old 5460-clock delay; not hardware timing accuracy'}
    (folder / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print('SATB CPU status:', recorded, 'elapsed/DS:', statuses,
          'SATB words:', len(copied), 'pixel mismatches:', mismatched, flush=True)
    if len(starts) != 1 or len(statuses) != 4:
        raise AssertionError('unexpected SATB/status trace')
    # First trace entry is the CPU read that noticed VBlank. Remaining entries
    # are the three explicit DS samples recorded by the ROM.
    samples = statuses[1:]
    if not (0 <= statuses[0][0] < 100 and 0 < samples[0][0] < 4096
            and 4096 < samples[1][0] < 5460):
        raise AssertionError('CPU samples do not bracket staged completion and fixed delay')
    if recorded != [0, 8, 0, 0xA5, 1] or [s[1] for s in statuses] != [0, 0, 8, 0]:
        raise AssertionError('SATB completion/acknowledgement differs from staged model')
    if copied != wanted or pixels != wanted_pixels:
        raise AssertionError('SATB data or green pass frame mismatch')
    print('SATB ROM: 256 words and 2048 pass pixels matched, 0 failures')


if __name__ == '__main__':
    main()
