#!/usr/bin/env python3
"""Full expected-image checks for original static MWR plane-selection ROMs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from modes_demo import make_modes_demo, MODES


def expected(mode):
    # Independent test-owned RGB fixture. Colors 0/1/2/3 and 0/4/8/12 differ.
    color_words = [0, 0x038, 0x1C0, 0x007, 0x1FF, 0x1C7, 0x03F, 0x1F8,
                   0x092, 0x124, 0x16D, 0x0DB, 0x1B6, 0x049, 0x0E4, 0x11B]
    def rgb(value):
        return bytes(((value >> 3 & 7)*255//7, (value >> 6 & 7)*255//7,
                      (value & 7)*255//7))
    backdrop = rgb(0x049)
    out = bytearray()
    for y in range(32):
        for x in range(64):
            if mode.startswith('bg-'):
                variant = ((x//8) + (y//8)) % 2
                four_bits = (x%8 + 2*(y%8) + 5*variant) % 16
                color = four_bits & (3 if mode == 'bg-cg0' else 12)
            elif 8 <= y < 24:
                flip = x//16
                sx = 15-x%16 if flip & 1 else x%16
                sy = 23-y if flip & 2 else y-8
                four_bits = (sx//2 + 3*(sy//2)) % 16
                color = (four_bits >> (2 if mode == 'sp-pair1' else 0)) & 3
            else:
                color = 0
            out.extend(rgb(color_words[color]) if color else backdrop)
    return bytes(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--play', type=Path, default=Path('emu/pce/play.fs'))
    args = parser.parse_args()
    folder = ROOT / 'build' / 'modes'; folder.mkdir(parents=True, exist_ok=True)
    results = []; failures = []
    for mode in MODES:
        rom = folder / (mode + '.pce'); ppm = folder / (mode + '.ppm')
        rom.write_bytes(make_modes_demo(mode))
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
        mismatch = sum(pixels[i:i+3] != wanted[i:i+3] for i in range(0, len(pixels), 3))
        results.append({'mode': mode, 'pixels': 2048, 'mismatched_pixels': mismatch,
                        'image_sha256': hashlib.sha256(pixels).hexdigest(),
                        'expected_sha256': hashlib.sha256(wanted).hexdigest()})
        print(f'{mode}: 2048 pixels, mismatches={mismatch}', flush=True)
        if mismatch:
            failures.append(mode)
    (folder / 'report.json').write_text(json.dumps(results, indent=2) + '\n')
    if failures:
        raise AssertionError('MWR plane-selection failures: ' + ', '.join(failures))
    print('8192 mode ROM pixels matched, 0 failures')


if __name__ == '__main__':
    main()
