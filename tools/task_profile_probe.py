#!/usr/bin/env python3
"""Separate Sigma profiles before/after a steady frame; validate against normal VM."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

import benchmark

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, default=ROOT/'docs/task-optimization-baseline.json')
    parser.add_argument('--warmup', type=int, default=120)
    parser.add_argument('--frames', type=int, default=1)
    parser.add_argument('--reuse-logs', action='store_true', help='reparse saved successful run logs without executing Sigma')
    parser.add_argument('--sprite-mode', type=int, choices=(0, 1), help='select existing ST0/ST1 after RESET')
    args = parser.parse_args()
    if args.warmup < 1 or args.frames < 1:
        parser.error('warmup and frames must be positive')
    manifest = json.loads(args.manifest.read_text(encoding='utf-8-sig'))
    sigma, source, out = args.sigma.resolve(), args.source.resolve(), args.output.resolve()
    if sha(sigma) != manifest['reference_sigma']['sha256']:
        raise RuntimeError('Sigma binary changed')
    for item in manifest['source_files']:
        if sha(source/item['path']) != item['sha256']:
            raise RuntimeError('source changed: '+item['path'])
    if sha(source/'build/input.pce') != manifest['rom_payload']['sha256']:
        raise RuntimeError('ROM changed')
    prior = None
    if args.reuse_logs:
        prior = json.loads((out/'initial-report.json').read_text(encoding='utf-8'))
        if prior['warmup'] != args.warmup or prior['profile_frames'] != args.frames:
            raise RuntimeError('saved run parameters differ')
        if prior['sigma_sha256'] != sha(sigma) or prior['source_files'] != manifest['source_files']:
            raise RuntimeError('saved run binary/source differ')
        if prior.get('sprite_mode') != args.sprite_mode:
            raise RuntimeError('saved sprite mode differs')
    else:
        out.mkdir(parents=True, exist_ok=False)
    frozen = out/'source'
    if not args.reuse_logs:
        shutil.copytree(source/'emu', frozen/'emu')
    for item in manifest['source_files']:
        if sha(frozen/item['path']) != item['sha256']:
            raise RuntimeError('frozen source changed: '+item['path'])
    rom = frozen/'build/input.pce'
    if not args.reuse_logs:
        rom.parent.mkdir(parents=True)
        shutil.copyfile(source/'build/input.pce', rom)
    if sha(rom) != manifest['rom_payload']['sha256']:
        raise RuntimeError('frozen ROM changed')
    benchmark.ROOT = frozen
    report = {'status': 'running', 'warmup': args.warmup, 'profile_frames': args.frames,
              'sprite_mode': args.sprite_mode,
              'sigma_sha256': sha(sigma), 'rom_sha256': sha(rom), 'source_files': manifest['source_files'],
              'tool_sha256': {p.name: sha(p) for p in [Path(__file__), ROOT/'tools/benchmark.py']},
              'method': 'separate --profile warmup and warmup+frames; normal control has identical emulated terminal state',
              'limits': 'profile disables ordinary inlining; operations/calls are not wall-time shares', 'runs': {}}
    if prior:
        report['execution_tool_sha256'] = prior['tool_sha256']
        report['reparsed_from'] = {'report_sha256': sha(out/'initial-report.json'), 'error': prior.get('error')}

    def save():
        (out/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

    def invoke(label, frames, profile):
        text = benchmark.script('full', rom.as_posix(), frames)
        if args.sprite_mode is not None:
            text = benchmark.replace_once(text, "LOAD-ROM RESET ' DRAIN IS PCM-FULL",
                "LOAD-ROM RESET ' DRAIN IS PCM-FULL " + str(args.sprite_mode) + ' ST-ENABLED !')
        text = benchmark.replace_once(text, f' {frames} 0 DO RUN-FRAME DRAIN LOOP',
                                      f' {frames} 0 ?DO RUN-FRAME DRAIN LOOP')
        text = benchmark.replace_once(text, ': MEASURE\n',
            f': WARM {args.warmup} 0 ?DO RUN-FRAME DRAIN LOOP ; WARM\n: MEASURE\n')
        driver = out/(label+'.fs')
        if args.reuse_logs:
            if driver.read_text(encoding='utf-8') != text or label not in prior['runs']:
                raise RuntimeError('saved driver/run differs: '+label)
            stdout = driver.with_suffix('.stdout').read_text(encoding='utf-8')
            stderr = driver.with_suffix('.stderr').read_text(encoding='utf-8')
        else:
            driver.write_text(text, encoding='utf-8')
            run = subprocess.run([str(sigma), *(['--profile'] if profile else []), str(driver)],
                                 cwd=frozen, text=True, capture_output=True, timeout=240)
            stdout, stderr = run.stdout, run.stderr
            driver.with_suffix('.stdout').write_text(stdout, encoding='utf-8')
            driver.with_suffix('.stderr').write_text(stderr, encoding='utf-8')
            if run.returncode:
                raise RuntimeError(label+': Sigma failed; see logs')
        values = list(map(int, next(line for line in stdout.splitlines() if line.startswith('BENCH ')).split()[1:]))
        if len(values) != 12 or values[-1] != 0 or values[1] != args.warmup+frames:
            raise RuntimeError(label+': invalid terminal state/stack')
        entries = {}
        if profile:
            for line in stderr.splitlines():
                match = re.match(r'\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+)', line)
                if match:
                    calls, own, total, word, location = match.groups()
                    location = location.replace(str(driver), '<generated-driver>')
                    # Keep same-named words from different source locations distinct.
                    key = word+' '+location
                    entries[key] = {'word': word, 'location': location,
                                    'calls': int(calls), 'self': int(own), 'total': int(total)}
            if not entries:
                raise RuntimeError(label+': no Sigma profile entries')
        report['runs'][label] = {'terminal_state': values[1:], 'profile': profile, 'entries': len(entries)}
        save()
        print(label+' complete', flush=True)
        return values[1:], entries

    save()
    try:
        _, before = invoke('warmup-profile', 0, True)
        terminal, after = invoke('steady-profile', args.frames, True)
        control, _ = invoke('normal-control', args.frames, False)
        if terminal != control:
            raise RuntimeError('profile changed the emulated terminal state')
        delta = []
        for key in before.keys() | after.keys():
            a, b = before.get(key, {}), after.get(key, {})
            item = {'word': b.get('word', a.get('word')), 'location': b.get('location', a.get('location')),
                    **{name: b.get(name, 0)-a.get(name, 0) for name in ('calls', 'self', 'total')}}
            if any(item[name] < 0 for name in ('calls', 'self', 'total')):
                raise RuntimeError('negative profile difference: '+key)
            if any(item[name] for name in ('calls', 'self', 'total')):
                delta.append(item)
        report['delta'] = sorted(delta, key=lambda item: item['self'], reverse=True)
        if sha(sigma) != manifest['reference_sigma']['sha256']:
            raise RuntimeError('Sigma binary changed during execution')
        report['status'] = 'complete'
        save()
    except Exception as error:
        report['status'], report['error'] = 'failed', str(error)
        save()
        raise
    print(out/'report.json')


if __name__ == '__main__':
    main()
