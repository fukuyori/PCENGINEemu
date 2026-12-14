#!/usr/bin/env python3
"""Freeze a revision and measure three HuCards with separate timing/profile/loop observations."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


TRACE = r'''
VARIABLE TRACE-INS VARIABLE TRACE-CYCLES VARIABLE TRACE-SELF VARIABLE TRACE-SELF-CYCLES
VARIABLE TRACE-POLL VARIABLE TRACE-POLL-CYCLES VARIABLE TRACE-POLL-TAKEN
VARIABLE TRACE-STATUS VARIABLE TRACE-BACK
CREATE TRACE-PCS 65536 CELLS ALLOT CREATE TRACE-OPS 256 CELLS ALLOT
: TRACE-BYTE ( addr -- byte|-1 )
 65535 AND DUP BANK CELLS READ-BANKS + @ ?DUP IF SWAP 8191 AND + C@ ELSE DROP -1 THEN ;
: TRACE-STATUS? ( addr -- flag )
 DUP BANK 255 = SWAP 8191 AND DUP 1024 < SWAP 3 AND 0= AND AND ;
: TRACE-STATUS-LDA? { at -- flag }
 at TRACE-BYTE $AD <> IF FALSE EXIT THEN
 at 1+ TRACE-BYTE at 2 + TRACE-BYTE 8 LSHIFT OR TRACE-STATUS? ;
: TRACE-POLL? { at -- flag }
 at TRACE-STATUS-LDA? 0= IF FALSE EXIT THEN
 at 3 + TRACE-BYTE $29 <> IF FALSE EXIT THEN
 at 5 + TRACE-BYTE DUP $F0 = SWAP $D0 = OR 0= IF FALSE EXIT THEN
 at 6 + TRACE-BYTE $F9 = ;
: TRACE-BACK? ( op -- flag )
 DUP $10 = OVER $30 = OR OVER $50 = OR OVER $70 = OR
 OVER $80 = OR OVER $90 = OR OVER $B0 = OR OVER $D0 = OR SWAP $F0 = OR ;
: STEP
 PC @ { at } CYCLES @ { before } at TRACE-BYTE { op }
 at TRACE-POLL? at 3 - TRACE-POLL? OR at 5 - TRACE-POLL? OR { poll }
 op $80 = at 1+ TRACE-BYTE $FE = AND { self }
 TRACE-ORIGINAL-STEP
 1 TRACE-INS +! CYCLES @ before - { cycles } cycles TRACE-CYCLES +!
 1 TRACE-PCS at CELLS + +!
 op 0 256 WITHIN IF 1 TRACE-OPS op CELLS + +! THEN
 self IF 1 TRACE-SELF +! cycles TRACE-SELF-CYCLES +! THEN
 poll IF 1 TRACE-POLL +! cycles TRACE-POLL-CYCLES +! THEN
 at TRACE-STATUS-LDA? IF 1 TRACE-STATUS +! THEN
 at 5 - TRACE-POLL? PC @ at 5 - 65535 AND = AND IF 1 TRACE-POLL-TAKEN +! THEN
 op TRACE-BACK? at 1+ TRACE-BYTE 128 AND 0<> AND PC @ at < AND IF 1 TRACE-BACK +! THEN ;
: TRACE-CLEAR
 0 TRACE-INS ! 0 TRACE-CYCLES ! 0 TRACE-SELF ! 0 TRACE-SELF-CYCLES !
 0 TRACE-POLL ! 0 TRACE-POLL-CYCLES ! 0 TRACE-POLL-TAKEN ! 0 TRACE-STATUS ! 0 TRACE-BACK !
 TRACE-PCS 65536 CELLS ERASE TRACE-OPS 256 CELLS ERASE ;
: TRACE-REPORT
 ." LOOPS " TRACE-INS @ . TRACE-CYCLES @ . TRACE-SELF @ . TRACE-SELF-CYCLES @ .
 TRACE-POLL @ . TRACE-POLL-CYCLES @ . TRACE-POLL-TAKEN @ . TRACE-STATUS @ . TRACE-BACK @ . CR
 65536 0 DO TRACE-PCS I CELLS + @ ?DUP IF ." PC " I . . CR THEN LOOP
 256 0 DO TRACE-OPS I CELLS + @ ?DUP IF ." OP " I . . CR THEN LOOP ;
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', default='HEAD')
    parser.add_argument('--pong', type=Path, required=True)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--frames', type=int, default=60)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--profile-frames', type=int, default=5)
    parser.add_argument('--warmup', type=int, default=10)
    parser.add_argument('--output', type=Path, default=ROOT/'build/performance-baseline')
    args = parser.parse_args()
    if min(args.frames, args.runs, args.profile_frames) < 1 or args.warmup < 0:
        parser.error('positive frames/runs/profile-frames and nonnegative warmup required')
    out = args.output.resolve(); source = out/'source'; out.mkdir(parents=True, exist_ok=True)
    if (out/'report.json').exists():
        parser.error('output already contains a report; select a new output directory')
    commit = subprocess.check_output(['git', 'rev-parse', args.revision], cwd=ROOT, text=True).strip()
    names = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', commit,
                                    'emu/pce', 'tools/benchmark.py', 'tools/demo.py', 'tools/audio_demo.py'],
                                   cwd=ROOT, text=True).splitlines()
    originals = {}
    for name in names:
        data = subprocess.check_output(['git', 'show', commit+':'+name], cwd=ROOT)
        target = source/name; target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != data:
            parser.error('existing snapshot differs; use a new output directory')
        target.write_bytes(data)
        originals[name] = sha(data)
    sys.path.insert(0, str(source/'tools'))
    spec = importlib.util.spec_from_file_location('fixed_benchmark', source/'tools/benchmark.py')
    bench = importlib.util.module_from_spec(spec); spec.loader.exec_module(bench)
    sigma = Path(shutil.which(args.sigma) or args.sigma).resolve()
    report = {'revision': commit, 'measured_utc': datetime.now(timezone.utc).isoformat(),
              'platform': platform.platform(), 'sigma': str(sigma), 'sigma_sha256': sha(sigma.read_bytes()),
              'sigma_version': subprocess.check_output([str(sigma), '--version'], text=True).strip(),
              'measurement_script_sha256': sha(Path(__file__).read_bytes()), 'source_sha256': originals,
              'frames': args.frames, 'runs': args.runs, 'profile_frames': args.profile_frames,
              'steady_warmup_frames': args.warmup, 'load_start': list(os.getloadavg()),
              'scope': 'headless core; no window or host audio; emulated startup included in cold series; process startup excluded',
              'loop_scope': 'observed instruction/cycle fractions, not proven accelerable idle; safe mapped-memory reads without IO@',
              'workloads': {}, 'executions': []}

    def invoke(script, folder, label, profile=False):
        path = folder/(label+'.fs')
        stdout = folder/(label+'.stdout'); stderr = folder/(label+'.stderr')
        status = folder/(label+'.exitcode')
        cached = (path.is_file() and path.read_text() == script and stdout.is_file()
                  and stderr.is_file() and status.is_file() and status.read_text().strip() == '0'
                  and 'BENCH ' in stdout.read_text())
        if cached:
            result = SimpleNamespace(returncode=0, stdout=stdout.read_text(), stderr=stderr.read_text())
        else:
            path.write_text(script)
            result = subprocess.run([str(sigma), *(['--profile'] if profile else []), str(path)],
                                    cwd=source, text=True, capture_output=True,
                                    timeout=30 if profile or label.startswith('loops-') else 180)
            stdout.write_text(result.stdout); stderr.write_text(result.stderr)
            status.write_text(str(result.returncode)+'\n')
        report['executions'].append({'driver': str(path), 'driver_sha256': sha(script.encode()),
                                     'reused_identical_driver': cached, 'profile': profile})
        if result.returncode:
            raise RuntimeError(result.stdout+result.stderr)
        line = next((x for x in result.stdout.splitlines() if x.startswith('BENCH ')), '')
        values = list(map(int, line.split()[1:]))
        if len(values) != 12 or values[-1] != 0:
            raise RuntimeError('missing or unbalanced BENCH state: '+result.stdout[-2000:])
        return values, result

    images = [('demo', bench.make_demo()), ('six-waves', bench.make_audio_demo('wave')),
              ('freem-pong', args.pong.resolve().read_bytes())]
    diagnostics = []
    for name, image in images:
        folder = out/name; folder.mkdir(exist_ok=True)
        rom = folder/(name+'.pce'); rom.write_bytes(image)
        work = {'rom_sha256': sha(image), 'rom_bytes': len(image), 'variants': {}}
        reference = None
        for variant in bench.VARIANTS:
            samples = []; states = []
            for run in range(args.runs):
                values, _ = invoke(bench.script(variant, rom, args.frames), folder, variant+'-'+str(run+1))
                samples.append(values[0]/1e6); states.append(values[1:])
            if not all(s == states[0] for s in states):
                raise RuntimeError('nondeterministic end state: '+name+'/'+variant)
            if reference is None:
                reference = states[0]
            median = statistics.median(samples)
            work['variants'][variant] = {'seconds': samples, 'median_seconds': median,
                'fps': args.frames/median, 'end_state': states[0], 'cpu_matches_full': states[0][:9] == reference[:9]}
            print(name, variant, round(median, 6), 'seconds', flush=True)
        steady_samples = []
        warm = f': WARM {args.warmup} 0 ?DO RUN-FRAME DRAIN LOOP ; WARM\n'
        steady = bench.script('full', rom, args.frames).replace(': MEASURE\n', warm+': MEASURE\n', 1)
        for run in range(args.runs):
            values, _ = invoke(steady, folder, 'steady-'+str(run+1)); steady_samples.append(values[0]/1e6)
            if run == 0:
                steady_state = values[1:]
            elif values[1:] != steady_state:
                raise RuntimeError('nondeterministic steady state')
        work['steady_full'] = {'seconds': steady_samples, 'median_seconds': statistics.median(steady_samples),
                               'fps': args.frames/statistics.median(steady_samples), 'end_state': steady_state}
        report['workloads'][name] = work
        diagnostics.append((name, folder, rom, work))
        print(name, 'normal/steady timing complete', flush=True)
        (out/'partial-report.json').write_text(json.dumps(report, indent=2)+'\n')
    for name, folder, rom, work in diagnostics:
        try:
            values, prof = invoke(bench.script('full', rom, args.profile_frames), folder, 'profile', True)
            entries = []
            for line in prof.stderr.splitlines():
                match = re.match(r'\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+)', line)
                if match:
                    calls, own, total, word, location = match.groups()
                    entries.append({'word': word, 'calls': int(calls), 'self': int(own), 'total': int(total)})
            if not entries:
                raise RuntimeError('empty operation profile')
            work['profile'] = {'scope': 'RESET-origin frames, includes emulated initialization; inlining disabled',
                               'entries': entries}
            work['loop_observations'] = {}
            for warmup in (0, args.warmup):
                label = 'loops-cold' if warmup == 0 else 'loops-steady'
                base = bench.script('full', rom, args.profile_frames)
                cpu = (source/'emu/pce/cpu.fs').read_text().replace(': STEP\n', ': TRACE-ORIGINAL-STEP\n', 1)
                traced = base.replace('INCLUDE emu/pce/cpu.fs', cpu, 1)
                traced = traced.replace('INCLUDE emu/pce/opcodes.fs\n', 'INCLUDE emu/pce/opcodes.fs\n'+TRACE, 1)
                traced = traced.replace(': MEASURE\n', f': WARM {warmup} 0 ?DO RUN-FRAME DRAIN LOOP ; WARM\nTRACE-CLEAR\n: MEASURE\n', 1)
                traced = traced.replace('MEASURE DEPTH . CR BYE', 'MEASURE DEPTH . CR TRACE-REPORT BYE', 1)
                observed, result = invoke(traced, folder, label)
                if warmup == 0:
                    expected = values
                else:
                    expected, _ = invoke(base.replace(': MEASURE\n', f': WARM {warmup} 0 ?DO RUN-FRAME DRAIN LOOP ; WARM\n: MEASURE\n', 1), folder, label+'-control')
                if observed[1:] != expected[1:]:
                    raise RuntimeError('loop observer changed end state: '+name+'/'+label)
                fields = ['instructions', 'instruction_cycles', 'bra_self_instructions', 'bra_self_cycles',
                          'vdc_poll_instructions', 'vdc_poll_cycles', 'vdc_poll_taken_branches',
                          'vdc_status_lda_instructions', 'taken_backward_branches']
                loop = next(line for line in result.stdout.splitlines() if line.startswith('LOOPS '))
                data = dict(zip(fields, map(int, loop.split()[1:])))
                pcs = [list(map(int, line.split()[1:])) for line in result.stdout.splitlines() if line.startswith('PC ')]
                ops = [list(map(int, line.split()[1:])) for line in result.stdout.splitlines() if line.startswith('OP ')]
                data.update({'top_pc_counts': sorted(pcs, key=lambda x: -x[1])[:20], 'opcode_counts': ops,
                             'control_end_state_matches': True, 'warmup_frames': warmup})
                work['loop_observations'][label] = data
        except subprocess.TimeoutExpired as error:
            work['diagnostic_timeout'] = {'seconds': error.timeout, 'driver': str(error.cmd[-1])}
            print(name, 'diagnostic reached 30-second limit', flush=True)
        report['workloads'][name] = work
        print(name, 'profile/loop observations complete', flush=True)
        (out/'partial-report.json').write_text(json.dumps(report, indent=2)+'\n')
    for name, digest in originals.items():
        if sha((source/name).read_bytes()) != digest:
            raise RuntimeError('frozen source changed: '+name)
    report['load_end'] = list(os.getloadavg())
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(out/'report.json', flush=True)


if __name__ == '__main__':
    main()
