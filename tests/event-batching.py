#!/usr/bin/env python3
"""Compare model state against eager execution or a frozen scalar core."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from demo import make_demo
from audio_demo import make_audio_demo

# Pointer tables and compiled execution tokens differ between processes.
# Model registers, all mutable device memories and callback observations do not.
ARRAYS = [('RAM', 8192), ('MPR', 8), ('VREG', 32*8),
          ('VRAM', 32768*8), ('SATB', 256*8), ('COLORS', 512*8),
          ('RGB', 512*8), ('PIXELS', 512*256*8), ('FRAME-RGB', 512*256*4),
          ('BG-LINE', 512*8), ('SP-LINE', 512*8), ('LINE-RGB', 512*8),
          ('COLOR-EVENTS', 1024*3*8), ('PSG-REGS', 48*8), ('WAVES', 192),
          ('WINDEX', 6*8), ('WTIMER', 6*8), ('NTIMER', 6*8),
          ('LFSR', 6*8), ('NOUT', 6*8), ('PCM-DATA', 65536)]
EXTRA = ['EB-OBSERVATIONS', 'EB-OBS-HASH', 'EB-CALLBACKS', 'EB-CB-MASTER', 'EB-CB-LINE',
         'EB-CB-CYCLES', 'EB-CB-ACTIVE', 'EB-CB-SP', 'EB-CB-PC', 'EB-RESULT',
         'EB-HOOK-IO-READ', 'EB-HOOK-IO-WRITE', 'EB-HOOK-BLOCK', 'EB-HOOK-PCM',
         'EB-CB-HOOK-IO-READ', 'EB-CB-HOOK-IO-WRITE', 'EB-CB-HOOK-BLOCK', 'EB-CB-HOOK-PCM']
PRIVATE = {'DEVICE-PENDING', 'BATCH-LIMIT', 'FRAME-BATCH', 'BATCH-ENABLED',
           'RENDER-FAST', 'RENDER-FAST-ROWS', 'VIDEO-ERASE', 'VIDEO-ZERO-TILES', 'VIDEO-ERASE-ROWS',
           'PSG-GAIN-CACHE'}
PRELUDE = r'''
ALSO PCE DEFINITIONS
VARIABLE EB-OUT-FD
VARIABLE EB-OBSERVATIONS VARIABLE EB-OBS-HASH VARIABLE EB-CALLBACKS
VARIABLE EB-CB-MASTER VARIABLE EB-CB-LINE VARIABLE EB-CB-CYCLES VARIABLE EB-CB-ACTIVE
VARIABLE EB-CB-SP VARIABLE EB-CB-PC
VARIABLE EB-RESULT
VARIABLE EB-EXPECT-READ VARIABLE EB-EXPECT-WRITE
VARIABLE EB-EXPECT-BLOCK VARIABLE EB-EXPECT-PCM
VARIABLE EB-HOOK-IO-READ VARIABLE EB-HOOK-IO-WRITE
VARIABLE EB-HOOK-BLOCK VARIABLE EB-HOOK-PCM
VARIABLE EB-CB-HOOK-IO-READ VARIABLE EB-CB-HOOK-IO-WRITE
VARIABLE EB-CB-HOOK-BLOCK VARIABLE EB-CB-HOOK-PCM
: EB-EXPECT-HOOKS
 ['] IO@ DEFER@ EB-EXPECT-READ ! ['] IO! DEFER@ EB-EXPECT-WRITE !
 ['] BLOCK-TICK DEFER@ EB-EXPECT-BLOCK ! ['] PCM-FULL DEFER@ EB-EXPECT-PCM ! ;
: EB-CHECK-HOOKS
 ['] IO@ DEFER@ EB-EXPECT-READ @ = DUP EB-HOOK-IO-READ ! 0= IF -4791 THROW THEN
 ['] IO! DEFER@ EB-EXPECT-WRITE @ = DUP EB-HOOK-IO-WRITE ! 0= IF -4792 THROW THEN
 ['] BLOCK-TICK DEFER@ EB-EXPECT-BLOCK @ = DUP EB-HOOK-BLOCK ! 0= IF -4793 THROW THEN
 ['] PCM-FULL DEFER@ EB-EXPECT-PCM @ = DUP EB-HOOK-PCM ! 0= IF -4794 THROW THEN ;
: EB-OBSERVE
 1 EB-OBSERVATIONS +!
 EB-OBS-HASH @ 65599 * MASTER-CLOCK @ XOR LINE-CLOCK @ XOR
 $FFFFFFFF AND EB-OBS-HASH ! ;
: EB-OBS-IO@ EB-OBSERVE MACHINE-IO@ ;
: EB-OBS-IO! EB-OBSERVE MACHINE-IO! ;
: EB-NOTE-CALLBACK
 EB-CHECK-HOOKS
 EB-HOOK-IO-READ @ EB-CB-HOOK-IO-READ ! EB-HOOK-IO-WRITE @ EB-CB-HOOK-IO-WRITE !
 EB-HOOK-BLOCK @ EB-CB-HOOK-BLOCK ! EB-HOOK-PCM @ EB-CB-HOOK-PCM !
 1 EB-CALLBACKS +! MASTER-CLOCK @ EB-CB-MASTER ! LINE-CLOCK @ EB-CB-LINE !
 CYCLES @ EB-CB-CYCLES ! CPU-ACTIVE @ EB-CB-ACTIVE !
 SP @ EB-CB-SP ! PC @ EB-CB-PC ! ;
: EB-DRAIN 0 PCM-SIZE ! ;
: EB-DEFAULT-SINK EB-NOTE-CALLBACK EB-DRAIN ;
: EB-FAIL-SINK EB-NOTE-CALLBACK -4781 THROW ;
: EB-BLOCK-TICK EB-OBSERVE ADVANCE-CPU ;
: EB-REBIND-SINK EB-NOTE-CALLBACK EB-DRAIN ;
: EB-CHANGE-HOOK
 EB-NOTE-CALLBACK ['] EB-OBS-IO@ IS IO@ ['] EB-OBS-IO! IS IO!
 ['] EB-BLOCK-TICK IS BLOCK-TICK ['] EB-REBIND-SINK IS PCM-FULL
 EB-EXPECT-HOOKS EB-CHECK-HOOKS EB-DRAIN ;
: EB-REBIND-FAIL EB-CHANGE-HOOK -4783 THROW ;
: EB-RESET-SINK EB-NOTE-CALLBACK RESET EB-EXPECT-HOOKS ;
: EB-STEP-SINK EB-NOTE-CALLBACK EB-DRAIN MACHINE-STEP EB-CHECK-HOOKS ;
: EB-NESTED-SINK
 EB-NOTE-CALLBACK EB-DRAIN EB-CALLBACKS @ 1 = IF RUN-FRAME THEN EB-CHECK-HOOKS ;
: EB-BAD-OP -4782 THROW ;
: EB-WRITE-STATE EB-OUT-FD @ WRITE-FILE THROW ;
'''


def basic_rom(block=False):
    image = bytearray([0xEA] * 8192)
    code = ([0x73, 0, 0x22, 0, 0x24, 16, 0, 0x4C, 0, 0xE0]
            if block else [0xE8, 0x80, 0xFD])
    image[:len(code)] = bytes(code)
    image[0x100] = 0x40  # RTI, timer and VDC IRQ vectors
    for offset in (0x1FF6, 0x1FF8, 0x1FFA, 0x1FFC):
        image[offset:offset+2] = bytes([0, 0xE1])
    image[0x1FFE:] = bytes([0, 0xE0])
    return image


def scalars(source):
    result = []
    for path in sorted((source/'emu/pce').glob('*.fs')):
        if path.name == 'play.fs':
            continue
        code = '\n'.join(line.split('\\', 1)[0] for line in path.read_text().splitlines())
        for name in re.findall(r'\bVARIABLE\s+(\S+)', code):
            # Engine configuration/counters are not emulated CPU/device state.
            if name not in result and name not in PRIVATE and not name.startswith(('BATCH-', 'FRAME-', 'WAIT-', 'POLL-', 'SPIN-', 'PSG-GAIN-')):
                result.append(name)
    return result


def source_hashes(source):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((source/'emu/pce').glob('*.fs'))}


def driver(rom, output, variables, setup, body, mode=0, require_engine=False):
    save = ['CREATE EB-SCALARS ' + str(len(variables)*8) + ' ALLOT', ': EB-SAVE EB-CHECK-HOOKS']
    save += [f' {name} @ EB-SCALARS {index*8} + !' for index, name in enumerate(variables)]
    save += [f' EB-SCALARS {len(variables)*8} EB-WRITE-STATE']
    save += [f' {name} {size} EB-WRITE-STATE' for name, size in ARRAYS]
    save += [' ;']
    return ('INCLUDE emu/pce/pce.fs\n' + PRELUDE + '\n'.join(save) + '\n'
            + f'S" {output}" W/O BIN CREATE-FILE THROW EB-OUT-FD !\n'
            + f'S" {rom}" LOAD-ROM RESET\n'
            + "PCM-DATA PCM-CAPACITY ERASE ' EB-DEFAULT-SINK IS PCM-FULL\n"
            + (f'{mode} FRAME-ENGINE !\n' if require_engine else
               f'[DEFINED] FRAME-ENGINE [IF] {mode} FRAME-ENGINE ! [ELSE] '
               + ('[DEFINED] BATCH-ENABLED [IF] 0 BATCH-ENABLED ! [THEN] ' if mode == 1 else '')
               + '[THEN]\n')
            + setup + '\nEB-EXPECT-HOOKS\n: EB-EXERCISE\n' + body + '\n; EB-EXERCISE\n'
            + 'EB-OUT-FD @ CLOSE-FILE THROW\n'
            + '[DEFINED] FRAME-BATCH-ENTRIES [IF] '
            + 'FRAME-BATCH-ENTRIES @ . FRAME-PROBE-ENTRIES @ . '
            + 'FRAME-SCALAR-ENTRIES @ . FRAME-LAST-ENGINE @ . '
            + '[ELSE] 0 . 0 . 0 . 0 . [THEN] DEPTH . BYE\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, help='optional frozen scalar source; default disables batching in the current canonical core')
    parser.add_argument('--mode', choices=['auto', 'batch', 'all'], default='all',
                        help='candidate FRAME-ENGINE: AUTO=0 or forced BATCH=2; default compares both')
    parser.add_argument('--candidate', type=Path, default=ROOT)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--output', type=Path, default=ROOT/'build/event-equivalence')
    parser.add_argument('--prototype-optimizations', action='store_true')
    args = parser.parse_args()
    args.output = args.output.resolve(); args.output.mkdir(parents=True, exist_ok=True)
    baseline = (args.baseline or args.candidate).resolve(); candidate = args.candidate.resolve()
    hashes = {'before': source_hashes(baseline), 'after': source_hashes(candidate)}
    variables = scalars(baseline) + EXTRA
    frame_body = '4 0 DO RUN-FRAME EB-SAVE EB-DRAIN LOOP MACHINE-STEP EB-SAVE'
    bad_rom = basic_rom()
    bad_rom[:32] = bytes([0xE8]*32)
    vrr_rom = basic_rom()
    vrr_rom[:4] = bytes([0xAD, 3, 0, 0xE8])
    cases = [
        ('demo', make_demo(), '', frame_body),
        ('six-waves', make_audio_demo('wave'), '', frame_body),
        ('fast-timer', basic_rom(), '1 FAST ! 0 P ! 0 0 TIMER-WRITE 1 1 TIMER-WRITE', frame_body),
        ('slow', basic_rom(), '', frame_body),
        ('block', basic_rom(True), '1 FAST !', frame_body),
        ('custom-block', basic_rom(True), "1 FAST ! ' EB-BLOCK-TICK IS BLOCK-TICK", frame_body),
        ('custom-io', make_demo(), "' EB-OBS-IO@ IS IO@ ' EB-OBS-IO! IS IO!", frame_body),
        ('hook-change', make_demo(), "PCM-CAPACITY PCM-SIZE ! ' EB-CHANGE-HOOK IS PCM-FULL", frame_body),
        ('hook-change-throw', basic_rom(),
         "1 FAST ! 200 LINE-CLOCK ! 3 SCROLL-LATCHED ! PCM-CAPACITY PCM-SIZE ! ' EB-REBIND-FAIL IS PCM-FULL",
         "['] RUN-FRAME CATCH EB-RESULT ! EB-SAVE"),
        ('reset-callback', basic_rom(),
         "1 FAST ! 200 LINE-CLOCK ! 3 SCROLL-LATCHED ! PCM-CAPACITY PCM-SIZE ! ' EB-RESET-SINK IS PCM-FULL",
         "['] RUN-FRAME CATCH EB-RESULT ! EB-SAVE"),
        ('sample-throw', basic_rom(),
         "1 FAST ! 200 LINE-CLOCK ! 3 SCROLL-LATCHED ! PCM-CAPACITY PCM-SIZE ! ' EB-FAIL-SINK IS PCM-FULL",
         "['] RUN-FRAME CATCH EB-RESULT ! EB-SAVE"),
        ('block-pcm-throw', basic_rom(True),
         "1 FAST ! 200 LINE-CLOCK ! 3 SCROLL-LATCHED ! PCM-CAPACITY PCM-SIZE ! ' EB-FAIL-SINK IS PCM-FULL",
         "['] RUN-FRAME CATCH EB-RESULT ! EB-SAVE"),
        ('line-then-throw', basic_rom(),
         "1 FAST ! 1300 LINE-CLOCK ! 3 SCROLL-LATCHED ! PCM-CAPACITY PCM-SIZE ! ' EB-FAIL-SINK IS PCM-FULL",
         "['] RUN-FRAME CATCH EB-RESULT ! EB-SAVE"),
        ('cpu-throw', bad_rom,
         "1 FAST ! 200 LINE-CLOCK ! 3 SCROLL-LATCHED ! ' EB-BAD-OP OPS $EA CELLS + !",
         "['] RUN-FRAME CATCH EB-RESULT ! EB-SAVE"),
        ('public-step-callback', basic_rom(),
         "1 FAST ! 200 LINE-CLOCK ! 3 SCROLL-LATCHED ! PCM-CAPACITY PCM-SIZE ! ' EB-STEP-SINK IS PCM-FULL",
         frame_body),
        ('nested-frame-callback', basic_rom(),
         "1 FAST ! 200 LINE-CLOCK ! 3 SCROLL-LATCHED ! PCM-CAPACITY PCM-SIZE ! ' EB-NESTED-SINK IS PCM-FULL",
         frame_body),
        ('vrr-postwait-queue', vrr_rom,
         '1 FAST ! 255 MPR C! 2 VSELECT ! $100 1 REG! $CAFE $100 VR! $ABCD VREAD ! '
         '200 LINE-CLOCK ! 3 SCROLL-LATCHED ! '
         '[DEFINED] FRAME-BATCH [IF] -1 FRAME-BATCH ! DEVICE-BATCH-REFRESH [THEN]',
         'MACHINE-STEP-BODY EB-SAVE MACHINE-STEP-BODY EB-SAVE'),
        ('zero-tick', basic_rom(),
         '$CAFE $100 VR! $100 16 REG! $200 17 REG! 0 18 REG! VRAM-DMA '
         '7 VRAM-CLOCK ! 2 CCONTROL ! 100 LINE-CLOCK !',
         '0 DEVICE-TICK EB-SAVE'),
    ]
    report = {'baseline': str(baseline), 'candidate': str(candidate),
              'source_sha256': hashes,
              'reference': 'frozen external scalar' if args.baseline else 'current canonical core with batching disabled',
              'scalar_fields': variables,
              'engine_modes': {'scalar': 1, 'auto': 0, 'batch': 2},
              'hook_checks': 'process-local expected execution-token equality, callback and snapshot boundaries',
              'arrays': ARRAYS, 'prototype_optimizations':args.prototype_optimizations,
              'cases': [], 'scope': 'scalar model equivalence, not hardware validation'}
    record_size = len(variables)*8 + sum(size for _, size in ARRAYS)
    for mode_name, mode in ([('auto', 0), ('batch', 2)] if args.mode == 'all' else [(args.mode, {'auto': 0, 'batch': 2}[args.mode])]):
        for name, rom, setup, body in cases:
            results = {}
            diagnostics = {}
            for kind, source in [('before', baseline), ('after', candidate)]:
                with tempfile.TemporaryDirectory(prefix=name+'-'+mode_name+'-'+kind+'-', dir=args.output) as folder:
                    folder = Path(folder)
                    shutil.copytree(source/'emu/pce', folder/'emu/pce')
                    image = folder/'test.pce'; image.write_bytes(rom)
                    target = args.output/(name+'-'+mode_name+'-'+kind+'.bin')
                    extra = '1 POLL-RETRY ! 1 VIDEO-ERASE ! 1 PSG-GAIN-CACHE ! 0 POLL-ENGINE ! ' if args.prototype_optimizations and kind=='after' else ''
                    script = folder/'test.fs'; script.write_text(driver(image, target, variables, extra+setup, body, 1 if kind == 'before' else mode, kind == 'after'))
                    run = subprocess.run([args.sigma, str(script)], cwd=folder,
                                         text=True, capture_output=True, timeout=60)
                    words = run.stdout.split()
                    if run.returncode or len(words) != 5 or words[-1] != '0':
                        raise RuntimeError(name+' '+kind+'\n'+run.stdout+run.stderr)
                    diagnostics[kind] = dict(zip(
                        ['batch_entries', 'probe_entries', 'scalar_entries', 'last_engine'],
                        map(int, words[:4])))
                    data = target.read_bytes()
                    if not data or len(data) % record_size:
                        raise AssertionError((name, kind, 'snapshot size', len(data), record_size))
                    results[kind] = data
            if mode == 2 and name in {'sample-throw', 'line-then-throw', 'cpu-throw', 'block-pcm-throw', 'hook-change-throw'}:
                if diagnostics['after']['batch_entries'] < 1:
                    raise AssertionError(f'{name}: early throw did not enter forced BATCH')
            before, after = results['before'], results['after']
            if before != after:
                at = next((i for i, (a, b) in enumerate(zip(before, after)) if a != b), min(len(before), len(after)))
                offset = at % record_size
                field = variables[offset//8] if offset < len(variables)*8 else 'device memory'
                raise AssertionError(f'{name}: snapshot {at//record_size}, {field}, byte {offset} differs')
            report['cases'].append({'name': name, 'mode': mode_name, 'engine_diagnostics': diagnostics, 'snapshots': len(before)//record_size,
                                    'bytes': len(before), 'sha256': hashlib.sha256(before).hexdigest(),
                                    'observations': [{field: int.from_bytes(
                                        before[base + variables.index(field)*8:base + variables.index(field)*8 + 8],
                                        'little', signed=True) for field in EXTRA}
                                        for base in range(0, len(before), record_size)]})
            print(mode_name, name, len(before)//record_size, 'complete model snapshots identical', flush=True)
    if hashes != {'before': source_hashes(baseline), 'after': source_hashes(candidate)}:
        raise RuntimeError('core sources changed during comparison; rerun with fixed sources')
    (args.output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f'{len(report["cases"])} mode/scenario comparisons, complete model state and callback observations matched')


if __name__ == '__main__':
    main()
