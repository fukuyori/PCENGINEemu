#!/usr/bin/env python3
"""Observe original sprite-capacity ROMs; short-window output is not implemented."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from sprite_fetch_demo import CASES, make_sprite_fetch_demo


def expected(config):
    palette = [0, 0x038, 0x1C0, 0x007, 0x1FF, 0x1C7, 0x03F, 0x1F8,
               0x092, 0x124, 0x16D, 0x0DB, 0x1B6, 0x049, 0x0E4, 0x11B]
    def rgb(c):
        return bytes(((c >> 3 & 7)*255//7, (c >> 6 & 7)*255//7, (c & 7)*255//7))
    image = bytearray()
    spacing = config['width']//16
    for y in range(32):
        for x in range(config['width']):
            sprite, sx = divmod(x, spacing)
            color = ((2+sprite+sx//4+(y-8)//4-1) % 15)+1 if 8 <= y < 24 and sx < 16 else 0
            if config['sm'] == 1:
                color &= 3
            image += rgb(palette[color] if color else 0x049)
    return bytes(image)


def replace(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError('trace marker changed: '+old)
    return text.replace(old, new)


def instrument(source):
    system = source/'emu/pce/system.fs'
    text = system.read_text()
    text = replace(text, ': DEVICE-TICK { ticks -- }', '''DEFER SF-ROM-DEVICE
: NO-SF-ROM-DEVICE DROP ; ' NO-SF-ROM-DEVICE IS SF-ROM-DEVICE
DEFER SF-ROM-PORT
: NO-SF-ROM-PORT 2DROP ; ' NO-SF-ROM-PORT IS SF-ROM-PORT
: DEVICE-TICK { ticks -- }''')
    text = replace(text, 'ticks MASTER-CLOCK +! PERIPHERAL-CODE', 'ticks MASTER-CLOCK +! ticks SF-ROM-DEVICE PERIPHERAL-CODE')
    text = replace(text, '0 OF val port VDC! ENDOF', '0 OF val port VDC! val port SF-ROM-PORT ENDOF')
    system.write_text(text)
    vram = source/'emu/pce/vram.fs'
    text = vram.read_text()
    text = replace(text, ': CPU-VRAM-SERVICE ( -- )', '''VARIABLE SF-ROM-SERVICE-PHASE
DEFER SF-ROM-BUS DEFER SF-ROM-COMMIT
: NO-SF-ROM-BUS 2DROP ; ' NO-SF-ROM-BUS IS SF-ROM-BUS
: NO-SF-ROM-COMMIT DROP 2DROP ; ' NO-SF-ROM-COMMIT IS SF-ROM-COMMIT
: CPU-VRAM-SERVICE ( -- )''')
    text = replace(text, 'CPU-WRITE-DATA @ 0 REG@ VR!', 'CPU-WRITE-DATA @ 0 REG@ SF-ROM-SERVICE-PHASE @ SF-ROM-COMMIT CPU-WRITE-DATA @ 0 REG@ VR!')
    text = replace(text, ': CPU-VRAM-BUS-TICK { ticks phase -- }', ': CPU-VRAM-BUS-TICK { ticks phase -- } ticks phase SF-ROM-BUS')
    text = replace(text, 'phase CPU-VRAM-SLOT? IF CPU-VRAM-SERVICE THEN', 'phase CPU-VRAM-SLOT? IF phase SF-ROM-SERVICE-PHASE ! CPU-VRAM-SERVICE THEN')
    vram.write_text(text)


TRACE = r'''
VARIABLE SF-ROM-POSITION VARIABLE SF-ROM-BUS-START VARIABLE SF-ROM-BUS-PHASE
: ROM-DEVICE { ticks -- } MASTER-CLOCK @ ticks - SF-ROM-POSITION ! ;
: ROM-BUS { ticks phase -- }
 SF-ROM-POSITION @ SF-ROM-BUS-START ! phase SF-ROM-BUS-PHASE ! ticks SF-ROM-POSITION +! ;
: ROM-COMMIT { value address phase -- }
 RAM 4 + C@ $A5 = IF
 ." COMMIT " FRAME# @ . SF-ROM-BUS-START @ phase SF-ROM-BUS-PHASE @ - + .
 phase . SCANLINE @ . CYCLES @ . address . value . MASTER-CLOCK @ . CR THEN ;
: ROM-PORT { value port -- }
 port 3 AND 3 = IF VSELECT @ 2 = IF RAM 4 + C@ $A5 = IF
  ." REQUEST " FRAME# @ . MASTER-CLOCK @ . LINE-CLOCK @ . SCANLINE @ . CYCLES @ .
  0 REG@ . value 8 LSHIFT VLATCH @ OR . CR
 THEN ELSE
  ." REGISTER " FRAME# @ . MASTER-CLOCK @ . LINE-CLOCK @ . SCANLINE @ . CYCLES @ .
  VSELECT @ . VSELECT @ REG@ . CR
 THEN THEN ;
' ROM-DEVICE IS SF-ROM-DEVICE ' ROM-BUS IS SF-ROM-BUS
' ROM-COMMIT IS SF-ROM-COMMIT ' ROM-PORT IS SF-ROM-PORT
'''


def run(source, folder, rom, frames, sigma, traced):
    folder.mkdir(parents=True, exist_ok=True)
    ppm, state = folder/'frame.ppm', folder/'state.bin'
    script = folder/'run.fs'
    script.write_text('TRUE CONSTANT NO-PLAY-START INCLUDE emu/pce/play.fs ALSO PCE DEFINITIONS\n'+
                      (TRACE if traced else '')+f'''
S" {rom}" LOAD-ROM RESET 1 FRAME-ENGINE !
: DRAIN 0 PCM-SIZE ! ; ' DRAIN IS PCM-FULL
: EXECUTE-ROM {frames} 0 DO RUN-FRAME DRAIN LOOP ; EXECUTE-ROM
S" {ppm}" DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM
S" {state}" W/O BIN CREATE-FILE THROW CONSTANT ROM-FD
RAM 8192 ROM-FD WRITE-FILE THROW VRAM 32768 CELLS ROM-FD WRITE-FILE THROW
SATB 256 CELLS ROM-FD WRITE-FILE THROW PIXELS MAX-W MAX-H * CELLS ROM-FD WRITE-FILE THROW
FRAME-RGB MAX-W MAX-H * 4 * ROM-FD WRITE-FILE THROW ROM-FD CLOSE-FILE THROW
: OBS ." OBS " FRAME# @ . MASTER-CLOCK @ . CYCLES @ . PC @ . A @ . X @ . Y @ . SP @ . P @ .
SAMPLE-COUNT @ . 0 RAM + C@ . 3 RAM + C@ . 4 RAM + C@ .
9 REG@ . MWR-LATCH @ . 10 REG@ . 11 REG@ . DOT-DIVISOR . DEPTH . CR ; OBS BYE
''')
    process = subprocess.run([sigma, str(script)], cwd=source, capture_output=True, text=True, timeout=60)
    (folder/'stdout.txt').write_text(process.stdout+process.stderr)
    if process.returncode:
        raise RuntimeError(process.stdout+process.stderr)
    lines = process.stdout.splitlines()
    values = list(map(int, next(line for line in lines if line.startswith('OBS ')).split()[1:]))
    if len(values) != 19 or values[-1] != 0 or values[0] != frames:
        raise AssertionError(('observation state/stack', values))
    trace = {kind.lower(): [list(map(int, line.split()[1:])) for line in lines if line.startswith(kind+' ')]
             for kind in ['REGISTER', 'REQUEST', 'COMMIT']}
    return values, ppm.read_bytes(), state.read_bytes(), trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--source', type=Path, default=ROOT)
    parser.add_argument('--frames', type=int, default=5)
    parser.add_argument('--case', action='append', choices=CASES)
    parser.add_argument('--output', type=Path, default=ROOT/'build/sprite-fetch-rom')
    args = parser.parse_args()
    if args.frames < 5:
        parser.error('at least five frames are needed for initialization/SATB capture')
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    hashes = lambda root: {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root/'emu/pce').glob('*.fs'))}
    initial = hashes(args.source)
    for kind in ['control', 'trace']:
        dest = out/kind
        if dest.exists(): shutil.rmtree(dest)
        shutil.copytree(args.source/'emu/pce', dest/'emu/pce')
        if hashes(dest) != initial or hashes(args.source) != initial:
            raise RuntimeError('source changed while freezing')
    instrument(out/'trace')
    sigma = Path(shutil.which(args.sigma) or args.sigma).resolve()
    report = {'sigma_path': str(sigma), 'sigma_sha256': hashlib.sha256(sigma.read_bytes()).hexdigest(),
              'generator_sha256': hashlib.sha256((ROOT/'tools/sprite_fetch_demo.py').read_bytes()).hexdigest(),
              'test_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'source_sha256': initial, 'instrumented_sha256': hashes(out/'trace'),
              'scope': 'original ROM generation/CPU execution and evaluation-limit observation; no standard timed sprite-fetch integration or hardware comparison',
              'window_model': '2123 candidate: F=H+W*d, end=1365+H-16*d; not adopted timing',
              'engine': 'forced scalar (FRAME-ENGINE=1) for exact trace clock reconstruction', 'cases': []}
    for name in args.case or CASES:
        config = CASES[name]
        rom = out/(name+'.pce'); rom.write_bytes(make_sprite_fetch_demo(name))
        before = run(out/'control', out/(name+'-control'), rom, args.frames, args.sigma, False)
        after = run(out/'trace', out/(name+'-trace'), rom, args.frames, args.sigma, True)
        if before[:3] != after[:3]:
            raise AssertionError(name+': instrumentation changed state/pixels')
        values, ppm, state, traces = after
        magic, size, maximum, pixels = ppm.split(b'\n', 3)
        if (magic, size, maximum) != (b'P6', f"{config['width']} 32".encode(), b'255') or pixels != expected(config):
            raise AssertionError(name+': current static-render image differs from independent fixture')
        if values[10] != (2 if config['count'] == 17 else 0) or values[11] < 2 or values[12] != 0xA5:
            raise AssertionError((name, 'evaluation status/CPU marker', values))
        if values[13:18] != [config['sm']*4, config['sm']*4, 0x0202,
                             0x0300 | (config['width']//8-1), config['divisor']]:
            raise AssertionError((name, 'mode registers', values))
        if not traces['request'] or len(traces['commit']) != len(traces['request']):
            raise AssertionError(name+': request/commit trace missing')
        for request, commit in zip(traces['request'], traces['commit']):
            if commit[1] < request[1] or commit[1] > commit[7] or commit[1] % 1365 != commit[2] or commit[5:7] != request[5:7]:
                raise AssertionError((name, 'actual write edge', request, commit))
        divisor, width = config['divisor'], config['width']
        budget = 1365-(width+16)*divisor
        capacity = min(16, budget//(divisor*[4, 4, 8, 16][config['sm']]))
        report['cases'].append({'name': name, 'conditions': {**config, 'hsr': 0x0202,
              'hdr': 0x0300 | (width//8-1), 'cr': 0x4A, 'hde_encoded': 3},
              'rom_sha256': hashlib.sha256(rom.read_bytes()).hexdigest(),
              'image_sha256': hashlib.sha256(pixels).hexdigest(), 'pixels': width*32,
              'evaluation_overflow_bit': values[10], 'candidate_window_master_ticks': budget,
              'candidate_complete_parts': capacity, 'selected_parts': min(config['count'], 16),
              'short_window_candidate': capacity < min(config['count'], 16),
              'short_fetch_implemented': False, 'observations': values, 'trace': traces})
        print(name, 'pixels/status/CPU edges verified; candidate capacity', capacity, flush=True)
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(len(report['cases']), 'ROM observations passed; fetch shortage remains a model-adoption input')


if __name__ == '__main__':
    main()
