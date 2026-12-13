#!/usr/bin/env python3
"""CPU ROM proving display-window DMA pause/resume in the adopted model."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from dma_window_demo import make_dma_window_demo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--play', type=Path, default=Path('emu/pce/play.fs'))
    args = parser.parse_args()
    folder = ROOT / 'build' / 'dma-windows'; folder.mkdir(parents=True, exist_ok=True)
    rom = folder / 'windows.pce'; ppm = folder / 'windows.ppm'
    image, labels = make_dma_window_demo(with_labels=True); rom.write_bytes(image)
    sample_cases = '\n'.join('PC @ ' + str(labels[name + '-status'] + 3)
                             + ' = IF ." ' + tag + ' " TRACE-SAMPLE THEN'
                             for name, tag in [('early', 'EARLY'), ('late', 'LATE'), ('ack', 'ACK')])
    sample_cases += ('\nPC @ ' + str(labels['dma-vblank'] + 3)
                     + ' = IF DUP 32 AND IF ." VBLANK " TRACE-SAMPLE THEN THEN')
    script = folder / 'windows.fs'
    script.write_text('''TRUE CONSTANT NO-PLAY-START
S" ''' + str(args.play.resolve()) + '''" INCLUDED ALSO PCE DEFINITIONS
VARIABLE DMA-TRACE-START
: DRAIN 0 PCM-SIZE ! ;
: TRACE-SAMPLE
 MASTER-CLOCK @ DMA-TRACE-START @ - . FRAME# @ .
 SCANLINE @ VISIBLE-START - . LINE-CLOCK @ . DUP 16 AND . CR ;
: TRACE-IO! { val port -- }
 VSELECT @ 18 = port 3 = AND { starts }
 val port MACHINE-IO!
 starts IF MASTER-CLOCK @ DMA-TRACE-START !
 ." START " MASTER-CLOCK @ . FRAME# @ .
 SCANLINE @ VISIBLE-START - . LINE-CLOCK @ . CR THEN ;
: TRACE-IO@ { port -- val }
 port MACHINE-IO@
 port 0= IF
''' + sample_cases + '''
 THEN ;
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
    def values(tag):
        return [list(map(int, line.split()[1:])) for line in lines if line.startswith(tag + ' ')]
    recorded = values('RESULT')[0]; copied = bytes(values('COPIES')[0])
    starts = values('START'); early = values('EARLY'); late = values('LATE'); ack = values('ACK')
    vblank = values('VBLANK')
    wanted = b''.join(struct.pack('<H', (0x2468 + i*313) & 0xFFFF) for i in range(64))
    magic, size, maxval, pixels = ppm.read_bytes().split(b'\n', 3)
    if (magic, size, maxval) != (b'P6', b'64 32', b'255'):
        raise AssertionError(('PPM geometry', magic, size, maxval))
    wanted_pixels = bytes([0, 255, 0]) * 2048
    mismatched = sum(pixels[i:i+3] != wanted_pixels[i:i+3] for i in range(0, len(pixels), 3))
    report = {'cpu_status_bytes': recorded[:3], 'done_marker': recorded[3], 'pass_flag': recorded[4],
              'start_master_frame_picture_row_phase': starts,
              'early_elapsed_frame_picture_row_phase_dv': early,
              'vblank_elapsed_frame_picture_row_phase_dv': vblank,
              'late_elapsed_frame_picture_row_phase_dv': late,
              'ack_elapsed_frame_picture_row_phase_dv': ack,
              'readback_bytes': len(copied), 'readback_matches': copied == wanted,
              'image_sha256': hashlib.sha256(pixels).hexdigest(), 'pixels': 2048,
              'mismatched_pixels': mismatched,
              'scope': 'adopted active-display stop and VBlank resume; not exact hardware phases'}
    (folder / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print('DMA windows CPU status:', recorded, 'start:', starts, 'early:', early,
          'vblank:', vblank, 'late:', late, 'ack:', ack, 'pixel mismatches:', mismatched, flush=True)
    if not all(len(samples) == 1 for samples in [starts, early, vblank, late, ack]):
        raise AssertionError('unexpected DMA/start/status trace')
    if not (starts[0][1] >= 1 and starts[0][2] == 16
            and early[0][0] > 1024 and early[0][1] >= 1 and 0 <= early[0][2] < 32
            and vblank[0][2] >= 32 and late[0][2] >= 32 and ack[0][2] >= 32
            and early[0][0] < vblank[0][0] < late[0][0]):
        raise AssertionError('status reads do not sample active and blanking windows')
    if (recorded != [0, 16, 0, 0xA5, 1]
            or [early[0][-1], vblank[0][-1], late[0][-1], ack[0][-1]] != [0, 0, 16, 0]):
        raise AssertionError('DMA was not suspended/resumed or completion ACK failed')
    if copied != wanted or pixels != wanted_pixels:
        raise AssertionError('DMA CPU readback or green pass frame mismatch')
    print('DMA windows ROM: 128 readback bytes and 2048 pass pixels matched, 0 failures')


if __name__ == '__main__':
    main()
