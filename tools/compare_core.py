#!/usr/bin/env python3
"""Alternate normal-build core measurements using immutable source copies."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import subprocess
import tempfile

import benchmark

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ['frame', 'master', 'cycles', 'pc', 'a', 'x', 'y', 'sp', 'p', 'samples', 'stack']


def hashes(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((folder/'emu/pce').glob('*.fs'))}


def policy(source, mode, wait_mode='default', render_fast='default', poll_mode='default', extras=None, warmup=0):
    value = {'auto': 0, 'scalar': 1, 'batch': 2}[mode]
    setup = '[DEFINED] FRAME-ENGINE [IF] ' + str(value) + ' FRAME-ENGINE ! [THEN]\n'
    if wait_mode != 'default':
        wait_value = {'auto': 0, 'off': 1, 'force': 2}[wait_mode]
        setup += '[DEFINED] WAIT-ENGINE [IF] ' + str(wait_value) + ' WAIT-ENGINE ! [THEN]\n'
    for word, choice in [('RENDER-FAST', render_fast), ('POLL-ENGINE', poll_mode)]:
        if choice != 'default':
            flag = int(choice == 'on') if word == 'RENDER-FAST' else int(choice == 'off')
            setup += '[DEFINED] '+word+' [IF] '+str(flag)+' '+word+' ! [THEN]\n'
    for word, choice in (extras or {}).items():
        if choice != 'default':
            setup += f'[DEFINED] {word} [IF] {int(choice == "on")} {word} ! [THEN]\n'
    source=benchmark.replace_once(source, ': DRAIN 0 PCM-SIZE ! ;', setup + ': DRAIN 0 PCM-SIZE ! ;')
    source=benchmark.replace_once(source, ': MEASURE\n', f'VARIABLE COMPARE-START-MASTER\n: WARM {warmup} 0 ?DO RUN-FRAME DRAIN LOOP ; WARM\nMASTER-CLOCK @ COMPARE-START-MASTER !\n: MEASURE\n')
    diagnostic='CR ." OPT " '
    for word in ('POLL-ENTRIES','POLL-BULKS','POLL-ITERATIONS','VIDEO-ZERO-TILES','VIDEO-ERASE-ROWS','PSG-GAIN-HITS','PSG-GAIN-MISSES'):
        diagnostic+=f'[DEFINED] {word} [IF] {word} @ . [ELSE] 0 . [THEN] '
    return benchmark.replace_once(source, 'CR BYE', diagnostic+'CR ." ELAPSED-MASTER " MASTER-CLOCK @ COMPARE-START-MASTER @ - . CR BYE')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True, help='source root containing emu/pce')
    parser.add_argument('--candidate', type=Path, default=ROOT)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--frames', type=int, default=60)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--warmup', type=int, default=0)
    parser.add_argument('--mode', choices=['auto', 'batch', 'scalar'], default='auto')
    parser.add_argument('--baseline-mode', choices=['auto', 'batch', 'scalar'], default='scalar',
                        help='baseline frame engine (default: scalar)')
    parser.add_argument('--wait-mode', choices=['default', 'auto', 'off', 'force'], default='default')
    parser.add_argument('--baseline-wait-mode', choices=['default', 'auto', 'off', 'force'], default='default')
    for prefix in ['', 'baseline-']:
        parser.add_argument('--'+prefix+'render-fast', choices=['default', 'on', 'off'], default='default')
        parser.add_argument('--'+prefix+'poll-mode', choices=['default', 'on', 'off'], default='default')
        for flag in ('poll-retry','video-erase','gain-cache'):
            parser.add_argument('--'+prefix+flag, choices=['default','on','off'], default='default')
    parser.add_argument('--pong', type=Path, help='optional local freem pong ROM as a third workload')
    parser.add_argument('--rom', type=Path, action='append', default=[], help='additional local ROM; repeatable')
    parser.add_argument('--output', type=Path, default=ROOT/'build/core-comparison.json')
    args = parser.parse_args()
    if min(args.frames, args.runs) < 1 or args.warmup < 0:
        parser.error('frames and runs must be positive')
    args.output = args.output.resolve(); args.output.parent.mkdir(parents=True, exist_ok=True)
    sigma = Path(shutil.which(args.sigma) or args.sigma).resolve()
    report = {'frames': args.frames, 'runs': args.runs, 'warmup':args.warmup, 'candidate_mode': args.mode,
              'baseline_mode': args.baseline_mode,
              'candidate_wait_mode': args.wait_mode, 'baseline_wait_mode': args.baseline_wait_mode,
              'candidate_render_fast': args.render_fast, 'baseline_render_fast': args.baseline_render_fast,
              'candidate_poll_mode': args.poll_mode, 'baseline_poll_mode': args.baseline_poll_mode,
              'method': 'full core; alternating order; normal build without profile; in-loop UTIME excludes startup and output',
              'platform': platform.platform(), 'sigma_sha256': hashlib.sha256(sigma.read_bytes()).hexdigest(),
              'measurement_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                     for p in [Path(__file__), ROOT/'tools/benchmark.py']},
              'workloads': {}}
    options={kind:{word:getattr(args,prefix+flag) for word,flag in
             [('POLL-RETRY','poll_retry'),('VIDEO-ERASE','video_erase'),('PSG-GAIN-CACHE','gain_cache')]}
             for kind,prefix in [('before','baseline_'),('after','')]}
    report['prototype_options']=options
    original_root = benchmark.ROOT
    try:
        with tempfile.TemporaryDirectory(prefix='core-compare-', dir=args.output.parent) as temporary:
            folder = Path(temporary); sources = {}
            for kind, source in [('before', args.baseline.resolve()), ('after', args.candidate.resolve())]:
                initial = hashes(source)
                target = folder/kind
                shutil.copytree(source/'emu/pce', target/'emu/pce')
                if initial != hashes(target) or initial != hashes(source):
                    raise RuntimeError('sources changed while freezing ' + kind)
                sources[kind] = target
            report['source_sha256'] = {kind: hashes(source) for kind, source in sources.items()}
            workloads = [('demo', benchmark.make_demo()), ('six-waves', benchmark.make_audio_demo('wave'))]
            if args.pong:
                workloads.append(('freem-pong', args.pong.read_bytes()))
            workloads.extend(('extra-'+str(i), path.read_bytes()) for i, path in enumerate(args.rom))
            report['extra_rom_names'] = { 'extra-'+str(i): path.name for i, path in enumerate(args.rom)}
            for name, data in workloads:
                rom = folder/(name+'.pce'); rom.write_bytes(data)
                samples = {kind: [] for kind in sources}; reference = None; orders = []
                counters={kind:[] for kind in sources}
                master_deltas={kind:[] for kind in sources}
                for run in range(args.runs):
                    order = ['before', 'after'] if run % 2 == 0 else ['after', 'before']
                    orders.append(order)
                    for kind in order:
                        benchmark.ROOT = sources[kind]
                        script = folder/(name+'-'+kind+'.fs')
                        script.write_text(policy(benchmark.script('full', rom, args.frames),
                                                 args.baseline_mode if kind == 'before' else args.mode,
                                                 args.baseline_wait_mode if kind == 'before' else args.wait_mode,
                                                 args.baseline_render_fast if kind == 'before' else args.render_fast,
                                                 args.baseline_poll_mode if kind == 'before' else args.poll_mode,
                                                 options[kind],args.warmup))
                        run_result=subprocess.run([str(sigma),str(script)],cwd=sources[kind],capture_output=True,text=True,timeout=120)
                        if run_result.returncode:raise RuntimeError(run_result.stdout+run_result.stderr)
                        line=next(l for l in run_result.stdout.splitlines() if l.startswith('BENCH '))
                        values=list(map(int,line.split()[1:]))
                        if len(values)!=12 or values[-1]!=0:raise RuntimeError('unexpected benchmark state/stack: '+line)
                        line=next(l for l in run_result.stdout.splitlines() if l.startswith('OPT '))
                        counters[kind].append(dict(zip(['poll_entries','poll_bulks','poll_iterations','zero_tiles','black_rows','gain_hits','gain_misses'],map(int,line.split()[1:]))))
                        line=next(l for l in run_result.stdout.splitlines() if l.startswith('ELAPSED-MASTER '))
                        master_deltas[kind].append(int(line.split()[1]))
                        state = values[1:]
                        if reference is None:
                            reference = state
                        if state != reference:
                            raise AssertionError((name, kind, 'CPU/master/sample state differs', state, reference))
                        samples[kind].append(values[0]/1_000_000)
                result = {kind: {'seconds': values, 'median_seconds': statistics.median(values),
                                 'fps': args.frames/statistics.median(values),
                                 'emulated_master_deltas':master_deltas[kind],
                                 'realtime_ratio':statistics.median(master_deltas[kind])/21477270/statistics.median(values)} for kind, values in samples.items()}
                result.update(rom_sha256=hashlib.sha256(data).hexdigest(), order=orders,
                              state=dict(zip(FIELDS, reference)),counters=counters)
                report['workloads'][name] = result
                print(name, json.dumps(result), flush=True)
    finally:
        benchmark.ROOT = original_root
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(args.output)


if __name__ == '__main__':
    main()
