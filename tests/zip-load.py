#!/usr/bin/env python3
"""play.fs loads a HuCard from a ZIP exactly as from the extracted .pce file."""
from pathlib import Path
import argparse
import subprocess
import sys
import tempfile
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from demo import make_demo

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--sigma', default='sigma')
args = p.parse_args()
checks = 0


def check(flag, message):
    global checks
    checks += 1
    if not flag:
        raise AssertionError(message)


def play(game, ppm):
    r = subprocess.run([args.sigma, 'emu/pce/play.fs', '--headless', '--frames', '5', '--ppm', str(ppm), str(game)],
                       cwd=ROOT, capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr


with tempfile.TemporaryDirectory() as temp:
    t = Path(temp)
    rom = make_demo()
    (t/'plain.pce').write_bytes(rom)
    code, out = play(t/'plain.pce', t/'plain.ppm')
    check(code == 0 and 'Frames: 5' in out, out)
    reference = (t/'plain.ppm').read_bytes()

    def make(name, entries, method=zipfile.ZIP_DEFLATED):
        with zipfile.ZipFile(t/name, 'w', method) as z:
            for entry, data in entries:
                z.writestr(entry, data)
        return t/name

    good = [make('deflated.zip', [('game.pce', rom)]),
            make('stored.zip', [('game.pce', rom)], zipfile.ZIP_STORED),
            make('UPPER.ZIP', [('readme.txt', b'x'), ('dir/', b''), ('sub/GAME.PCE', rom)]),
            make('header.zip', [('h.pce', b'\0'*512 + rom)])]
    for game in good:
        code, out = play(game, t/'zip.ppm')
        check(code == 0 and 'Frames: 5' in out, (game.name, out))
        check((t/'zip.ppm').read_bytes() == reference, game.name + ': screen differs from the plain .pce')

    data = (t/'deflated.zip').read_bytes()
    middle = len(data)//2
    (t/'corrupt.zip').write_bytes(data[:middle] + bytes([data[middle] ^ 255]) + data[middle+1:])
    (t/'notzip.zip').write_bytes(rom)
    bad = {make('none.zip', [('readme.txt', b'x')]): -4708,
           make('two.zip', [('a.pce', rom), ('b.pce', rom)]): -4709,
           make('small.zip', [('a.pce', b'\0'*4096)]): -4701,
           make('big.zip', [('a.pce', b'\0'*(1048576 + 8192))]): -4701,
           t/'notzip.zip': -320,
           t/'corrupt.zip': -322}
    for game, error in bad.items():
        code, out = play(game, t/'bad.ppm')
        check(code != 0 and f'PC Engine error: {error}' in out, (game.name, out))

print(checks, 'ZIP load checks passed')
