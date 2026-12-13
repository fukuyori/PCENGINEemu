#!/usr/bin/env python3
"""Full-frame CPU ROM checks of CM switches at intentionally late line phases."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from mwr_demo import make_mwr_demo, MODES


def expected(mode):
    # Test-owned output colors; high CG color bits retain their positions.
    words = [0, 0x038, 0x1C0, 0x007, 0x1FF, 0x1C7, 0x03F, 0x1F8,
             0x092, 0x124, 0x16D, 0x0DB, 0x1B6, 0x049, 0x0E4, 0x11B]
    out = bytearray()
    for y in range(32):
        for x in range(64):
            high_pair = (mode == 'cg1-cg0') ^ (y >= 17)
            tile = ((x//8) + (y//8)) % 2
            source = (x%8 + 3*(y%8) + 5*tile) % 16
            color = source & (12 if high_pair else 3)
            word = words[color] if color else 0x049
            out.extend(((word >> 3 & 7)*255//7, (word >> 6 & 7)*255//7, (word & 7)*255//7))
    return bytes(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--play', type=Path, default=Path('emu/pce/play.fs'))
    args = parser.parse_args()
    folder = ROOT / 'build' / 'mwr'; folder.mkdir(parents=True, exist_ok=True)
    reports = []; failures = []
    for mode in MODES:
        first = 131 if mode == 'cg1-cg0' else 3
        second = 3 if mode == 'cg1-cg0' else 131
        rom = folder / (mode + '.pce'); ppm = folder / (mode + '.ppm')
        image, labels = make_mwr_demo(mode, with_labels=True); rom.write_bytes(image)
        script = folder / (mode + '.fs')
        script.write_text('''TRUE CONSTANT NO-PLAY-START
S" ''' + str(args.play.resolve()) + '''" INCLUDED ALSO PCE DEFINITIONS
\\ A missing old latch gets a diagnostic-only cell, not emulated behavior.
[UNDEFINED] MWR-LATCH [IF]
 TRUE CONSTANT MWR-LATCH-SHIM VARIABLE MWR-LATCH
[ELSE] FALSE CONSTANT MWR-LATCH-SHIM [THEN]
: DRAIN 0 PCM-SIZE ! ;
: TRACE-IO! { val port -- }
 val port MACHINE-IO!
 PC @ ''' + str(labels['late-cm-write'] + 2) + ''' = FRAME# @ 0> AND IF
  ." WRITE " FRAME# @ . MASTER-CLOCK @ . CYCLES @ .
  SCANLINE @ VISIBLE-START - . LINE-CLOCK @ . 9 REG@ . MWR-LATCH @ . CR
 THEN ;
NEXT-ARG LOAD-ROM RESET ' DRAIN IS PCM-FULL ' TRACE-IO! IS IO!
: RUN 5 0 DO RUN-FRAME DRAIN LOOP ; RUN
S" ''' + str(ppm) + '''" DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM
." SHIM " MWR-LATCH-SHIM . CR
: VERIFIED DEPTH IF -4799 THROW THEN ; VERIFIED BYE
''')
        r = subprocess.run([args.sigma, str(script), str(rom)], cwd=ROOT,
                           text=True, capture_output=True, timeout=30)
        if r.returncode:
            raise RuntimeError(r.stdout + r.stderr)
        lines = r.stdout.splitlines()
        writes = [list(map(int, line.split()[1:])) for line in lines if line.startswith('WRITE ')]
        shim = bool(int(next(line for line in lines if line.startswith('SHIM ')).split()[1]))
        magic, size, maxval, pixels = ppm.read_bytes().split(b'\n', 3)
        if (magic, size, maxval) != (b'P6', b'64 32', b'255'):
            raise AssertionError((mode, 'PPM geometry', magic, size, maxval))
        wanted = expected(mode)
        if len(pixels) != len(wanted):
            raise AssertionError((mode, 'pixel byte count', len(pixels)))
        mismatch_rows = [y for y in range(32) if pixels[y*192:(y+1)*192] != wanted[y*192:(y+1)*192]]
        valid_trace = ([w[0] for w in writes] == [1, 2, 3, 4]
                       and all(w[3] == 16 and 448 < w[4] < 1365 and w[5] == second
                               and w[6] == first for w in writes))
        reports.append({'mode': mode, 'pixels': 2048, 'mismatched_rows': mismatch_rows,
                        'write_frame_master_cpu_cycles_row_phase_raw_effective': writes,
                        'trace_matches': valid_trace, 'old_latch_diagnostic_cell': shim,
                        'image_sha256': hashlib.sha256(pixels).hexdigest(),
                        'expected_sha256': hashlib.sha256(wanted).hexdigest(),
                        'scope': 'adopted CM scanline latch integration; not hardware phase measurement'})
        print(mode, 'mismatched rows:', mismatch_rows, 'late write traces:', writes, flush=True)
        if mismatch_rows or not valid_trace:
            failures.append(mode)
    (folder / 'report.json').write_text(json.dumps(reports, indent=2) + '\n')
    if failures:
        raise AssertionError('MWR CM line-latch failures: ' + ', '.join(failures))
    print('4096 MWR CM ROM pixels and late CPU write traces matched, 0 failures')


if __name__ == '__main__':
    main()
