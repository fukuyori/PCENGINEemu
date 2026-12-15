#!/usr/bin/env python3
"""Compare a long original IO-initialization ROM with a frozen scalar model."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('event_batching', ROOT/'tests/event-batching.py')
eb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eb)
from demo import Assembler


def make_rom():
    a = Assembler()
    a.emit(0x78, 0xD8, 0xD4)  # SEI CLD CSH
    a.lda(0xFF); a.emit(0x53, 1)
    a.lda(0xF8); a.emit(0x53, 2)
    a.emit(0xA2, 0xFF, 0x9A)
    for reg, value in [(5, 0), (9, 0), (10, 0x0202), (11, 7),
                       (12, 0x0F02), (13, 31), (14, 3), (7, 0), (8, 0)]:
        a.vdc(reg, value)
    a.store(0x0402, 0); a.store(0x0403, 0)
    a.transfer('palette', 0x0404, 8)
    a.vdc(0, 0); a.emit(3, 2); a.transfer('bat', 2, 2048)
    a.vdc(0, 0x1000); a.emit(3, 2); a.transfer('tiles', 2, 64)
    a.vdc(5, 0x88)  # BG display, VBlank status generation; CPU IRQ stays masked.
    a.store(0x2000, 1)
    a.emit(0xA2, 70)
    a.label('initialize')
    a.addr(0xAD, 0); a.emit(0x29, 32)
    a.branch(0xF0, 'initialize')
    a.emit(0xCA); a.branch(0xD0, 'initialize')
    a.store(0x2000, 2)
    a.label('quiet'); a.emit(0xE8); a.branch(0x80, 'quiet')
    a.label('palette')
    for color in (0, 0x038, 0x1C0, 0x007):
        a.word(color)
    a.label('bat')
    for y in range(32):
        for x in range(32):
            a.word(0x100 + (x+y) % 2)
    a.label('tiles')
    for tile in range(2):
        for y in range(8):
            a.word(0x0055 if (y+tile) % 2 else 0xFFAA)
        for _ in range(8):
            a.word(0)
    return a.finish()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', type=Path, required=True)
    p.add_argument('--candidate', type=Path, default=ROOT)
    p.add_argument('--frames', type=int, default=144)
    p.add_argument('--sigma', default='sigma')
    p.add_argument('--output', type=Path, default=ROOT/'build/auto-reprobe')
    args = p.parse_args()
    if args.frames < 140:
        p.error('at least 140 frames are required to exercise delayed re-probing')
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    baseline = args.baseline.resolve(); candidate = args.candidate.resolve()
    variables = eb.scalars(baseline) + eb.EXTRA
    record_size = len(variables)*8 + sum(size for _, size in eb.ARRAYS)
    rom = make_rom()
    report = {'scope': 'digital model equivalence, not hardware validation',
              'frames': args.frames, 'rom_sha256': hashlib.sha256(rom).hexdigest(),
              'scalar_fields': variables, 'arrays': eb.ARRAYS, 'runs': {}}
    # Since 1874131 the adopted POLL engine takes the IO-heavy frames ahead of AUTO's dispatch,
    # so the classification path is observed in a second AUTO run with POLL off; both runs
    # must match the frozen scalar state.
    runs = [('scalar', baseline, 1, ''), ('auto', candidate, 0, ''),
            ('auto-nopoll', candidate, 0, '[DEFINED] POLL-ENGINE [IF] 1 POLL-ENGINE ! [THEN]')]
    for label, source, mode, setup in runs:
        frozen = out/label
        if frozen.exists():
            shutil.rmtree(frozen)
        (frozen/'emu').mkdir(parents=True)
        shutil.copytree(source/'emu/pce', frozen/'emu/pce')
        image = frozen/'test.pce'; image.write_bytes(rom)
        target = out/(label+'.bin')
        diagnostic = ('[DEFINED] FRAME-REPROBE-LEFT [IF] '
                      'FRAME-LAST-ENGINE @ . FRAME-POLICY @ . FRAME-REPROBE-LEFT @ . '
                      'FRAME-REPROBE-ENTRIES @ . [ELSE] 0 . 0 . 0 . 0 . [THEN]')
        body = (f'{args.frames} 0 DO RUN-FRAME EB-SAVE EB-DRAIN '
                '." RP " FRAME# @ . RAM C@ . '+diagnostic+' CR LOOP')
        script = frozen/'test.fs'
        script.write_text(eb.driver(image, target, variables, setup, body, mode, label != 'scalar'))
        run = subprocess.run([args.sigma, str(script)], cwd=frozen,
                             capture_output=True, text=True, timeout=180)
        (out/(label+'.stdout')).write_text(run.stdout+run.stderr)
        lines = run.stdout.splitlines()
        if run.returncode or not lines or lines[-1].split()[-1:] != ['0']:
            raise RuntimeError(label+'\n'+run.stdout+run.stderr)
        observations = [list(map(int, line.split()[1:])) for line in lines if line.startswith('RP ')]
        if len(observations) != args.frames or target.stat().st_size != record_size*args.frames:
            raise AssertionError((label, 'frame count or snapshot size'))
        report['runs'][label] = {'source_sha256': eb.source_hashes(frozen),
                                'observations_fields': ['frame', 'rom_stage', 'engine', 'policy', 'reprobe_left', 'reprobe_entries'],
                                'observations': observations}
    hashes = []
    for label in ('auto', 'auto-nopoll'):
        with (out/'scalar.bin').open('rb') as before, (out/(label+'.bin')).open('rb') as after:
            for frame in range(args.frames):
                a, b = before.read(record_size), after.read(record_size)
                if a != b:
                    at = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
                    field = variables[at//8] if at < len(variables)*8 else 'device memory'
                    raise AssertionError(f'{label} frame {frame+1}: {field}, byte {at} differs')
                if label == 'auto':
                    hashes.append(hashlib.sha256(a).hexdigest())
    observations = report['runs']['auto-nopoll']['observations']
    if not any(stage == 1 and policy == 1 for _, stage, _, policy, _, _ in observations):
        raise AssertionError('initial IO-heavy classification not observed')
    if not any(stage == 2 and engine == 2 and count >= 1
               for _, stage, engine, _, _, count in observations):
        raise AssertionError('quiet ROM did not return to batch through re-probing')
    report['snapshot_sha256'] = hashes
    report['snapshot_bytes'] = record_size
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(args.frames, 'complete per-frame snapshots matched with POLL on and off; '
          'IO-heavy initialization recovered to batch (POLL off)')


if __name__ == '__main__':
    main()
