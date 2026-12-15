#!/usr/bin/env python3
"""Judge continuous audio supply from tools/playback_probe.py reports (no ROM runs)."""
import argparse
import json
from pathlib import Path

MASTER_HZ = 21477270
FRAME_SAMPLES = 800  # one video frame of 48 kHz audio, the smallest useful queue


def judge(run, startup):
    frames = run['frames']; s = run['summary']
    if len(frames) <= startup:
        raise AssertionError('run shorter than the startup window')
    base = frames[startup-1]; last = frames[-1]
    steady = frames[startup:]
    episodes = last['underrun_episodes'] - base['underrun_episodes']
    min_queue = min(f['queued_frames'] for f in steady)
    # Lag = how far wall time trails the emulated clock; a locked loop keeps it flat.
    drift_ms = (base['slack_us'] - last['slack_us']) / 1000
    errors = {k: s[k] for k in ('write_errors', 'wait_errors', 'query_errors', 'wait_timeouts')}
    checks = {'steady_underrun_episodes_zero': episodes == 0,
              'steady_min_queue_at_least_one_frame': min_queue >= FRAME_SAMPLES,
              'lag_drift_within_100ms': abs(drift_ms) <= 100,
              'no_pcm_api_errors': not any(errors.values()),
              'audio_device_used': bool(s['audio_observed'] and s['host_device_reported'])}
    return {'mode': run['mode'], 'index': run['index'], 'frames': len(frames),
            'startup_frames': startup,
            'startup_underrun_episodes': base['underrun_episodes'],
            'steady_underrun_episodes': episodes, 'steady_min_queued_frames': min_queue,
            'steady_seconds': (last['master_ticks'] - base['master_ticks']) / MASTER_HZ,
            'lag_drift_ms': drift_ms, 'final_lag_ms': -last['slack_us'] / 1000,
            'api_errors': errors, 'checks': checks, 'passed': all(checks.values())}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reports', nargs='+', type=Path, help='playback_probe output folders or report.json files')
    p.add_argument('--startup-frames', type=int, default=60,
                   help='frames recorded but not gated at the start (default 60, one second)')
    p.add_argument('--output', type=Path)
    p.add_argument('--require-pass', action='store_true')
    args = p.parse_args()
    result = {'criteria': 'audio-mode runs, after the startup window: no new underrun episode, queue never below '
                          f'{FRAME_SAMPLES} sample frames, lag drift within 100 ms, no PCM API error or wait timeout. '
                          'Startup episodes are recorded, not gated. Physical device xruns and listening are not '
                          'observed by this tool.',
              'startup_frames': args.startup_frames, 'reports': {}}
    for path in args.reports:
        file = path/'report.json' if path.is_dir() else path
        data = json.loads(file.read_text())
        runs = [judge(r, args.startup_frames) for r in data['runs'] if r['mode'] == 'audio']
        if not runs:
            raise AssertionError(f'{file}: no audio-mode runs')
        name = file.parent.name
        result['reports'][name] = {'rom_name': data.get('rom_name'), 'rom_sha256': data.get('rom_sha256'),
                                   'platform': data.get('platform'), 'display': data.get('display'),
                                   'runs': runs, 'passed': all(r['passed'] for r in runs)}
        for r in runs:
            failed = [k for k, v in r['checks'].items() if not v]
            print(f"{name} run{r['index']} {'PASS' if r['passed'] else 'FAIL'} "
                  f"steady={r['steady_seconds']:.1f}s startup_episodes={r['startup_underrun_episodes']} "
                  f"steady_episodes={r['steady_underrun_episodes']} min_queue={r['steady_min_queued_frames']} "
                  f"drift={r['lag_drift_ms']:.1f}ms" + (' failed=' + ','.join(failed) if failed else ''))
    result['passed'] = all(r['passed'] for r in result['reports'].values())
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + '\n')
    if args.require_pass and not result['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
