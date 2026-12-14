#!/usr/bin/env python3
"""Compare CPU PSG-write traces, complete PCM and state with a per-clock oracle."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from psg_transition_demo import MODES, make_psg_transition_demo
spec = importlib.util.spec_from_file_location('audio_reference', ROOT/'tests/audio.py')
audio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audio)

STATE = r'''
: PT-STATE
 CHANNEL @ . BALANCE @ . LFO-FREQ @ . LFO-CONTROL @ .
 PSG-PENDING @ . PSG-REMAINDER @ . SAMPLE-CLOCK @ . SAMPLE-COUNT @ .
 48 0 DO PSG-REGS I CELLS + @ . LOOP
 192 0 DO WAVES I + C@ . LOOP
 6 0 DO WINDEX I CELLS + @ . LOOP 6 0 DO WTIMER I CELLS + @ . LOOP
 6 0 DO NTIMER I CELLS + @ . LOOP 6 0 DO LFSR I CELLS + @ . LOOP
 6 0 DO NOUT I CELLS + @ . LOOP ;
: PT-TRACE { value port -- }
 ." WRITE " MASTER-CLOCK @ . CYCLES @ . PC @ . LINE-CLOCK @ . port 15 AND . value .
 PT-STATE CR ;
' PT-TRACE IS PT-WRITE-TRACE
'''


def expected_writes(mode):
    initial = [(0, 2), (1, 255), (4, 64), (4, 0)]
    initial += [(6, (7*i+3) % 32) for i in range(32)]
    initial += [(2, 13), (3, 0), (5, 255)]
    tail = {
        'active-wave': [(4, 159), (6, 30), (6, 1), (6, 18), (4, 31),
                        (6, 17), (6, 9), (4, 159), (6, 28)],
        'off-wave': [(6, v) for v in [29, 6, 24, 11, 2]] + [(4, 159), (4, 31)]
                    + [(6, v) for v in [19, 8, 25]] + [(4, 159)],
        'dda-transitions': [(4, 31), (6, 23), (4, 159), (4, 223), (6, 27),
                            (4, 95), (6, 5), (4, 31), (6, 21), (4, 159),
                            (4, 31), (4, 95), (6, 29), (4, 223), (4, 159), (6, 12)]}
    return initial + tail[mode]


def wanted_state(model):
    return ([model.channel, model.balance, model.lfo_frequency, model.lfo_control,
             0, model.time % 6, model.time*audio.RATE-model.samples*audio.MASTER, model.samples]
            + [v for ch in model.reg for v in ch] + [v for ch in model.wave for v in ch]
            + model.pos + model.timer + model.noise_timer + model.seed + model.noise_out)


def freeze(source, target, trace):
    if target.exists(): shutil.rmtree(target)
    shutil.copytree(source/'emu/pce', target/'emu/pce')
    if trace:
        system = target/'emu/pce/system.fs'
        text = system.read_text()
        marker = ': MACHINE-IO! { val port -- }'
        if text.count(marker) != 1 or text.count('2 OF val port PSG-WRITE ENDOF') != 1:
            raise RuntimeError('CPU PSG-write trace marker changed')
        text = text.replace(marker, '''DEFER PT-WRITE-TRACE
: NO-PT-TRACE 2DROP ; ' NO-PT-TRACE IS PT-WRITE-TRACE
: MACHINE-IO! { val port -- }''')
        text = text.replace('2 OF val port PSG-WRITE ENDOF', '2 OF val port PSG-WRITE val port PT-WRITE-TRACE ENDOF')
        system.write_text(text)


def run(source, folder, rom, sigma, trace, gain_cache=False):
    folder.mkdir(parents=True, exist_ok=True)
    pcm = folder/'sound.pcm'
    driver = folder/'run.fs'
    # PCM buffer remains below capacity for this finite program plus 120k tail.
    state_word = STATE if trace else STATE.split(': PT-TRACE')[0]
    driver.write_text('INCLUDE emu/pce/pce.fs ALSO PCE DEFINITIONS\n'+state_word+f'''
S" {rom}" LOAD-ROM RESET 1 FRAME-ENGINE ! PCM-DATA PCM-CAPACITY ERASE
[DEFINED] PSG-GAIN-CACHE [IF] {int(gain_cache)} PSG-GAIN-CACHE ! [THEN]
: EXECUTE-ROM
 0 {{ steps }} BEGIN RAM C@ $A5 <> WHILE
  MACHINE-STEP steps 1+ TO steps steps 10000 > IF -4885 THROW THEN
 REPEAT ; EXECUTE-ROM
120000 DEVICE-TICK PSG-SYNC
S" {pcm}" W/O BIN CREATE-FILE THROW CONSTANT PT-FD
PCM-DATA PCM-SIZE @ PT-FD WRITE-FILE THROW PT-FD CLOSE-FILE THROW
: RESULT ." FINAL " MASTER-CLOCK @ . CYCLES @ . PC @ . PT-STATE CR ; RESULT
DEPTH . BYE
''')
    result = subprocess.run([sigma, str(driver)], cwd=source, capture_output=True, text=True, timeout=30)
    (folder/'stdout.txt').write_text(result.stdout+result.stderr)
    if result.returncode or result.stdout.splitlines()[-1].strip() != '0':
        raise RuntimeError(result.stdout+result.stderr)
    writes = [list(map(int, line.split()[1:])) for line in result.stdout.splitlines() if line.startswith('WRITE ')]
    final = list(map(int, next(line for line in result.stdout.splitlines() if line.startswith('FINAL ')).split()[1:]))
    return writes, final, pcm.read_bytes()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, default=ROOT)
    p.add_argument('--sigma', default='sigma')
    p.add_argument('--mode', choices=MODES, action='append')
    p.add_argument('--phase', choices=range(6), type=int, action='append')
    p.add_argument('--output', type=Path, default=ROOT/'build/psg-transitions')
    args = p.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    hashes = lambda root: {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root/'emu/pce').glob('*.fs'))}
    source = args.source.resolve(); initial = hashes(source)
    for label, traced in [('control', False), ('trace', True)]:
        freeze(source, out/label, traced)
        if initial != hashes(source): raise RuntimeError('source changed while freezing')
        if not traced and hashes(out/label) != initial: raise RuntimeError('control source differs')
    sigma = Path(shutil.which(args.sigma) or args.sigma).resolve()
    report = {'sigma_path': str(sigma), 'sigma_sha256': hashlib.sha256(sigma.read_bytes()).hexdigest(),
              'test_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'scope': 'selected digital PSG transitions, not hardware or analog comparison',
              'source_sha256': initial, 'instrumented_sha256': hashes(out/'trace'),
              'oracle_sha256': hashlib.sha256((ROOT/'tests/audio.py').read_bytes()).hexdigest(),
              'generator_sha256': hashlib.sha256((ROOT/'tools/psg_transition_demo.py').read_bytes()).hexdigest(),
              'cases': []}
    for mode in args.mode or MODES:
        for phase in args.phase or [0, 1, 5]:
            name = mode+'-'+str(phase)
            rom = out/(name+'.pce'); rom.write_bytes(make_psg_transition_demo(mode, phase))
            _, before, raw = run(out/'control', out/(name+'-control'), rom, args.sigma, False)
            writes, final, actual = run(out/'trace', out/(name+'-trace'), rom, args.sigma, True)
            if before != final or raw != actual:
                raise AssertionError(name+': instrumentation changed final state or PCM')
            if [(w[4], w[5]) for w in writes] != expected_writes(mode):
                raise AssertionError(name+': CPU did not produce the intended complete register sequence')
            model = audio.Reference(); states = []
            coverage = {'active_wave_writes': 0, 'off_wave_writes': 0, 'dda_writes': 0, 'dda_resets': 0}
            for number, write in enumerate(writes):
                master, cycles, pc, line, reg, value = write[:6]
                if master < model.time or master % 1365 != line:
                    raise AssertionError((name, 'write clock', write[:6]))
                model.advance(master-model.time)
                old_control = model.reg[2][4]; old_position = model.pos[2]
                old_wave = model.wave[2].copy()
                model.write(reg, value)
                if reg == 6:
                    if old_control & 64:
                        coverage['dda_writes'] += 1
                        if model.wave[2] != old_wave or model.pos[2] != old_position:
                            raise AssertionError(name+': DDA write changed waveform memory or index')
                    elif old_control & 128:
                        coverage['active_wave_writes'] += 1
                        if model.pos[2] != old_position:
                            raise AssertionError(name+': active write incremented waveform index')
                    else:
                        coverage['off_wave_writes'] += 1
                        if model.pos[2] != (old_position+1) % 32:
                            raise AssertionError(name+': stopped waveform write failed to increment index')
                if reg == 4 and (value & 64 or old_control & 64):
                    coverage['dda_resets'] += 1
                    if model.pos[2] != 0:
                        raise AssertionError(name+': DDA mode transition did not reset index')
                expected = wanted_state(model)
                if write[6:] != expected:
                    at = next((i for i, (a,b) in enumerate(zip(write[6:],expected)) if a != b), min(len(write[6:]),len(expected)))
                    raise AssertionError((name, 'write state', number, master, reg, value, at,
                                          write[6:][at:at+1], expected[at:at+1]))
                states.append({'master': master, 'cycles': cycles, 'pc': pc, 'phase': line,
                               'reg': reg, 'value': value, 'position': model.pos[2],
                               'wave_timer': model.timer[2], 'control': model.reg[2][4],
                               'position_before_write': old_position, 'dda': model.reg[2][6], 'wave': model.wave[2].copy()})
            model.advance(final[0]-model.time)
            if final[3:] != wanted_state(model) or actual != model.pcm:
                at = next((i for i,(a,b) in enumerate(zip(actual,model.pcm)) if a != b), min(len(actual),len(model.pcm)))
                raise AssertionError((name, 'final state or PCM', at//4, len(actual), len(model.pcm)))
            report['cases'].append({'name': name, 'mode': mode, 'nop_phase': phase,
                 'rom_sha256': hashlib.sha256(rom.read_bytes()).hexdigest(), 'samples': model.samples,
                 'pcm_sha256': hashlib.sha256(actual).hexdigest(), 'master_ticks': model.time,
                 'write_count': len(writes), 'coverage': coverage, 'writes': states})
            print(name, len(writes), 'CPU writes/state and', model.samples, 'PCM frames match', flush=True)
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(len(report['cases']), 'CPU-driven PSG transition cases passed')


if __name__ == '__main__':
    main()
