#!/usr/bin/env python3
"""Screen rendering costs with deliberately incomplete diagnostic executions."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import statistics
import subprocess

import benchmark

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ('full', 'no-composition', 'no-background', 'no-sprites')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def diagnostic(text, variant):
    if variant == 'no-background':
        text = benchmark.replace_once(text, 'row DRAW-BG line RENDER-SPRITE-LINE',
                                      'BG-LINE MAX-W CELLS ERASE line RENDER-SPRITE-LINE')
    elif variant == 'no-sprites':
        text = benchmark.replace_once(text, 'row DRAW-BG line RENDER-SPRITE-LINE',
                                      'row DRAW-BG SP-LINE MAX-W CELLS ERASE 0 SPRITE-COUNT !')
    elif variant == 'no-composition':
        start = text.index(': RENDER-LINE { row line -- }')
        finish = text.index('\n\\ Stateless helper', start)
        text = text[:start] + ''': RENDER-LINE { row line -- }
 line 0 MAX-H WITHIN 0= IF EXIT THEN
 row DRAW-BG line RENDER-SPRITE-LINE
 TIMED-PALETTE @ IF LINE-MONO @ ELSE CCONTROL @ 128 AND THEN SCAN-MONO !
 TIMED-PALETTE @ COLOR-COUNT @ 0<> AND IF
  WIDTH @ 0> IF HV-HSTART WIDTH @ 1- DOT-DIVISOR * + PALETTE-THROUGH THEN
 THEN ;
''' + text[finish:]
    elif variant != 'full':
        raise ValueError(variant)
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', required=True, type=Path)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--warmup', default=120, type=int)
    parser.add_argument('--frames', default=120, type=int)
    parser.add_argument('--runs', default=3, type=int)
    args = parser.parse_args()
    if min(args.warmup, args.frames, args.runs) < 1:
        parser.error('warmup, frames and runs must be positive')
    manifest = json.loads((ROOT/'docs/task-optimization-baseline.json').read_text(encoding='utf-8-sig'))
    sigma, source, out = args.sigma.resolve(), args.source.resolve(), args.output.resolve()
    if sha(sigma) != manifest['reference_sigma']['sha256']:
        raise RuntimeError('Sigma binary changed')
    for item in manifest['source_files']:
        if sha(source/item['path']) != item['sha256'] or sha(ROOT/item['path']) != item['sha256']:
            raise RuntimeError('source changed: '+item['path'])
    if sha(source/'build/input.pce') != manifest['rom_payload']['sha256']:
        raise RuntimeError('ROM changed')
    out.mkdir(parents=True, exist_ok=False)
    frozen = out/'source'
    shutil.copytree(source/'emu', frozen/'emu')
    (frozen/'build').mkdir()
    shutil.copyfile(source/'build/input.pce', frozen/'build/input.pce')
    benchmark.ROOT = frozen
    report = {'status': 'running', 'source_files': manifest['source_files'],
              'sigma_sha256': sha(sigma), 'rom_sha256': sha(frozen/'build/input.pce'),
              'tools': {p.name: sha(p) for p in (Path(__file__), ROOT/'tools/benchmark.py')},
              'warmup': args.warmup, 'frames': args.frames, 'runs': args.runs,
              'method': 'normal VM; alternating serial runs; UTIME within core; no window/audio device',
              'limits': 'diagnostic deletions change pixels, VRAM read/open-bus and possibly CPU/IRQ/PCM; '
                        'not equivalent implementations, isolated costs, rigorous bounds or product speedups',
              'order': [], 'variants': {v: {'samples': []} for v in VARIANTS}}

    def save():
        (out/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

    save()
    try:
        for repeat in range(args.runs):
            order = list(VARIANTS) if repeat % 2 == 0 else list(reversed(VARIANTS))
            report['order'].append(order)
            for variant in order:
                text = diagnostic(benchmark.script('full', (frozen/'build/input.pce').as_posix(), args.frames), variant)
                text = benchmark.replace_once(text, ': MEASURE\n',
                    f': WARM {args.warmup} 0 ?DO RUN-FRAME DRAIN LOOP ; WARM\n'
                    'VARIABLE START-MASTER MASTER-CLOCK @ START-MASTER !\n: MEASURE\n')
                text = benchmark.replace_once(text, 'CR BYE',
                    'CR ." ELAPSED-MASTER " MASTER-CLOCK @ START-MASTER @ - . CR BYE')
                driver = out/f'{repeat+1}-{variant}.fs'
                driver.write_text(text, encoding='utf-8')
                result = subprocess.run([str(sigma), str(driver)], cwd=frozen,
                                        text=True, capture_output=True, timeout=180)
                driver.with_suffix('.stdout').write_text(result.stdout, encoding='utf-8')
                driver.with_suffix('.stderr').write_text(result.stderr, encoding='utf-8')
                if result.returncode:
                    raise RuntimeError(driver.name+': execution failed; see raw logs')
                values = list(map(int, next(s for s in result.stdout.splitlines() if s.startswith('BENCH ')).split()[1:]))
                elapsed = int(next(s for s in result.stdout.splitlines() if s.startswith('ELAPSED-MASTER ')).split()[1])
                if len(values) != 12 or values[-1] or values[1] != args.warmup+args.frames or min(values[0], elapsed) <= 0:
                    raise RuntimeError(driver.name+': invalid result/stack')
                samples = report['variants'][variant]['samples']
                item = {'seconds': values[0]/1e6, 'elapsed_master': elapsed,
                        'realtime_ratio': elapsed/21477270/(values[0]/1e6),
                        'cpu_state': values[1:10], 'sample_frames': values[10], 'stack': values[-1],
                        'driver_sha256': sha(driver)}
                if samples and any(item[k] != samples[0][k] for k in ('elapsed_master', 'cpu_state', 'sample_frames', 'stack')):
                    raise RuntimeError(variant+': nondeterministic terminal state')
                samples.append(item)
                save()
                print(f'{repeat+1} {variant}: {item["seconds"]:.6f}s ratio={item["realtime_ratio"]:.6f}', flush=True)
        full = report['variants']['full']['samples'][0]
        for name, data in report['variants'].items():
            data.update(median_seconds=statistics.median(s['seconds'] for s in data['samples']),
                        median_realtime_ratio=statistics.median(s['realtime_ratio'] for s in data['samples']),
                        minimum_seconds=min(s['seconds'] for s in data['samples']),
                        maximum_seconds=max(s['seconds'] for s in data['samples']),
                        terminal_cpu_matches_full=data['samples'][0]['cpu_state'] == full['cpu_state'],
                        terminal_sample_count_matches_full=data['samples'][0]['sample_frames'] == full['sample_frames'])
        for item in manifest['source_files']:
            if sha(ROOT/item['path']) != item['sha256'] or sha(frozen/item['path']) != item['sha256']:
                raise RuntimeError('source changed during run')
        if sha(sigma) != report['sigma_sha256'] or sha(frozen/'build/input.pce') != report['rom_sha256']:
            raise RuntimeError('binary or ROM changed during run')
        report['status'] = 'complete'
        save()
    except Exception as error:
        report['status'], report['error'] = 'failed', str(error)
        save()
        raise
    print(out/'report.json')


if __name__ == '__main__':
    main()
