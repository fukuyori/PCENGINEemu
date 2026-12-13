#!/usr/bin/env python3
"""CPU-observed non-immediate DMA, completion/ACK, and complete data readback."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from dma_timing_demo import make_dma_timing_demo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--play', type=Path, default=Path('emu/pce/play.fs'))
    args = parser.parse_args()
    folder = ROOT / 'build' / 'dma-timing'; folder.mkdir(parents=True, exist_ok=True)
    rom = folder / 'timing.pce'; ppm = folder / 'timing.ppm'
    rom.write_bytes(make_dma_timing_demo())
    script = folder / 'timing.fs'
    script.write_text('''TRUE CONSTANT NO-PLAY-START
S" ''' + str(args.play.resolve()) + '''" INCLUDED ALSO PCE DEFINITIONS
VARIABLE DMA-TRACE-START
: DRAIN 0 PCM-SIZE ! ;
: TRACE-IO! { val port -- }
 VSELECT @ 18 = port 3 = AND { starts }
 val port MACHINE-IO!
 starts IF MASTER-CLOCK @ DMA-TRACE-START !
 ." START " MASTER-CLOCK @ . CR THEN ;
: TRACE-IO@ { port -- val }
 port MACHINE-IO@
 port 0= DMA-TRACE-START @ 0<> AND IF
 ." STATUS " MASTER-CLOCK @ DMA-TRACE-START @ - . DUP 16 AND . CR THEN ;
NEXT-ARG LOAD-ROM RESET ' DRAIN IS PCM-FULL
' TRACE-IO! IS IO! ' TRACE-IO@ IS IO@
: RUN 5 0 DO RUN-FRAME DRAIN LOOP ; RUN
S" ''' + str(ppm) + '''" DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM
: RESULT ." RESULT " 5 0 DO RAM I + C@ . LOOP CR ; RESULT
: COPIES ." COPIES " 128 0 DO RAM 256 + I + C@ . LOOP CR ; COPIES
: VERIFIED DEPTH IF -4799 THROW THEN ; VERIFIED BYE
''')
    r = subprocess.run([args.sigma, str(script), str(rom)], cwd=ROOT,
                       text=True, capture_output=True, timeout=30)
    if r.returncode:
        raise RuntimeError(r.stdout + r.stderr)
    lines = r.stdout.splitlines()
    recorded = list(map(int, next(line for line in lines if line.startswith('RESULT ')).split()[1:]))
    copied = bytes(map(int, next(line for line in lines if line.startswith('COPIES ')).split()[1:]))
    statuses = [list(map(int, line.split()[1:])) for line in lines if line.startswith('STATUS ')]
    starts = [int(line.split()[1]) for line in lines if line.startswith('START ')]
    wanted = b''.join(struct.pack('<H', (0x1234 + i*257) & 0xFFFF) for i in range(64))
    magic, size, maxval, pixels = ppm.read_bytes().split(b'\n', 3)
    if (magic, size, maxval) != (b'P6', b'64 32', b'255'):
        raise AssertionError(('PPM geometry', magic, size, maxval))
    wanted_pixels = bytes([0, 255, 0]) * 2048
    mismatched = sum(pixels[i:i+3] != wanted_pixels[i:i+3] for i in range(0, len(pixels), 3))
    report = {'cpu_status_bytes': recorded[:3], 'done_marker': recorded[3], 'pass_flag': recorded[4],
              'start_observed_master_clocks': starts, 'status_elapsed_clocks_and_dv': statuses,
              'readback_bytes': len(copied), 'readback_matches': copied == wanted,
              'image_sha256': hashlib.sha256(pixels).hexdigest(), 'pixels': 2048,
              'mismatched_pixels': mismatched,
              'scope': 'adopted staged model non-immediacy, status and CPU readback; not hardware timing accuracy'}
    (folder / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print('DMA timing CPU status:', recorded, 'elapsed/DV:', statuses,
          'copied bytes:', len(copied), 'pixel mismatches:', mismatched, flush=True)
    if len(starts) != 1 or len(statuses) != 3:
        raise AssertionError('unexpected DMA/status trace')
    if not (0 < statuses[0][0] < 1024 and statuses[1][0] > 1024):
        raise AssertionError('CPU status reads do not bracket the adopted 1024-clock transfer')
    if recorded != [0, 16, 0, 0xA5, 1] or [s[1] for s in statuses] != [0, 16, 0]:
        raise AssertionError('DMA completion is immediate or status/ack failed')
    if copied != wanted or pixels != wanted_pixels:
        raise AssertionError('DMA ROM CPU data readback or pass frame failed')
    print('DMA timing ROM: 128 readback bytes and 2048 pass pixels matched, 0 failures')


if __name__ == '__main__':
    main()
