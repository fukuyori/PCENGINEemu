#!/usr/bin/env python3
"""Measure one fixed local ROM; keep source, drivers, logs, and exact clock deltas."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import zipfile

import benchmark

ROOT = Path(__file__).resolve().parents[1]
MASTER_HZ = 21477270


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', required=True, type=Path)
    parser.add_argument('--rom', required=True, type=Path)
    parser.add_argument('--manifest', type=Path, default=ROOT/'docs/task-optimization-baseline.json')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--warmup', type=int, default=120)
    parser.add_argument('--frames', type=int, default=120)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--variants', nargs='+', choices=benchmark.VARIANTS, default=['full', 'no-audio'])
    parser.add_argument('--sprite-mode', type=int, choices=(0, 1), help='select existing ST0/ST1 after RESET; default is source setting')
    args = parser.parse_args()
    if args.warmup < 0 or min(args.frames, args.runs) < 1:
        parser.error('warmup must be nonnegative; frames and runs must be positive')
    if 'full' not in args.variants or len(set(args.variants)) != len(args.variants):
        parser.error('include full once and do not repeat variants')
    sigma, rom_path, out = args.sigma.resolve(), args.rom.resolve(), args.output.resolve()
    manifest = json.loads(args.manifest.read_text(encoding='utf-8-sig'))
    sigma_hash = digest(sigma.read_bytes())
    if sigma_hash != manifest['reference_sigma']['sha256']:
        raise RuntimeError('Sigma binary does not match the fixed manifest')
    if rom_path.suffix.lower() == '.zip':
        with zipfile.ZipFile(rom_path) as archive:
            entries = [e for e in archive.infolist() if e.filename.lower().endswith('.pce')]
            if len(entries) != 1 or entries[0].file_size > 1049088:
                raise RuntimeError('expected one ordinary HuCard image')
            image = archive.read(entries[0])
    else:
        image = rom_path.read_bytes()
    if digest(image) != manifest['rom_payload']['sha256']:
        raise RuntimeError('ROM content does not match the fixed manifest')
    core = {}
    for item in manifest['source_files']:
        data = (ROOT/item['path']).read_bytes()
        if digest(data) != item['sha256']:
            raise RuntimeError('source changed: '+item['path'])
        core[item['path']] = data
    out.mkdir(parents=True, exist_ok=False)
    source = out/'source'
    for name, data in core.items():
        path = source/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    local_rom = source/'build/input.pce'
    local_rom.parent.mkdir(parents=True, exist_ok=True)
    local_rom.write_bytes(image)
    version = subprocess.run([str(sigma), '--version'], capture_output=True, text=True, check=True).stdout.strip()
    report = {
        'status': 'running', 'platform': platform.platform(), 'environment': manifest.get('selected_environment'),
        'source_head': manifest['source_head'], 'source_files': manifest['source_files'],
        'sigma_version': version, 'sigma_sha256': sigma_hash, 'rom_sha256': digest(image),
        'tool_sha256': {p.name: digest(p.read_bytes()) for p in [Path(__file__), ROOT/'tools/benchmark.py']},
        'warmup': args.warmup, 'frames': args.frames, 'runs': args.runs,
        'sprite_mode': args.sprite_mode if args.sprite_mode is not None else 'source-default',
        'method': 'source default AUTO; no input/window/device; in-loop UTIME; exact elapsed master clocks',
        'limits': 'no-audio/no-render are diagnostic exclusions, not equivalent implementations or isolated cost shares',
        'order': [], 'variants': {name: {'samples': []} for name in args.variants},
    }
    def save():
        (out/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    save()
    benchmark.ROOT = source
    full_state = None
    try:
        for repeat in range(args.runs):
            order = args.variants if repeat % 2 == 0 else list(reversed(args.variants))
            report['order'].append(order)
            for variant in order:
                text = benchmark.script(variant, local_rom.as_posix(), args.frames)
                if args.sprite_mode is not None:
                    text = benchmark.replace_once(text, "LOAD-ROM RESET ' DRAIN IS PCM-FULL",
                        "LOAD-ROM RESET ' DRAIN IS PCM-FULL " + str(args.sprite_mode) + ' ST-ENABLED !')
                text = benchmark.replace_once(text, ': MEASURE\n',
                    f': WARM {args.warmup} 0 ?DO RUN-FRAME DRAIN LOOP ; WARM\n'
                    'VARIABLE PROBE-START-MASTER MASTER-CLOCK @ PROBE-START-MASTER !\n: MEASURE\n')
                text = benchmark.replace_once(text, 'CR BYE',
                    'CR ." ELAPSED-MASTER " MASTER-CLOCK @ PROBE-START-MASTER @ - . CR BYE')
                driver = out/f'{repeat+1}-{variant}.fs'
                driver.write_text(text, encoding='utf-8')
                run = subprocess.run([str(sigma), str(driver)], cwd=source, capture_output=True, text=True, timeout=180)
                driver.with_suffix('.stdout').write_text(run.stdout, encoding='utf-8')
                driver.with_suffix('.stderr').write_text(run.stderr, encoding='utf-8')
                if run.returncode:
                    raise RuntimeError(f'{driver.name}: Sigma exit {run.returncode}; see logs')
                lines = run.stdout.splitlines()
                bench_line = next(line for line in lines if line.startswith('BENCH '))
                values = list(map(int, bench_line.split()[1:]))
                if len(values) != 12 or values[-1] != 0 or values[0] <= 0:
                    raise RuntimeError('invalid time/state/stack: '+bench_line)
                elapsed = int(next(line for line in lines if line.startswith('ELAPSED-MASTER ')).split()[1])
                if elapsed <= 0 or values[1] != args.warmup+args.frames:
                    raise RuntimeError('invalid measured frame/clock interval')
                state = values[1:10]
                if variant == 'full':
                    if full_state is not None and state != full_state:
                        raise RuntimeError('full core is not deterministic')
                    full_state = state
                item = {'seconds': values[0]/1e6, 'elapsed_master': elapsed,
                        'realtime_ratio': elapsed/MASTER_HZ/(values[0]/1e6),
                        'cpu_state': state, 'sample_frames': values[10], 'stack': values[11]}
                report['variants'][variant]['samples'].append(item)
                save()
                print(f'{repeat+1} {variant}: {item["seconds"]:.6f}s ratio={item["realtime_ratio"]:.4f}', flush=True)
        for variant, result in report['variants'].items():
            samples = result['samples']
            if any(s['cpu_state'] != full_state for s in samples):
                raise RuntimeError(variant+': CPU/master state differs from full')
            if len({s['sample_frames'] for s in samples}) != 1:
                raise RuntimeError(variant+': sample count is not deterministic')
            seconds = [s['seconds'] for s in samples]
            result.update(median_seconds=statistics.median(seconds), minimum_seconds=min(seconds),
                          maximum_seconds=max(seconds), median_realtime_ratio=statistics.median(s['realtime_ratio'] for s in samples))
        ratio = report['variants']['full']['median_realtime_ratio']
        report['required_speedup'] = max(1.10, 1/ratio)
        report['status'] = 'complete'
        save()
    except Exception as error:
        report['status'], report['error'] = 'failed', str(error)
        save()
        raise
    print(out/'report.json')


if __name__ == '__main__':
    main()
