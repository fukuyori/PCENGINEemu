#!/usr/bin/env python3
"""Local supplied-ROM execution observations; no bundled ROMs or hardware claims."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import time
import wave

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def literal(path):
    value = str(path.resolve())
    if any(c in value for c in '\r\n"') or not 0 < len(value.encode()) < 1024:
        raise ValueError('unsupported Forth filename')
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom', type=Path, action='append')
    parser.add_argument('--source', type=Path, default=ROOT)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--frames', type=int, default=120)
    parser.add_argument('--compare-idle', action='store_true', help='also observe AUTO without injected input')
    parser.add_argument('--output', type=Path, default=ROOT/'build/provided-roms')
    args = parser.parse_args()
    if args.frames < 100:
        parser.error('at least 100 frames are needed for the fixed input sequence')
    roms = args.rom or sorted((ROOT/'roms').rglob('*.pce'))
    if not roms:
        parser.error('no local .pce files found')
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    frozen = out/'source'
    if frozen.exists():
        parser.error('output/source already exists; use a fresh output directory')
    original = args.source.resolve()/'emu/pce'
    initial = {p.name: digest(p) for p in sorted(original.glob('*.fs'))}
    shutil.copytree(original, frozen/'emu/pce')
    source_hashes = {p.name: digest(p) for p in sorted((frozen/'emu/pce').glob('*.fs'))}
    if initial != source_hashes or initial != {p.name: digest(p) for p in sorted(original.glob('*.fs'))}:
        raise RuntimeError('source changed while freezing')
    sigma = Path(shutil.which(args.sigma) or args.sigma).resolve()
    report = {'scope': 'execution, input injection, and AUTO/scalar comparison; not full compatibility',
              'frames': args.frames, 'source_sha256': source_hashes,
              'sigma_sha256': digest(sigma),
              'state_fields': ['frame', 'master', 'cycles', 'pc', 'a', 'x', 'y', 'sp', 'p',
                               'samples', 'width', 'height', 'stack'],
              'memory': ['RAM', 'MPR', 'VRAM', 'SATB', 'PIXELS'],
              'excluded': 'other device internals; physical audio/window output; full gameplay compatibility',
              'input': 'frames 1-40 idle, 41-50 RUN, 51-70 idle, 71-80 RIGHT, 81-90 I, rest idle',
              'roms': []}
    for number, rom in enumerate(roms):
        rom = rom.resolve(); entry = {'path': str(rom), 'sha256': digest(rom), 'runs': {}}
        inputs = out/'inputs'; inputs.mkdir(exist_ok=True)
        frozen_rom = inputs/f'{number:02d}.pce'
        shutil.copyfile(rom, frozen_rom)
        if digest(frozen_rom) != entry['sha256'] or digest(rom) != entry['sha256']:
            raise RuntimeError('ROM changed while freezing')
        modes = [('scalar', 1), ('auto', 0)] + ([('idle', 0)] if args.compare_idle else [])
        for mode, engine in modes:
            prefix = out/f'{number:02d}-{mode}'
            ppm, wav, state = [prefix.with_suffix(s) for s in ('.ppm', '.wav', '.bin')]
            # Save emulated state without engine policy counters or process pointers.
            script = f'''0 CONSTANT NO-PLAY-START
INCLUDE emu/pce/play.fs
ALSO PCE DEFINITIONS
S" {literal(frozen_rom)}" LOAD-ROM RESET
{engine} FRAME-ENGINE !
S" {literal(ppm)}" DUP PPM-LEN ! PPM-NAME SWAP MOVE
S" {literal(wav)}" DUP WAV-LEN ! WAV-NAME SWAP MOVE
OPEN-WAVE ' SEND-SOUND IS PCM-FULL
: OBSERVE
 {args.frames} 0 DO
  {'0' if mode == 'idle' else 'I 40 50 WITHIN IF 8 ELSE I 70 80 WITHIN IF 32 ELSE I 80 90 WITHIN IF 1 ELSE 0 THEN THEN THEN'} BUTTONS !
  RUN-FRAME SEND-SOUND
 LOOP
 CAPTURE-PPM CLOSE-WAVE
 S" {literal(state)}" W/O BIN CREATE-FILE THROW {{ fd }}
 RAM 8192 fd WRITE-FILE THROW MPR 8 fd WRITE-FILE THROW
 VRAM 32768 CELLS fd WRITE-FILE THROW SATB 256 CELLS fd WRITE-FILE THROW
 PIXELS MAX-W MAX-H * CELLS fd WRITE-FILE THROW
 fd CLOSE-FILE THROW
 ." OBS " FRAME# @ . MASTER-CLOCK @ . CYCLES @ . PC @ . A @ . X @ . Y @ . SP @ . P @ .
 SAMPLE-COUNT @ . WIDTH @ . HEIGHT @ . DEPTH . CR ;
OBSERVE BYE
'''
            driver = prefix.with_suffix('.fs'); driver.write_text(script)
            start = time.monotonic()
            try:
                run = subprocess.run([str(sigma), str(driver)], cwd=frozen,
                                     capture_output=True, text=True, timeout=180)
                prefix.with_suffix('.log').write_text(run.stdout+run.stderr)
                line = next((s for s in run.stdout.splitlines() if s.startswith('OBS ')), '')
                values = list(map(int, line.split()[1:])) if line else []
                result = {'returncode': run.returncode, 'seconds': time.monotonic()-start,
                          'state': values, 'completed': run.returncode == 0 and len(values) == 13
                          and values[0] == args.frames and values[-1] == 0}
                if result['completed']:
                    result['sha256'] = {p.suffix: digest(p) for p in (ppm, wav, state)}
                    with wave.open(str(wav)) as audio:
                        result['audio_frames'] = audio.getnframes()
                        result['audio_format'] = [audio.getframerate(), audio.getnchannels(), audio.getsampwidth()]
                        result['completed'] = (result['audio_format'] == [48000, 2, 2]
                                               and result['audio_frames'] == values[9])
                entry['runs'][mode] = result
            except subprocess.TimeoutExpired:
                entry['runs'][mode] = {'completed': False, 'timeout_seconds': 180}
        a, b = entry['runs']['scalar'], entry['runs']['auto']
        entry['equal'] = (a.get('completed', False) and b.get('completed', False)
                          and a['state'] == b['state'] and a['sha256'] == b['sha256'])
        if args.compare_idle:
            idle = entry['runs']['idle']
            entry['idle_completed'] = idle.get('completed', False)
            if b.get('completed') and idle.get('completed'):
                entry['input_changes'] = {label: b['sha256'][suffix] != idle['sha256'][suffix]
                                          for label, suffix in [('picture', '.ppm'), ('pcm', '.wav'), ('memory', '.bin')]}
        report['roms'].append(entry)
        (out/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
        print(rom.name, 'AUTO/scalar equal' if entry['equal'] else 'execution/comparison failed', flush=True)
    if not all(r['equal'] and r.get('idle_completed', True) for r in report['roms']):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
