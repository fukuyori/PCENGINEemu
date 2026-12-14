#!/usr/bin/env python3
"""Measure headless core time; diagnostic variants never change emulator sources."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import tempfile

from demo import make_demo
from audio_demo import make_audio_demo

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ('full', 'no-audio', 'no-render', 'cpu-devices')


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError('benchmark source marker changed: ' + old)
    return source.replace(old, new)


def script(variant, rom, frames):
    video = (ROOT / 'emu/pce/video.fs').read_text()
    system = (ROOT / 'emu/pce/system.fs').read_text()
    helpers = ''.join('INCLUDE emu/pce/' + name + '\n'
                      for name in ('sprite-descriptor.fs', 'sprite-cache.fs', 'sprite-fetch.fs', 'sprite-timed.fs')
                      if (ROOT/'emu/pce'/name).is_file())
    if variant in ('no-render', 'cpu-devices'):
        video = replace_once(video, 'BG-Y @ line RENDER-LINE', 'BG-Y @ line 2DROP')
    if variant in ('no-audio', 'cpu-devices'):
        body = ROOT / 'emu/pce/peripheral-body.fs'
        if body.is_file():
            modified = replace_once(body.read_text(), 'ticks AUDIO-TICK', '')
            digest = hashlib.sha256(modified.encode()).hexdigest()[:16]
            target = ROOT / 'build' / ('benchmark-peripheral-' + digest + '.fs')
            target.parent.mkdir(exist_ok=True)
            target.write_text(modified)
            system = replace_once(system, 'S" emu/pce/peripheral-body.fs"',
                                  'S" ' + str(target) + '"')
        else:
            system = replace_once(system, 'ticks AUDIO-TICK', '')
    return '''DECIMAL
VOCABULARY PCE ALSO PCE DEFINITIONS
INCLUDE emu/pce/bus.fs
INCLUDE emu/pce/cpu.fs
INCLUDE emu/pce/opcodes.fs
''' + video + '\n' + helpers + '\nINCLUDE emu/pce/vram.fs\nINCLUDE emu/pce/psg.fs\n' + system + (
    '\nINCLUDE emu/pce/frame.fs\n' if (ROOT / 'emu/pce/frame.fs').is_file() else '\n') + (
    '\nINCLUDE emu/pce/wait.fs\n' if (ROOT / 'emu/pce/wait.fs').is_file() else '\n') + '''
: DRAIN 0 PCM-SIZE ! ;
S" ''' + str(rom) + '''" LOAD-ROM RESET ' DRAIN IS PCM-FULL
: MEASURE
 UTIME DROP { start }
 ''' + str(frames) + ''' 0 DO RUN-FRAME DRAIN LOOP
 ." BENCH " UTIME DROP start - .
 FRAME# @ . MASTER-CLOCK @ . CYCLES @ . PC @ . A @ . X @ . Y @ . SP @ . P @ .
 SAMPLE-COUNT @ . ;
MEASURE DEPTH . CR BYE
'''


def run(sigma, path, profile=False):
    args = [sigma, *(['--profile'] if profile else []), str(path)]
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    line = next((line for line in result.stdout.splitlines() if line.startswith('BENCH ')), None)
    if line is None:
        raise RuntimeError('missing BENCH output: ' + result.stdout)
    values = list(map(int, line.split()[1:]))
    if len(values) != 12 or values[-1] != 0:
        raise RuntimeError('unexpected benchmark state/stack: ' + line)
    return values, result.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--frames', type=int, default=60)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--profile-frames', type=int, default=5)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/benchmark.json')
    args = parser.parse_args()
    if min(args.frames, args.runs, args.profile_frames) <= 0:
        parser.error('frame and run counts must be positive')
    build = ROOT / 'build'; build.mkdir(exist_ok=True)
    sigma_path = Path(shutil.which(args.sigma) or args.sigma).resolve()
    report = {'frames': args.frames, 'runs': args.runs,
              'platform': platform.platform(), 'sigma_path': str(sigma_path),
              'sigma_sha256': hashlib.sha256(sigma_path.read_bytes()).hexdigest(),
              'source_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in sorted((ROOT / 'emu/pce').glob('*.fs'))},
              'method': 'UTIME inside core loop, no window/device/file output; diagnostic source variants',
              'limits': 'removed rendering suppresses collision/overflow events; comparisons require matching CPU state; differences are not additive',
              'workloads': {}}
    with tempfile.TemporaryDirectory(prefix='bench-', dir=build) as folder:
        folder = Path(folder)
        for name, image in [('demo', make_demo()), ('six-waves', make_audio_demo('wave'))]:
            rom = folder / (name + '.pce'); rom.write_bytes(image)
            workload = {'rom_sha256': hashlib.sha256(image).hexdigest(), 'variants': {}}
            reference = None
            for variant in VARIANTS:
                path = folder / (variant + '.fs'); path.write_text(script(variant, rom, args.frames))
                samples = []; state = None
                for _ in range(args.runs):
                    values, _ = run(args.sigma, path)
                    samples.append(values[0] / 1_000_000)
                    current = values[1:10]
                    if state is not None and current != state:
                        raise RuntimeError('nondeterministic CPU state')
                    state = current
                if reference is None:
                    reference = state
                median = statistics.median(samples)
                workload['variants'][variant] = {'seconds': samples, 'median_seconds': median,
                    'fps': args.frames / median, 'cpu_state': state, 'matches_full_state': state == reference,
                    'sample_frames': values[10]}
                print(f'{name:10} {variant:12} {median:.4f}s {args.frames / median:.2f}fps state_match={state == reference}', flush=True)
            path = folder / 'profile.fs'; path.write_text(script('full', rom, args.profile_frames))
            _, raw = run(args.sigma, path, profile=True)
            profile_path = args.output.with_name(args.output.stem + '-' + name + '-profile.txt')
            profile_path.parent.mkdir(parents=True, exist_ok=True); profile_path.write_text(raw)
            entries = []
            for line in raw.splitlines():
                match = re.match(r'\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+)', line)
                if match:
                    calls, own, total, word, source = match.groups()
                    entries.append({'word': word, 'calls': int(calls), 'self_operations': int(own),
                                    'total_operations': int(total)})
            if not entries:
                raise RuntimeError('missing Sigma operation profile: ' + raw)
            workload['profile'] = {'frames': args.profile_frames, 'kind': 'operations including setup, not wall time; profiling disables inlining',
                                   'top_self': entries[:20], 'raw_path': str(profile_path)}
            report['workloads'][name] = workload
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(args.output)


if __name__ == '__main__':
    main()
