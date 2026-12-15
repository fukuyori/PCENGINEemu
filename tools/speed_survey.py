#!/usr/bin/env python3
"""Headless core speed survey over local ROMs: one run each, speed only."""
import argparse
import glob
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MASTER_HZ = 21477270
# Standard frame length observed for demo/six-waves (214578006 master clocks / 600 frames).
FRAME_MASTER = 214578006 / 600
DEFAULT_GLOBS = ('build/*.pce', 'roms/*.pce', 'build/provided-zip-inputs/*.pce',
                 'build/homebrew-research/freem_pong/bin/freempong.pce')


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sigma', default='sigma')
    p.add_argument('--warmup', type=int, default=120)
    p.add_argument('--frames', type=int, default=120)
    p.add_argument('--output', type=Path, default=ROOT/'build/speed-survey')
    p.add_argument('roms', nargs='*', type=Path, help='default: local build/roms/provided/homebrew .pce files')
    args = p.parse_args()
    spec = importlib.util.spec_from_file_location('bench', ROOT/'tools/benchmark.py')
    bench = importlib.util.module_from_spec(spec); sys.path.insert(0, str(ROOT/'tools')); spec.loader.exec_module(bench)
    sigma = Path(shutil.which(args.sigma) or args.sigma).resolve()
    roms = args.roms or [Path(x) for g in DEFAULT_GLOBS for x in sorted(glob.glob(str(ROOT/g)))]
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    emulated = args.frames * FRAME_MASTER / MASTER_HZ
    report = {'method': 'headless full core, source defaults, one run; UTIME around the measured frames only; '
                        'ratio assumes the standard frame length and is approximate; correctness is not checked',
              'warmup_frames': args.warmup, 'frames': args.frames, 'assumed_emulated_seconds': emulated,
              'revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'core_sha256': {x.name: sha(x) for x in sorted((ROOT/'emu/pce').glob('*.fs'))},
              'sigma_sha256': sha(sigma), 'tool_sha256': sha(__file__), 'roms': {}}
    for rom in roms:
        rom = rom.resolve(); name = rom.name
        text = bench.script('full', rom, args.frames)
        text = bench.replace_once(text, ': MEASURE\n', f': WARM {args.warmup} 0 ?DO RUN-FRAME DRAIN LOOP ; WARM\n: MEASURE\n')
        driver = out/(name+'.fs'); driver.write_text(text)
        entry = {'path': str(rom.relative_to(ROOT)) if rom.is_relative_to(ROOT) else str(rom), 'sha256': sha(rom)}
        try:
            run = subprocess.run([str(sigma), str(driver)], cwd=ROOT, capture_output=True, text=True, timeout=600)
            line = next((x for x in run.stdout.splitlines() if x.startswith('BENCH ')), None)
            if run.returncode or line is None:
                entry['error'] = ((run.stdout+run.stderr).strip().splitlines() or ['no output'])[-1][:200]
            else:
                values = list(map(int, line.split()[1:]))
                entry.update(seconds=values[0]/1e6, approximate_realtime_ratio=emulated/(values[0]/1e6), end_state=values[1:])
        except subprocess.TimeoutExpired:
            entry['error'] = 'timeout'
        report['roms'][name] = entry
        print(name, entry.get('error') or f"{entry['seconds']:.3f}s ratio~{entry['approximate_realtime_ratio']:.2f}", flush=True)
        (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(out/'report.json')


if __name__ == '__main__':
    main()
