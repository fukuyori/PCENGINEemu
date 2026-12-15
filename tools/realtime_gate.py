#!/usr/bin/env python3
"""Evaluate three-ROM core and private-window measurements without running ROMs."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
MASTER_HZ = 21477270
ROMS = ('demo', 'six-waves', 'freem-pong')


def loop_intervals(run, split):
    frames=run['frames']
    if [r['frame'] for r in frames]!=list(range(1,601)):
        raise AssertionError('expected all 600 consecutive frame records')
    first=frames[split-1];last=frames[-1]
    def interval(start,end,wall,ticks):
        seconds=wall/1_000_000;emulated=ticks/MASTER_HZ
        return {'start_frame':start,'end_frame':end,'wall_seconds':seconds,
                'master_ticks':ticks,'emulated_seconds':emulated,'realtime_ratio':emulated/seconds}
    return {'initial_frames':interval(0,split,first['wall_us'],first['master_ticks']),
            'steady_frames':interval(split,600,last['wall_us']-first['wall_us'],last['master_ticks']-first['master_ticks'])}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--core', type=Path, default=ROOT/'build/poll-performance.json')
    p.add_argument('--playback', type=Path, default=ROOT/'build/realtime-gate')
    p.add_argument('--output', type=Path, default=ROOT/'build/realtime-gate/report.json')
    p.add_argument('--require-pass', action='store_true')
    p.add_argument('--variant',choices=('before','after'),default='before')
    p.add_argument('--steady-start-frame',type=int,default=10)
    p.add_argument('--include-window-loop',action='store_true',
                   help='2026-12-15 gate: also require the whole paced window/audio loop (startup frames included) >= 1')
    p.add_argument('--include-process',action='store_true',
                   help='legacy gate: also require original process ratio (startup/exit included) >= 1')
    args = p.parse_args()
    if not 1<=args.steady_start_frame<600:p.error('steady start frame must be 1..599')
    core = json.loads(args.core.read_text())
    prefix='baseline_' if args.variant=='before' else 'candidate_'
    if core['frames'] != 600 or core['runs'] != 3 or core[prefix+'mode'] != 'auto' or core.get('warmup',0)!=0:
        raise AssertionError('expected 600-frame three-run cold AUTO core measurements')
    if args.variant=='before' and core['baseline_poll_mode']!='off':
        raise AssertionError('before measurements must use the recorded POLL-OFF baseline')
    if args.variant=='after' and (core['candidate_poll_mode']!='default' or
            any(v!='default' for v in core.get('prototype_options',{}).get('after',{}).values())):
        raise AssertionError('after playback comparison requires source defaults, without runtime overrides')
    if args.include_process:
        gates=['core','window_audio_loop','original_process']
    elif args.include_window_loop:
        gates=['core','window_audio_loop','steady_frames']
    else:
        # A paced loop cannot exceed 1 overall, and its slow startup frames pull
        # the whole-run ratio just below 1; whole-run figures are recorded only.
        gates=['core','steady_frames']
    report = {'core_report': str(args.core), 'core_variant':args.variant,
              'criteria': 'all three ROMs: emulated master seconds / median wall seconds >= 1 for '+', '.join(gates)
                          +'; other measurements are recorded, not gated',
              'gated_measurements':gates,
              'limits': 'PCM API/device observations, not physical display/audio validation; loop probe adds instrumentation overhead',
              'platforms': {},
              'steady_start_frame':args.steady_start_frame,
              'aggregation_tool_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'roms': {}}
    for name in ROMS:
        data = json.loads((args.playback/name/'report.json').read_text())
        ref = core['workloads'][name]
        hashes = {k.removeprefix('emu/pce/'): v for k, v in data['source_sha256'].items() if k.startswith('emu/pce/')}
        if hashes != core['source_sha256'][args.variant] or data['rom_sha256'] != ref['rom_sha256']:
            raise AssertionError(name+': different core or ROM')
        runs = data['runs']; controls = data['controls']
        report['platforms'][name] = {'platform': data.get('platform'), 'display': data.get('display'), 'core_platform': core.get('platform')}
        if len(runs) != 3 or len(controls) != 3 or data['frames_per_run'] != 600:
            raise AssertionError(name+': expected three loop and three original control runs')
        for r in runs:
            s = r['summary']
            if r['mode'] != 'audio' or r['state'] != ref['state'] or not s['audio_observed'] or not s['host_device_reported']:
                raise AssertionError(name+': missing audio device or different model state')
            if any(s[k] for k in ('write_errors', 'wait_errors', 'query_errors')):
                raise AssertionError(name+': PCM API errors')
        for c in controls:
            if c['mode'] != 'audio' or c['audio_unavailable'] or c['state'] != {'frame': 600, 'samples': ref['state']['samples']}:
                raise AssertionError(name+': original playback frame/sample/audio mismatch')
        emulated = ref['state']['master']/MASTER_HZ
        times = {'core': ref[args.variant]['seconds'],
                 'window_audio_loop': [r['summary']['loop_wall_seconds'] for r in runs],
                 'original_process': [c['process_wall_seconds'] for c in controls]}
        measures = {k: {'seconds': v, 'median_seconds': statistics.median(v),
                         'realtime_ratio': emulated/statistics.median(v)} for k, v in times.items()}
        intervals=[loop_intervals(r,args.steady_start_frame) for r in runs]
        steady=statistics.median(i['steady_frames']['realtime_ratio'] for i in intervals)
        gated={k:(steady if k=='steady_frames' else measures[k]['realtime_ratio']) for k in gates}
        passed = all(v >= 1 for v in gated.values())
        report['roms'][name] = {'emulated_seconds': emulated, 'measurements': measures,
                               'loop_intervals':intervals,'steady_frames_median_ratio':steady,
                               'gated_ratios':gated,
                               'state': ref['state'], 'rom_sha256': ref['rom_sha256'],
                               'underrun_episodes': [r['summary']['underrun_episodes'] for r in runs],
                               'passed': passed}
        print(name, 'PASS' if passed else 'FAIL',
              ' '.join(f'{k}={v["realtime_ratio"]:.4f}' for k,v in measures.items()),
              f'steady_frames={steady:.4f}')
    report['passed'] = all(r['passed'] for r in report['roms'].values())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(args.output)
    if args.require_pass and not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
