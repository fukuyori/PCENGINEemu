#!/usr/bin/env python3
"""Generated HuCard sizes, headers, data and independent bank-map expectations."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
UNIT = 8192


def payload(size):
    return bytes(((offset // UNIT) * 17 + offset % UNIT % 251) & 255
                 for offset in range(size))


def mapped_bank(size, bank):
    if size == 384 * 1024:
        return bank % 32 if bank < 64 else 32 + bank % 16
    if size == 768 * 1024:
        return bank if bank < 64 else 64 + bank % 32
    return bank % (size // UNIT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    args = parser.parse_args()
    folder = ROOT / 'build'; folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='rom-sizes-', dir=folder) as temporary:
        work = Path(temporary)
        lines = ['INCLUDE emu/pce/pce.fs', 'ALSO PCE DEFINITIONS',
                 'VARIABLE CHECKS',
                 ': EQ = 0= IF -4996 THROW THEN 1 CHECKS +! ;',
                 ': SAVE-ROM { name len -- } name len W/O BIN CREATE-FILE THROW',
                 ' >R ROM ROM-SIZE @ R@ WRITE-FILE THROW R> CLOSE-FILE THROW ;']
        outputs = []
        sizes = [8, 16, 72, 80, 88, 128, 256, 320, 384, 512, 768, 1024]
        for kib in sizes:
            size = kib * 1024
            data = payload(size)
            for header in (False, True):
                stem = f'{kib}-{int(header)}'
                image = work / (stem + '.pce')
                image.write_bytes((bytes([0xA5]) * 512 if header else b'') + data)
                output = work / (stem + '.bin')
                outputs.append((output, data))
                lines += [f'S" {image}" LOAD-ROM', f'ROM-SIZE @ {size} EQ',
                          f'S" {output}" SAVE-ROM']
                for bank in range(128):
                    source = mapped_bank(size, bank) * UNIT
                    lines.append(f'{bank} MPR C!')
                    for offset in (0, 1023, UNIT - 1):
                        lines.append(f'{offset} BUS@ {data[source + offset]} EQ')
        invalid = [0, 1, 512, UNIT - 1, UNIT + 1, UNIT + 511,
                   UNIT + 513, 1048576 + 1, 1048576 + 511,
                   1048576 + 513, 1048576 + UNIT]
        for number, size in enumerate(invalid):
            image = work / f'invalid-{number}.pce'
            image.write_bytes(bytes(size))
            lines += [f': BAD-{number} S" {image}" LOAD-ROM ;',
                      f"' BAD-{number} CATCH -4701 EQ", 'ROM-SIZE @ 1048576 EQ']
        lines += ['CHECKS @ . DEPTH . BYE']
        script = work / 'check.fs'; script.write_text('\n'.join(lines) + '\n')
        run = subprocess.run([args.sigma, str(script)], cwd=ROOT, text=True,
                             capture_output=True, timeout=30)
        if run.returncode or run.stdout.split() != ['9262', '0']:
            raise AssertionError(run.stdout + run.stderr)
        for output, expected in outputs:
            if output.read_bytes() != expected:
                raise AssertionError(f'payload differs: {output.name}')
    print('24 generated ROMs, 11 rejected sizes, 9262 checks; complete payloads preserved')


if __name__ == '__main__':
    main()
