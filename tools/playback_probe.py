#!/usr/bin/env python3
"""Optional playback timing/PCM probe, using frozen source copies (private Xvfb, or the native display)."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ['frame', 'wall_us', 'master_ticks', 'sample_frames', 'core_us', 'draw_us',
          'send_us', 'pace_us', 'write_calls', 'write_us', 'written_frames', 'wait_calls',
          'wait_us', 'queued_frames', 'underrun_episodes', 'slack_us', 'sleep_requested_ms']
SUMMARY = ['write_calls', 'written_frames', 'zero_writes', 'partial_writes', 'write_errors',
           'wait_calls', 'wait_timeouts', 'wait_errors', 'query_errors', 'queued_last',
           'queued_max', 'underrun_episodes', 'audio_observed', 'sleep_requested_ms',
           'pace_positive', 'pace_negative', 'pace_zero', 'core_us', 'draw_us', 'send_us',
           'pace_us', 'write_us', 'wait_us', 'recorded_frames', 'session_wall_us',
           'master_ticks', 'sample_frames', 'host_device_reported']
STATE = ['frame', 'master', 'cycles', 'pc', 'a', 'x', 'y', 'sp', 'p', 'samples', 'stack']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError('probe source marker changed: ' + repr(old))
    return source.replace(old, new)


def instrument(source, frames):
    variables = ['WRITE-CALLS', 'WRITTEN', 'ZERO-WRITES', 'PARTIAL-WRITES', 'WRITE-ERRORS',
                 'WAIT-CALLS', 'WAIT-TIMEOUTS', 'WAIT-ERRORS', 'QUERY-ERRORS', 'QUEUED',
                 'QUEUE-MAX', 'UNDERRUNS', 'AUDIO', 'SLEEP-MS', 'POSITIVE', 'NEGATIVE', 'ZERO',
                 'CORE-US', 'DRAW-US', 'SEND-US', 'PACE-US', 'WRITE-US', 'WAIT-US', 'ROW-CELLS', 'SLACK', 'DEVICE']
    header = '\n' + '\n'.join('VARIABLE PROBE-' + name for name in variables) + '\n'
    header += f'CREATE PROBE-ROWS {frames * len(FIELDS)} CELLS ALLOT\n'
    header += r'''
: PROBE-WRITE { addr count handle -- n ior }
 UTIME DROP { start } addr count handle PCM-WRITE { n ior }
 UTIME DROP start - PROBE-WRITE-US +! 1 PROBE-WRITE-CALLS +! n PROBE-WRITTEN +!
 n 0= IF 1 PROBE-ZERO-WRITES +! THEN
 n 0> n count < AND IF 1 PROBE-PARTIAL-WRITES +! THEN
 ior IF 1 PROBE-WRITE-ERRORS +! THEN n ior ;
: PROBE-WAIT { space timeout handle -- flag ior }
 UTIME DROP { start } space timeout handle PCM-WAIT { flag ior }
 UTIME DROP start - PROBE-WAIT-US +! 1 PROBE-WAIT-CALLS +!
 flag 0= IF 1 PROBE-WAIT-TIMEOUTS +! THEN ior IF 1 PROBE-WAIT-ERRORS +! THEN flag ior ;
' PROBE-WRITE IS HOST-PCM-WRITE ' PROBE-WAIT IS HOST-PCM-WAIT
: PROBE-PCM
 AUDIO-HANDLE @ IF
  -1 PROBE-AUDIO ! SND-DEVICE PROBE-DEVICE !
  AUDIO-HANDLE @ PCM-QUEUED { queued qerr }
  qerr IF 1 PROBE-QUERY-ERRORS +! ELSE queued PROBE-QUEUED ! queued PROBE-QUEUE-MAX @ MAX PROBE-QUEUE-MAX ! THEN
  AUDIO-HANDLE @ PCM-UNDERRUNS { underruns uerr }
  uerr IF 1 PROBE-QUERY-ERRORS +! ELSE underruns PROBE-UNDERRUNS ! THEN
 THEN ;
: PROBE-SLACK! ( slack -- ) DUP PROBE-SLACK !
 DUP 0> IF 1 PROBE-POSITIVE +! ELSE DUP 0< IF 1 PROBE-NEGATIVE +! ELSE 1 PROBE-ZERO +! THEN THEN DROP ;
: PROBE, ( n -- ) PROBE-ROWS PROBE-ROW-CELLS @ CELLS + ! 1 PROBE-ROW-CELLS +! ;
: PROBE-FRAME
 PROBE-PCM
 FRAME# @ PROBE, UTIME DROP START-TIME @ - PROBE, MASTER-CLOCK @ START-MASTER @ - PROBE,
 SAMPLE-COUNT @ PROBE, PROBE-CORE-US @ PROBE, PROBE-DRAW-US @ PROBE, PROBE-SEND-US @ PROBE,
 PROBE-PACE-US @ PROBE, PROBE-WRITE-CALLS @ PROBE, PROBE-WRITE-US @ PROBE, PROBE-WRITTEN @ PROBE,
 PROBE-WAIT-CALLS @ PROBE, PROBE-WAIT-US @ PROBE, PROBE-QUEUED @ PROBE, PROBE-UNDERRUNS @ PROBE,
 PROBE-SLACK @ PROBE, PROBE-SLEEP-MS @ PROBE, ;
'''
    header += ': PROBE-REPORT\n ." PROBE_SUMMARY "\n '
    report_expr = ['PROBE-WRITE-CALLS @', 'PROBE-WRITTEN @', 'PROBE-ZERO-WRITES @',
                   'PROBE-PARTIAL-WRITES @', 'PROBE-WRITE-ERRORS @', 'PROBE-WAIT-CALLS @',
                   'PROBE-WAIT-TIMEOUTS @', 'PROBE-WAIT-ERRORS @', 'PROBE-QUERY-ERRORS @',
                   'PROBE-QUEUED @', 'PROBE-QUEUE-MAX @', 'PROBE-UNDERRUNS @', 'PROBE-AUDIO @',
                   'PROBE-SLEEP-MS @', 'PROBE-POSITIVE @', 'PROBE-NEGATIVE @', 'PROBE-ZERO @',
                   'PROBE-CORE-US @', 'PROBE-DRAW-US @', 'PROBE-SEND-US @', 'PROBE-PACE-US @',
                   'PROBE-WRITE-US @', 'PROBE-WAIT-US @', f'PROBE-ROW-CELLS @ {len(FIELDS)} /',
                   'UTIME DROP START-TIME @ -', 'MASTER-CLOCK @ START-MASTER @ -', 'SAMPLE-COUNT @', 'PROBE-DEVICE @']
    assert len(report_expr) == len(SUMMARY)
    header += ' . '.join(report_expr) + ' . CR\n'
    header += f' PROBE-ROW-CELLS @ {len(FIELDS)} / 0 ?DO ." PROBE_FRAME " {len(FIELDS)} 0 DO\n'
    header += f' PROBE-ROWS J {len(FIELDS)} * I + CELLS + @ . LOOP CR LOOP ;\n'
    header += (': PROBE-STATE ." PROBE_STATE " FRAME# @ . MASTER-CLOCK @ . CYCLES @ . '
               'PC @ . A @ . X @ . Y @ . SP @ . P @ . SAMPLE-COUNT @ . DEPTH . CR ;\n')
    source = replace_once(source, "' PCM-CLOSE IS HOST-PCM-CLOSE\n", "' PCM-CLOSE IS HOST-PCM-CLOSE\n" + header)
    source = replace_once(source, ': HOST-PACE\n', ': PROBE-ORIGINAL-PACE\n')
    source = replace_once(source, 'UTIME DROP - DUP 0> IF 1000 / 50 MIN MS ELSE DROP THEN ;',
                          'UTIME DROP - DUP PROBE-SLACK! DUP 0> IF 1000 / 50 MIN DUP PROBE-SLEEP-MS +! MS ELSE DROP THEN ;')
    source = replace_once(source, ': HOST-OPEN\n', ': HOST-PACE UTIME DROP { start } PROBE-ORIGINAL-PACE UTIME DROP start - PROBE-PACE-US +! ;\n: HOST-OPEN\n')
    source = replace_once(source, ': HOST-CLOSE\n', ': HOST-CLOSE\n PROBE-PCM\n')
    wrappers = r'''
: PROBE-RUN-FRAME UTIME DROP { start } RUN-FRAME UTIME DROP start - PROBE-CORE-US +! ;
: PROBE-SEND-SOUND UTIME DROP { start } SEND-SOUND UTIME DROP start - PROBE-SEND-US +! ;
: PROBE-DRAW UTIME DROP { start } HOST-DRAW UTIME DROP start - PROBE-DRAW-US +! ;
'''
    source = replace_once(source, ': PLAY-LOOP\n', wrappers + ': PLAY-LOOP\n')
    source = replace_once(source, 'STOPPED @ 0= IF RUN-FRAME SEND-SOUND\n   HEADLESS @ 0= IF HOST-DRAW HOST-PACE THEN THEN',
                          'STOPPED @ 0= IF PROBE-RUN-FRAME PROBE-SEND-SOUND\n   HEADLESS @ 0= IF PROBE-DRAW HOST-PACE THEN PROBE-FRAME THEN')
    source = replace_once(source, 'ALSO PCE MAIN PREVIOUS BYE', 'ALSO PCE MAIN PROBE-REPORT PROBE-STATE DEPTH . PREVIOUS BYE')
    return source


def parse_result(result, frames):
    rows = []; summary = None; state = None
    for line in result.stdout.splitlines():
        if line.startswith('PROBE_FRAME '):
            values = list(map(int, line.split()[1:]))
            if len(values) != len(FIELDS):
                raise RuntimeError('malformed frame record: ' + line)
            rows.append(dict(zip(FIELDS, values)))
        if line.startswith('PROBE_SUMMARY '):
            values = list(map(int, line.split()[1:]))
            if len(values) != len(SUMMARY):
                raise RuntimeError('malformed summary record: ' + line)
            summary = dict(zip(SUMMARY, values))
        if line.startswith('PROBE_STATE '):
            values = list(map(int, line.split()[1:]))
            if len(values) != len(STATE):
                raise RuntimeError('malformed CPU state: ' + line)
            state = dict(zip(STATE, values))
    if result.returncode or summary is None or len(rows) != frames or summary['recorded_frames'] != frames:
        raise RuntimeError(result.stdout + result.stderr)
    if result.stdout.splitlines()[-1].strip() != '0':
        raise RuntimeError('probe stack not balanced: ' + result.stdout[-300:])
    durations = [row['wall_us'] - (rows[i-1]['wall_us'] if i else 0) for i, row in enumerate(rows)]
    wall_seconds = rows[-1]['wall_us'] / 1e6
    summary.update({'fps': frames / wall_seconds, 'loop_wall_seconds': wall_seconds,
                    'emulated_seconds': rows[-1]['master_ticks'] / 21477270,
                    'final_lag_ms': -rows[-1]['slack_us'] / 1000,
                    'frame_median_ms': statistics.median(durations) / 1000,
                    'frame_p95_ms': sorted(durations)[math.ceil(len(durations) * .95)-1] / 1000})
    return {'summary': summary, 'frames': rows, 'state': state}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--frames', type=int, default=60)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--source', type=Path, default=ROOT, help='source root containing emu/pce and tools/demo.py')
    parser.add_argument('--rom', type=Path, help='optional local ROM instead of the generated demo')
    parser.add_argument('--mode', choices=('audio', 'mute'), action='append', help='repeatable; default both')
    parser.add_argument('--control-runs', type=int, default=1)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/playback-probe')
    parser.add_argument('--native-display', action='store_true',
                        help='open the real window on the current display (e.g. macOS) instead of private Xvfb')
    parser.add_argument('--inside-xvfb', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not 1 <= args.frames <= 40000 or not 1 <= args.runs <= 20 or not 1 <= args.control_runs <= 20:
        parser.error('frames must be 1..40000 (about 11 minutes), runs 1..20')
    timeout = 180 + args.frames // 20
    args.source = args.source.resolve(); args.output = args.output.resolve()
    if not args.inside_xvfb and not args.native_display:
        if not shutil.which('xvfb-run'):
            parser.error('this optional tool requires xvfb-run')
        result = subprocess.run(['xvfb-run', '-a', sys.executable, str(Path(__file__).resolve()),
                                 '--inside-xvfb', '--sigma', args.sigma, '--frames', str(args.frames),
                                 '--runs', str(args.runs), '--source', str(args.source), '--output', str(args.output),
                                 '--control-runs', str(args.control_runs),
                                 *(['--rom', str(args.rom.resolve())] if args.rom else []),
                                 *[arg for mode in (args.mode or []) for arg in ('--mode', mode)]])
        raise SystemExit(result.returncode)
    args.output.mkdir(parents=True, exist_ok=True)
    frozen = args.output / 'source'; frozen.mkdir(exist_ok=True)
    originals = {str(p.relative_to(args.source)): p.read_bytes() for p in sorted((args.source/'emu/pce').glob('*.fs'))}
    originals['tools/demo.py'] = (args.source/'tools/demo.py').read_bytes()
    if not originals or 'emu/pce/play.fs' not in originals:
        parser.error('missing emulator sources')
    for name, data in originals.items():
        path = frozen/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
    spec = importlib.util.spec_from_file_location('probe_demo', frozen/'tools/demo.py')
    demo = importlib.util.module_from_spec(spec); spec.loader.exec_module(demo)
    rom = frozen/'fixture.pce'; rom.write_bytes(args.rom.read_bytes() if args.rom else demo.make_demo())
    script = frozen/'probe.fs'; script.write_text(instrument(originals['emu/pce/play.fs'].decode(), args.frames))
    sigma_path = Path(shutil.which(args.sigma) or args.sigma).resolve()
    version = subprocess.run([str(sigma_path)], input='BYE\n', text=True, capture_output=True, timeout=5)
    snapshot = args.source.parent/'snapshot.json'
    provenance = json.loads(snapshot.read_text()) if snapshot.is_file() else None
    report = {'snapshot_provenance': provenance, 'measured_utc': datetime.now(timezone.utc).isoformat(), 'platform': platform.platform(),
              'sigma': str(sigma_path), 'sigma_sha256': sha(sigma_path.read_bytes()),
              'sigma_banner': version.stdout.splitlines()[0], 'frames_per_run': args.frames,
              'cpu_count': os.cpu_count(), 'load_average_start': list(os.getloadavg()),
              'source_path': str(args.source), 'source_sha256': {k: sha(v) for k,v in originals.items()},
              'instrumented_sha256': sha(script.read_bytes()), 'rom_sha256': sha(rom.read_bytes()),
              'probe_tool_sha256': sha(Path(__file__).read_bytes()),
              'rom_name': args.rom.name if args.rom else 'generated-demo',
              'display': 'native' if args.native_display else os.environ.get('DISPLAY'),
              'method': ('native display' if args.native_display else 'private Xvfb')+'; original PCM API; frozen source; no timing/rate/frame logic changes',
              'limits': 'PCM queue and empty-episode counts are engine observations, not physical device or audible latency; instrumentation adds overhead',
              'runs': [], 'controls': []}
    reference = None
    for mode in (args.mode or ['audio', 'mute']):
        options = ['--frames', str(args.frames), *(['--mute'] if mode == 'mute' else []), str(rom)]
        for index in range(args.runs):
            before = time.monotonic()
            result = subprocess.run([str(sigma_path), str(script), *options], cwd=frozen,
                                    text=True, capture_output=True, timeout=timeout)
            process_wall = time.monotonic()-before
            log = args.output/f'{mode}-{index+1}.log'; log.write_text(result.stdout+result.stderr)
            record = parse_result(result, args.frames); record.update({'mode': mode, 'index': index+1, 'process_wall_seconds': process_wall})
            if record['state'] is None or record['state']['stack']:
                raise AssertionError('missing or unbalanced model state')
            if reference is None:
                reference = record['state']
            if record['state'] != reference:
                raise AssertionError('CPU/master/sample state changed between playback runs')
            report['runs'].append(record)
            stat = record['summary']
            print(f'{mode} {index+1}: {stat["loop_wall_seconds"]:.3f}s {stat["fps"]:.2f}fps lag={stat["final_lag_ms"]:.1f}ms underruns={stat["underrun_episodes"]} waits={stat["wait_calls"]} audio={bool(stat["audio_observed"])}', flush=True)
        for index in range(args.control_runs):
            before = time.monotonic()
            result = subprocess.run([str(sigma_path), 'emu/pce/play.fs', *options], cwd=frozen,
                                    text=True, capture_output=True, timeout=timeout)
            wall = time.monotonic()-before
            filename = f'{mode}-control.log' if index == 0 else f'{mode}-control-{index+1}.log'
            (args.output/filename).write_text(result.stdout+result.stderr)
            if result.returncode or f'Frames: {args.frames}' not in result.stdout:
                raise RuntimeError('control playback failed: '+result.stdout+result.stderr)
            ending = re.search(r'Frames:\s*(\d+)\s+samples:\s*(\d+)', result.stdout)
            if ending is None or tuple(map(int, ending.groups())) != (args.frames, reference['samples']):
                raise AssertionError('control frame/sample state differs')
            report['controls'].append({'mode': mode, 'index': index+1, 'process_wall_seconds': wall,
                                       'audio_unavailable': 'Audio unavailable' in result.stdout,
                                       'state': {'frame': int(ending[1]), 'samples': int(ending[2])}})
    for name, data in originals.items():
        if sha((frozen/name).read_bytes()) != sha(data):
            raise RuntimeError('frozen source changed during measurement: '+name)
    report['load_average_end'] = list(os.getloadavg())
    (args.output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(args.output/'report.json')


if __name__ == '__main__':
    main()
