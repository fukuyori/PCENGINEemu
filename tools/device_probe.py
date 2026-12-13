#!/usr/bin/env python3
"""Observe DEVICE-TICK calls in frozen source copies without timing claims."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FIELDS = [
    ('master', 'MASTER-CLOCK @'), ('phase', 'LINE-CLOCK @'), ('scroll_latched', 'SCROLL-LATCHED @'),
    ('bg_x', 'BG-X @'), ('bg_y', 'BG-Y @'), ('byr_pending', 'BYR-PENDING @'),
    ('display_enable', 'DISPLAY-ENABLE @'), ('dot_divisor', 'DOT-DIVISOR'), ('hsr', '10 REG@'),
    ('mwr_effective', 'MWR-LATCH @'), ('burst', 'DMA-BURST @'), ('dma_blank', 'DMA-BLANK @'),
    ('vram_running', 'VRAM-RUNNING @'), ('vram_clock', 'VRAM-CLOCK @'),
    ('vram_write_phase', 'VRAM-WRITE? @'), ('vram_data', 'VRAM-DATA @'),
    ('lenr', '18 REG@'), ('sour', '16 REG@'), ('desr', '17 REG@'),
    ('sat_running', 'SAT-RUNNING @'), ('sat_clock', 'SAT-CLOCK @'),
    ('sat_offset', 'SAT-OFFSET @'), ('sat_source', 'SAT-SOURCE @'),
    ('read_pending', 'CPU-READ-PENDING @'), ('read_left', 'CPU-READ-LEFT @'),
    ('write_pending', 'CPU-WRITE-PENDING @'), ('write_left', 'CPU-WRITE-LEFT @'),
    ('vread', 'VREAD @'), ('marr', '1 REG@'), ('mawr', '0 REG@'),
    ('vram_open', 'VRAM-OPEN @'), ('vstatus', 'VSTATUS @'), ('virq', 'VIRQ @'),
    ('timer_on', 'TIMER-ON @'), ('timer_clock', 'TIMER-CLOCK @'),
    ('timer_value', 'TIMER-VALUE @'), ('timer_irq', 'TIMER-IRQ @'),
    ('sample_clock', 'SAMPLE-CLOCK @'), ('sample_count', 'SAMPLE-COUNT @'),
    ('psg_pending', 'PSG-PENDING @'), ('psg_remainder', 'PSG-REMAINDER @'), ('pcm_size', 'PCM-SIZE @'),
    ('a', 'A @'), ('x', 'X @'), ('y', 'Y @'), ('sp', 'SP @'), ('pc', 'PC @'), ('p', 'P @'),
    ('cpu_cycles', 'CYCLES @'), ('cpu_active', 'CPU-ACTIVE @'), ('cpu_wait_ticks', 'CPU-WAIT-TICKS @'),
    ('scanline', 'SCANLINE @'), ('frame', 'FRAME# @')]
COUNTS = ['calls', 'zero_calls', 'sum_ticks', 'zero_cpu_active', 'zero_cpu_inactive',
          'zero_scroll_due', 'zero_timer_due', 'zero_sample_due', 'zero_read_pending',
          'zero_write_pending', 'zero_vram_running', 'zero_sat_running', 'zero_changed']
HISTS = {'TICKS': 1025, 'ZERO-PHASE': 1365, 'ZERO-SCROLL': 4, 'ZERO-DMA': 4,
         'ZERO-BUSY': 4, 'ZERO-AUDIO-UNTIL': 450, 'ZERO-TIMER-ON': 2, 'ZERO-TIMER-UNTIL': 3073,
         'ZERO-PSG-PENDING': 1025}


def command(args):
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, timeout=90)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout


def instrumentation():
    lines = [f'CREATE PROBE-COUNTS {len(COUNTS)} CELLS ALLOT PROBE-COUNTS {len(COUNTS)} CELLS ERASE',
             ': PROBE+ CELLS PROBE-COUNTS + 1 SWAP +! ;',
             f'CREATE PROBE-BEFORE {len(FIELDS)} CELLS ALLOT CREATE PROBE-AFTER {len(FIELDS)} CELLS ALLOT']
    for name, size in HISTS.items():
        lines += [f'CREATE PROBE-{name} {size} CELLS ALLOT PROBE-{name} {size} CELLS ERASE']
    lines += [': PROBE-SAVE { addr -- }']
    lines += [f'{expression} addr {i} CELLS + !' for i, (_, expression) in enumerate(FIELDS)]
    lines += [';', ': PROBE-EMIT { addr -- }']
    lines += [f'{len(FIELDS)} 0 DO addr I CELLS + @ . LOOP CR ;',
              ': PROBE-SCROLL-DUE?',
              'SCROLL-LATCHED @ 1 AND 0= LINE-CLOCK @ HORIZONTAL-START DOT-DIVISOR 34 * - 0 MAX >= AND',
              'SCROLL-LATCHED @ 2 AND 0= LINE-CLOCK @ HORIZONTAL-START DOT-DIVISOR 32 * - 0 MAX >= AND OR ;',
              ': PROBE-ENTER { ticks -- }',
              '0 PROBE+ ticks 2 CELLS PROBE-COUNTS + +!',
              'ticks 0 MAX 1024 MIN CELLS PROBE-TICKS + 1 SWAP +!',
              'ticks 0= IF 1 PROBE+ CPU-ACTIVE @ IF 3 ELSE 4 THEN PROBE+',
              'PROBE-SCROLL-DUE? IF 5 PROBE+ THEN',
              'TIMER-ON @ TIMER-CLOCK @ 3072 >= AND IF 6 PROBE+ THEN',
              'SAMPLE-CLOCK @ 21477270 >= IF 7 PROBE+ THEN',
              'CPU-READ-PENDING @ IF 8 PROBE+ THEN CPU-WRITE-PENDING @ IF 9 PROBE+ THEN',
              'VRAM-RUNNING @ IF 10 PROBE+ THEN SAT-RUNNING @ IF 11 PROBE+ THEN',
              'LINE-CLOCK @ 0 MAX 1364 MIN CELLS PROBE-ZERO-PHASE + 1 SWAP +!',
              'SCROLL-LATCHED @ 3 AND CELLS PROBE-ZERO-SCROLL + 1 SWAP +!',
              'VRAM-RUNNING @ 0<> 1 AND SAT-RUNNING @ 0<> 2 AND OR CELLS PROBE-ZERO-DMA + 1 SWAP +!',
              'CPU-READ-PENDING @ 0<> 1 AND CPU-WRITE-PENDING @ 0<> 2 AND OR CELLS PROBE-ZERO-BUSY + 1 SWAP +!',
              '21477270 SAMPLE-CLOCK @ - 47999 + 48000 / 0 MAX 449 MIN CELLS PROBE-ZERO-AUDIO-UNTIL + 1 SWAP +!',
              'TIMER-ON @ 0<> 1 AND CELLS PROBE-ZERO-TIMER-ON + 1 SWAP +!',
              '3072 TIMER-CLOCK @ - 0 MAX 3072 MIN CELLS PROBE-ZERO-TIMER-UNTIL + 1 SWAP +!',
              'PSG-PENDING @ 0 MAX 1024 MIN CELLS PROBE-ZERO-PSG-PENDING + 1 SWAP +!',
              'PROBE-BEFORE PROBE-SAVE THEN ;',
              ': PROBE-LEAVE { ticks -- } ticks 0= IF PROBE-AFTER PROBE-SAVE',
              f'PROBE-BEFORE {len(FIELDS)} CELLS PROBE-AFTER {len(FIELDS)} CELLS COMPARE IF',
              '12 PROBE+ 12 CELLS PROBE-COUNTS + @ 4 <= IF',
              '." ZERO-BEFORE " PROBE-BEFORE PROBE-EMIT ." ZERO-AFTER " PROBE-AFTER PROBE-EMIT THEN',
              'THEN THEN ;', ': PROBE-REPORT ." COUNTS "']
    lines += [f'{len(COUNTS)} 0 DO PROBE-COUNTS I CELLS + @ . LOOP CR']
    for name, size in HISTS.items():
        lines += [f'{size} 0 DO PROBE-{name} I CELLS + @ ?DUP IF',
                  f'." HIST {name} " I . . CR THEN LOOP']
    lines += [';']
    return '\n'.join(lines) + '\n'


def instrument(source):
    marker = ': DEVICE-TICK { ticks -- }'
    if source.count(marker) != 1 or source.count(': CPU-VRAM-IDLE') != 1:
        raise RuntimeError('DEVICE-TICK source layout changed')
    source = source.replace(marker, instrumentation() + ': ORIGINAL-DEVICE-TICK { ticks -- }')
    return source.replace(': CPU-VRAM-IDLE',
                          ': DEVICE-TICK { ticks -- } ticks PROBE-ENTER ticks ORIGINAL-DEVICE-TICK ticks PROBE-LEAVE ;\n: CPU-VRAM-IDLE')


def freeze(revision, output):
    names = command(['git', 'ls-tree', '-r', '--name-only', revision, 'emu/pce',
                     'tools/demo.py', 'tools/audio_demo.py']).splitlines()
    hashes = {}
    for name in names:
        original = command(['git', 'show', revision + ':' + name])
        hashes[name] = hashlib.sha256(original.encode()).hexdigest()
        for mode in ('control', 'probe'):
            path = output / mode / name; path.parent.mkdir(parents=True, exist_ok=True)
            content = instrument(original) if mode == 'probe' and name == 'emu/pce/system.fs' else original
            content = content.replace('emu/pce/', str(output / mode / 'emu/pce') + '/')
            path.write_text(content)
    return hashes


def parse(output):
    result = {'histograms': {}, 'zero_changes': []}
    before = None
    for line in output.splitlines():
        if line.startswith('STATE '):
            values = list(map(int, line.split()[1:]))
            if len(values) != len(FIELDS):
                raise RuntimeError('incomplete final state')
            result['state'] = dict(zip([name for name, _ in FIELDS], values))
        elif line.startswith('COUNTS '):
            result['counts'] = dict(zip(COUNTS, map(int, line.split()[1:])))
        elif line.startswith('HIST '):
            _, name, bucket, count = line.split()
            result['histograms'].setdefault(name, {})[bucket] = int(count)
        elif line.startswith('ZERO-BEFORE '):
            before = dict(zip([name for name, _ in FIELDS], map(int, line.split()[1:])))
        elif line.startswith('ZERO-AFTER '):
            after = dict(zip([name for name, _ in FIELDS], map(int, line.split()[1:])))
            result['zero_changes'].append({key: {'before': before[key], 'after': after[key]}
                                           for key in before if before[key] != after[key]})
    return result


def run_case(sigma, source, output, name, rom, frames, probe, setup=None):
    tag = name + ('-probe' if probe else '-control')
    script = output / (tag + '.fs'); pcm = output / (tag + '.pcm'); ppm = output / (tag + '.ppm')
    state_word = ': FINAL-STATE ." STATE " ' + ' '.join(expression + ' .' for _, expression in FIELDS) + ' CR ;\n'
    code = ['TRUE CONSTANT NO-PLAY-START', f'S" {source / "emu/pce/play.fs"}" INCLUDED ALSO PCE DEFINITIONS',
            'VARIABLE PROBE-PCM-FD', ': DRAIN PCM-DATA PCM-SIZE @ PROBE-PCM-FD @ WRITE-FILE THROW 0 PCM-SIZE ! ;',
            f'S" {rom}" LOAD-ROM RESET', f'S" {pcm}" W/O BIN CREATE-FILE THROW PROBE-PCM-FD !',
            "' DRAIN IS PCM-FULL"]
    if setup is None:
        code += [f': RUN {frames} 0 DO RUN-FRAME DRAIN LOOP ; RUN']
    else:
        code += [setup, 'DRAIN']
    code += ['PROBE-PCM-FD @ CLOSE-FILE THROW', f'S" {ppm}" DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM',
             state_word, 'FINAL-STATE']
    for region, expression in [('ram', 'RAM 8192'), ('vram', 'VRAM 32768 CELLS'), ('satb', 'SATB 256 CELLS')]:
        path = output / (tag + '.' + region)
        code += [f'S" {path}" W/O BIN CREATE-FILE THROW >R {expression} R@ WRITE-FILE THROW R> CLOSE-FILE THROW']
    if probe:
        code += ['PROBE-REPORT']
    code += [': VERIFIED DEPTH IF -4799 THROW THEN ; VERIFIED BYE']
    script.write_text('\n'.join(code) + '\n')
    stdout = command([sigma, str(script)]); (output / (tag + '.txt')).write_text(stdout)
    result = parse(stdout)
    result['sha256'] = {suffix: hashlib.sha256((output / (tag + '.' + suffix)).read_bytes()).hexdigest()
                        for suffix in ('pcm', 'ppm', 'ram', 'vram', 'satb')}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--revision', default='78596fd')
    parser.add_argument('--frames', type=int, default=10)
    parser.add_argument('--include-dda', action='store_true', help='also observe an enabled timer/IRQ workload')
    parser.add_argument('--output', type=Path, default=Path('build/device-probe'))
    args = parser.parse_args()
    if not 1 <= args.frames <= 120:
        parser.error('frames must be 1..120')
    revision = command(['git', 'rev-parse', args.revision + '^{commit}']).strip()
    output = args.output.resolve(); output.mkdir(parents=True, exist_ok=True)
    sigma_path = Path(shutil.which(args.sigma) or args.sigma).resolve()
    report = {'revision': revision, 'frames': args.frames,
              'sigma_path': str(sigma_path), 'sigma_sha256': hashlib.sha256(sigma_path.read_bytes()).hexdigest(),
              'source_sha256': freeze(revision, output),
              'method': 'frozen source instrumentation; call counts and state observations, not timing measurements',
              'workloads': {}, 'constructed_zero_cases': {}}
    demo = output / 'demo.pce'; wave = output / 'six-waves.pce'
    command([sys.executable, str(output / 'control/tools/demo.py'), str(demo)])
    command([sys.executable, str(output / 'control/tools/audio_demo.py'), '--mode', 'wave', str(wave)])
    workloads = [('demo', demo), ('six-waves', wave)]
    if args.include_dda:
        dda = output / 'timer-dda.pce'
        command([sys.executable, str(output / 'control/tools/audio_demo.py'), '--mode', 'dda', str(dda)])
        workloads.append(('timer-dda', dda))
    for name, rom in workloads:
        control = run_case(args.sigma, output / 'control', output, name, rom, args.frames, False)
        probe = run_case(args.sigma, output / 'probe', output, name, rom, args.frames, True)
        if control['state'] != probe['state'] or control['sha256'] != probe['sha256']:
            raise AssertionError((name, 'instrumentation changed state or output'))
        if sum(probe['histograms']['TICKS'].values()) != probe['counts']['calls']:
            raise AssertionError('call histogram lost observations')
        probe['rom_sha256'] = hashlib.sha256(rom.read_bytes()).hexdigest()
        probe['matches_control'] = True; report['workloads'][name] = probe
        counts = probe['counts']; zero = counts['zero_calls']
        print(name, counts, 'zero_ratio=', round(zero / counts['calls'], 6), 'state/output matched', flush=True)
    constructed = {
        'unchanged': '100 DEVICE-TICK 0 DEVICE-TICK',
        'scroll-threshold-lowered': '10 0 VDC! 2 2 VDC! 8 3 VDC! 100 DEVICE-TICK 2 3 VDC! 0 DEVICE-TICK',
        'vram-divider-decreased': '-1 DMA-BURST ! 100 DEVICE-TICK $1234 $3000 VR! $3000 16 REG! $4000 17 REG! 0 18 REG! 2 15 REG! VRAM-DMA 7 DEVICE-TICK 2 0 VCE! 0 DEVICE-TICK',
        'sat-divider-decreased': '-1 DMA-BURST ! 100 DEVICE-TICK $BEEF $6000 VR! $6000 19 REG! SAT-DMA 15 DEVICE-TICK 2 0 VCE! 0 DEVICE-TICK'}
    for name, setup in constructed.items():
        control = run_case(args.sigma, output / 'control', output, name, demo, args.frames, False, setup)
        probe = run_case(args.sigma, output / 'probe', output, name, demo, args.frames, True, setup)
        if control['state'] != probe['state'] or control['sha256'] != probe['sha256']:
            raise AssertionError((name, 'constructed case instrumentation changed output'))
        wanted_changes = 0 if name == 'unchanged' else 1
        if probe['counts']['zero_changed'] != wanted_changes:
            raise AssertionError((name, 'expected zero-tick side effect missing'))
        probe['setup'] = setup; probe['matches_control'] = True
        report['constructed_zero_cases'][name] = probe
        print(name, 'zero changes:', probe['zero_changes'], flush=True)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(output / 'report.json')


if __name__ == '__main__':
    main()
