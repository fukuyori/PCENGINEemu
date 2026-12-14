#!/usr/bin/env python3
"""Verify bounded small-tick batching, sample deadlines and huge tick safety."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess

from audio import MASTER, RATE, Reference, cases

ROOT = Path(__file__).resolve().parents[1]


def invoke(sigma, script):
    run = subprocess.run([sigma, str(script)], cwd=ROOT, text=True,
                         capture_output=True, timeout=30)
    if run.returncode:
        raise RuntimeError(run.stdout + run.stderr)
    return run.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--psg', type=Path, default=Path('emu/pce/psg.fs'))
    parser.add_argument('--gain-cache', action='store_true')
    args = parser.parse_args()
    folder = ROOT / 'build/audio-tick'; folder.mkdir(parents=True, exist_ok=True)
    prefix = 'VOCABULARY PCE ALSO PCE DEFINITIONS\nS" ' + str(args.psg.resolve()) + '" INCLUDED\n'
    if args.gain_cache: prefix += '1 PSG-GAIN-CACHE !\n'
    reports = []; total_samples = 0
    rng = random.Random(6280)
    for name in ('six-waves', 'live-wave', 'lfo-3', 'register-trace'):
        model = Reference(); code = [prefix, 'PSG-RESET']; calls = 0
        events = cases()[name]
        # Stress zero-sized updates, the 447/448 guard boundary, first sample
        # deadlines, and entry into the original large-batch loop.
        events = [(n, None, 0) for n in [0, 447, 0, 1, 446, 0, 1, 448, 449, 4096]] + events
        for ticks, reg, value in events:
            model.advance(ticks)
            remaining = ticks
            code.append('0 AUDIO-TICK'); calls += 1
            while remaining:
                chunk = min(remaining, rng.choice([1, 3, 6, 12, 446, 447, 448, 449, 4096]))
                code.append(f'{chunk} AUDIO-TICK'); calls += 1; remaining -= chunk
            if reg is not None:
                model.write(reg, value)
                code.append(f'{value} {reg} PSG-WRITE')
        pcm = folder / (name + '.pcm')
        code += ['PSG-SYNC', f'S" {pcm}" W/O BIN CREATE-FILE THROW',
                 'DUP >R PCM-DATA PCM-SIZE @ ROT WRITE-FILE THROW R> CLOSE-FILE THROW',
                 ': STATE ." STATE " SAMPLE-COUNT @ . SAMPLE-CLOCK @ . PSG-PENDING @ . PSG-REMAINDER @ .',
                 '6 0 DO WINDEX I CELLS + @ . LOOP 6 0 DO WTIMER I CELLS + @ . LOOP',
                 '6 4 DO NTIMER I CELLS + @ . LOOP 6 4 DO LFSR I CELLS + @ . LOOP',
                 '6 4 DO NOUT I CELLS + @ . LOOP CR ; STATE',
                 ': VERIFIED DEPTH IF -4799 THROW THEN ; VERIFIED BYE']
        script = folder / (name + '.fs'); script.write_text('\n'.join(code) + '\n')
        output = invoke(args.sigma, script)
        actual = pcm.read_bytes()
        if actual != model.pcm:
            raise AssertionError((name, 'fragmented tick PCM mismatch'))
        line = next(line for line in output.splitlines() if line.startswith('STATE '))
        state = list(map(int, line.split()[1:]))
        wanted = [model.samples, model.time*RATE % MASTER, 0, model.time % 6]
        wanted += model.pos + model.timer + model.noise_timer[4:] + model.seed[4:] + model.noise_out[4:]
        if state != wanted:
            raise AssertionError((name, 'fragmented tick internal state', state, wanted))
        reports.append({'case': name, 'sample_frames': model.samples, 'tick_calls': calls,
                        'pcm_sha256': hashlib.sha256(actual).hexdigest(), 'state_matches': True})
        total_samples += model.samples
        print(f'{name}: {model.samples} stereo frames, {calls} fragmented ticks and state matched', flush=True)

    # A full sink stops at the very first sample, so the largest positive cell
    # can be tested without attempting to render centuries of audio. The guard
    # must not multiply that input by RATE before bounding it.
    code = [prefix, ': HUGE -1 1 RSHIFT AUDIO-TICK ;']
    starting_clocks = [0, MASTER-RATE, MASTER-1]
    for clock in starting_clocks:
        code += ['PSG-RESET', f'{clock} SAMPLE-CLOCK ! PCM-CAPACITY PCM-SIZE !',
                 "0 AUDIO-TICK ' HUGE CATCH",
                 '." HUGE " . SAMPLE-COUNT @ . SAMPLE-CLOCK @ . PSG-PENDING @ .',
                 'PSG-REMAINDER @ . PCM-SIZE @ . CR']
    code += [': VERIFIED DEPTH IF -4799 THROW THEN ; VERIFIED BYE']
    script = folder / 'huge.fs'; script.write_text('\n'.join(code) + '\n')
    output = invoke(args.sigma, script)
    huge = [list(map(int, line.split()[1:])) for line in output.splitlines() if line.startswith('HUGE ')]
    if len(huge) != len(starting_clocks):
        raise AssertionError('missing huge-tick result')
    for clock, state in zip(starting_clocks, huge):
        first = (MASTER-clock+RATE-1)//RATE
        wanted = [-4706, 0, clock+first*RATE-MASTER, 0, first % 6, 65536]
        if state != wanted:
            raise AssertionError(('huge tick arithmetic/sink error', clock, state, wanted))
    report = {'fragmented_cases': reports, 'total_sample_frames': total_samples, 'gain_cache':args.gain_cache,
              'huge_tick_cases': huge, 'scope': 'same digital PSG model; not hardware recordings'}
    (folder / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'{total_samples} fragmented stereo frames and 3 huge-tick guards matched, 0 failures')


if __name__ == '__main__':
    main()
