#!/usr/bin/env python3
"""Compare late-scroll original ROMs with independent complete expected frames."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from scroll_demo import make_scroll_demo, MODES


def expected(mode):
    # Test-owned RGB values; do not use VCE conversion or emulator tile helpers.
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
    pixels = bytearray()
    for y in range(32):
        for x in range(64):
            if mode == 'bxr':
                index = ((x + (8 if y >= 17 else 0)) // 8) % 2
            else:
                source_y = y - 16 if y >= 17 else y
                index = (source_y // 8) % 4
            pixels.extend(colors[index])
    return bytes(pixels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--play', type=Path, default=Path('emu/pce/play.fs'),
                        help='alternate entry for checking an extracted earlier revision')
    args = parser.parse_args()
    folder = ROOT / 'build' / 'scroll'; folder.mkdir(parents=True, exist_ok=True)
    results = []
    failures = []
    for mode in MODES:
        rom = folder / (mode + '.pce'); ppm = folder / (mode + '.ppm')
        rom.write_bytes(make_scroll_demo(mode))
        r = subprocess.run([args.sigma, str(args.play), '--headless', '--frames', '5',
                            '--ppm', str(ppm), str(rom)], cwd=ROOT,
                           text=True, capture_output=True, timeout=30)
        if r.returncode:
            raise RuntimeError(r.stdout + r.stderr)
        magic, size, maxval, pixels = ppm.read_bytes().split(b'\n', 3)
        if (magic, size, maxval) != (b'P6', b'64 32', b'255'):
            raise AssertionError((mode, 'PPM geometry', magic, size, maxval))
        wanted = expected(mode)
        if len(pixels) != len(wanted):
            raise AssertionError((mode, 'pixel byte count', len(pixels)))
        mismatch_rows = [y for y in range(32) if pixels[y*64*3:(y+1)*64*3] != wanted[y*64*3:(y+1)*64*3]]
        result = {'mode': mode, 'pixels': 64*32, 'mismatch_rows': mismatch_rows,
                  'image_sha256': hashlib.sha256(pixels).hexdigest(),
                  'expected_sha256': hashlib.sha256(wanted).hexdigest()}
        trace = folder / (mode + '-trace.fs')
        trace.write_text('''TRUE CONSTANT NO-PLAY-START
S" ''' + str(args.play.resolve()) + '''" INCLUDED ALSO PCE DEFINITIONS
: DRAIN 0 PCM-SIZE ! ;
: TRACE-IO! { val port -- }
 val port MACHINE-IO!
 FRAME# @ 0> port 3 AND 2 = AND VSELECT @ ''' + str(7 if mode == 'bxr' else 8) + ''' = AND
 SCANLINE @ VISIBLE-START - 16 = AND IF
 ." WRITE " FRAME# @ . LINE-CLOCK @ . val . CR THEN ;
NEXT-ARG LOAD-ROM RESET ' TRACE-IO! IS IO! ' DRAIN IS PCM-FULL
: RUN 5 0 DO RUN-FRAME DRAIN LOOP ; RUN
: VERIFIED DEPTH IF -4799 THROW THEN ; VERIFIED BYE
''')
        traced = subprocess.run([args.sigma, str(trace), str(rom)], cwd=ROOT,
                                text=True, capture_output=True, timeout=30)
        if traced.returncode:
            raise RuntimeError(traced.stdout + traced.stderr)
        writes = [list(map(int, line.split()[1:])) for line in traced.stdout.splitlines()
                  if line.startswith('WRITE ')]
        # Frame zero contains initialization; frames 1..4 must each change the
        # register after all 64 pixels have been output (192 + 64*4 = 448).
        if ([w[0] for w in writes] != [1, 2, 3, 4]
                or not all(448 < w[1] < 1365 and w[2] == (8 if mode == 'bxr' else 0)
                           for w in writes)):
            raise AssertionError((mode, 'late write timing', writes))
        result['late_write_frame_phase_value'] = writes
        results.append(result)
        print(f'{mode}: 2048 pixels, mismatched rows={mismatch_rows}', flush=True)
        if mismatch_rows:
            failures.append(mode)
    (folder / 'report.json').write_text(json.dumps(results, indent=2) + '\n')
    if failures:
        raise AssertionError('late scroll changed pixels in: ' + ', '.join(failures))
    print('4096 scroll ROM pixels matched, 0 failures')


if __name__ == '__main__':
    main()
