#!/usr/bin/env python3
"""Exercise a local freem pong HuCard; third-party data and downloads are optional."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
ROM_SHA256 = 'ee6d33951770a79eb042e7039e11cadf1bff5c0f1a2b58403a466baea65b89d3'
# Verified against ca65 -g/ld65 -Ln for upstream e7236e0; debug info does not change ROM bytes.
RAM_FIELDS = {'player1_y': 0x31, 'player2_y': 0x32, 'ball_status': 0x33,
              'ball_x': 0x34, 'ball_y': 0x35, 'ball_x_hi': 0x36, 'ball_y_hi': 0x37,
              'ball_dir': 0x38, 'run_timers': 0x3e, 'timer1': 0x3f,
              'in_game': 0x43d, 'paused': 0x43e, 'score_p1': 0x440,
              'score_p2': 0x441, 'serve': 0x442}
# Absolute frame deadlines; input remains held until the next checkpoint.
SEQUENCE = [('boot', 120, 0), ('down', 135, 64), ('down-release', 138, 0),
            ('up', 153, 16), ('up-release', 156, 0), ('run-press', 158, 8),
            ('run-release', 161, 0), ('run-observe', 166, 0),
            ('run-again', 168, 8), ('run-again-release', 171, 0), ('continued', 600, 0)]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ensure(flag, message):
    if not flag:
        raise AssertionError(message)


def make_script(folder, reset_repeat=1, single_player_stub=False, hv=0):
    lines = ['TRUE CONSTANT NO-PLAY-START INCLUDE emu/pce/play.fs ALSO PCE DEFINITIONS',
             ': FRAMES 0 ?DO RUN-FRAME 0 PCM-SIZE ! LOOP ;',
             ': DRAIN 0 PCM-SIZE ! ;',
             ': SAVE { source size addr len -- } addr len W/O BIN CREATE-FILE THROW { fd }',
             ' source size fd WRITE-FILE { error } fd CLOSE-FILE { close-error } error THROW close-error THROW ;',
             'CREATE SNAP-SAT 24 ALLOT',
             ': SAT-SNAPSHOT 12 0 DO SATB I CELLS + @ SNAP-SAT I 2 * + LE16! LOOP ;',
             ': PICTURE DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM ;']
    if single_player_stub:
        # Diagnostic only: this fixed ROM uses X=0..4 while reading each pad.
        # This is not a multitap implementation and does not change ROM/core.
        lines += [': SINGLE-PLAYER-IO@ ( port -- value )',
                  ' DUP 4096 = IF DROP SYNC-CPU X @ 0= IF PAD@ ELSE 63 THEN',
                  ' ELSE MACHINE-IO@ THEN ;']
    lines.append('NEXT-ARG LOAD-ROM')
    for reset_index in range(reset_repeat):
        target = folder if reset_index == 0 else folder / ('reset-'+str(reset_index))
        lines += [f"RESET {hv} HV-ENABLED ! ' DRAIN IS PCM-FULL"]
        if single_player_stub:
            lines.append("' SINGLE-PLAYER-IO@ IS IO@")
        previous = 0
        for name, frame, buttons in SEQUENCE:
            prefix = target / name
            lines.extend([f'{buttons} BUTTONS ! {frame - previous} FRAMES',
                          f'S" {prefix}.ppm" PICTURE',
                          f'RAM 8192 S" {prefix}.ram" SAVE',
                          f'SAT-SNAPSHOT SNAP-SAT 24 S" {prefix}.sat" SAVE',
                          f'." SNAP {reset_index} {name} " FRAME# @ . MASTER-CLOCK @ . CYCLES @ . SAMPLE-COUNT @ . PC @ . CR'])
            previous = frame
    lines.extend([':NONAME DEPTH IF -4799 THROW THEN ; EXECUTE', 'BYE'])
    return '\n'.join(lines) + '\n'


def read_capture(folder, name, frame, state):
    prefix = folder / name
    magic, size, maximum, pixels = prefix.with_suffix('.ppm').read_bytes().split(b'\n', 3)
    width, height = map(int, size.split())
    ensure((magic, maximum) == (b'P6', b'255') and len(pixels) == width * height * 3,
           f'{name}: invalid PPM')
    ensure((width, height) == (256, 240), f'{name}: unexpected screen size')
    ram = prefix.with_suffix('.ram').read_bytes(); sat = prefix.with_suffix('.sat').read_bytes()
    ensure(len(ram) == 8192 and len(sat) == 24, f'{name}: incomplete state capture')
    values = {key: ram[offset] for key, offset in RAM_FIELDS.items()}
    values['pads'] = list(ram[0x1f:0x24]); values['triggers'] = list(ram[0x24:0x29])
    sprites = []
    for offset in range(0, 24, 8):
        words = [int.from_bytes(sat[offset + i:offset + i + 2], 'little') for i in range(0, 8, 2)]
        sprites.append({'y': words[0], 'x': words[1], 'pattern': words[2], 'attributes': words[3]})
    ensure(state[0] == frame, f'{name}: missed frame deadline')
    ensure(values['in_game'] == 1, f'{name}: not in game loop')
    ensure(109 <= values['player1_y'] <= 240, f'{name}: invalid paddle position')
    # SATB upload and auto-DMA lag the current game update; do not assert a hardware timing model.
    for i in (1, 2):
        ensure(109 <= sprites[i]['y'] <= 240, f'{name}: invalid SATB paddle position')
    if name not in ('down', 'up'):
        ensure(sprites[1]['y'] == values['player1_y'], f'{name}: stable SATB/1P RAM mismatch')
        ensure(sprites[2]['y'] == values['player2_y'], f'{name}: stable SATB/2P RAM mismatch')
    colors = len(set(zip(*[iter(pixels)] * 3)))
    ensure(colors >= 3, f'{name}: blank/incomplete screen')
    return {'name': name, 'frame': frame, 'master_clock': state[1], 'cpu_cycles': state[2],
            'sample_frames': state[3], 'pc': state[4], 'image_sha256': sha(pixels),
            'ram_sha256': sha(ram), 'sat_sha256': sha(sat), 'colors': colors,
            'game': values, 'sprites': sprites}


def exercise(sigma, emu_root, folder, rom, reset_repeat=1, single_player_stub=False, hv=0):
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(1, reset_repeat):
        (folder / ('reset-'+str(i))).mkdir(parents=True, exist_ok=True)
    script = folder / 'scenario.fs'; script.write_text(make_script(folder, reset_repeat, single_player_stub, hv))
    started = time.monotonic()
    result = subprocess.run([sigma, str(script), str(rom)], cwd=emu_root,
                            capture_output=True, text=True, timeout=180)
    (folder / 'stdout.txt').write_text(result.stdout)
    (folder / 'stderr.txt').write_text(result.stderr)
    ensure(result.returncode == 0, f'Sigma failed: {result.stdout}\n{result.stderr}')
    states = {}
    for line in result.stdout.splitlines():
        if line.startswith('SNAP '):
            fields = line.split(); states[(int(fields[1]),fields[2])] = list(map(int, fields[3:]))
    reset_runs = []
    for reset_index in range(reset_repeat):
        target = folder if reset_index == 0 else folder / ('reset-'+str(reset_index))
        captures = [read_capture(target, name, frame, states[(reset_index,name)]) for name, frame, _ in SEQUENCE]
        item = validate_captures(captures, single_player_stub)
        item['reset_index'] = reset_index
        item['matches_first_reset'] = not reset_runs or captures == reset_runs[0]['captures']
        ensure(item['matches_first_reset'], 'same-process RESET is not reproducible')
        reset_runs.append(item)
    return {'elapsed_seconds': time.monotonic() - started, **reset_runs[0], 'reset_runs': reset_runs}


def validate_captures(captures, single_player_stub=False):
    indexed = {c['name']: c for c in captures}
    ensure(indexed['down']['game']['player1_y'] > indexed['boot']['game']['player1_y'], 'down does not move paddle')
    ensure(indexed['up']['game']['player1_y'] < indexed['down']['game']['player1_y'], 'up does not move paddle')
    ensure(indexed['down']['image_sha256'] != indexed['boot']['image_sha256'], 'down does not change screen')
    ensure(indexed['up']['image_sha256'] != indexed['down']['image_sha256'], 'up does not change screen')
    ensure(indexed['continued']['master_clock'] > indexed['boot']['master_clock'], 'core clock stopped')
    motion = {(c['game']['ball_x'], c['game']['ball_x_hi'], c['game']['ball_y'], c['game']['ball_y_hi']) for c in captures}
    ensure(len(motion) > 2, 'ball/game loop did not advance')
    paused = {name: indexed[name]['game']['paused'] for name in
              ('run-press', 'run-release', 'run-observe', 'run-again', 'run-again-release')}
    verified = paused['run-observe'] == 1 and paused['run-again-release'] == 0
    if single_player_stub:
        ensure(verified, 'single-player software stub did not pause/unpause')
        for field in ('ball_x', 'ball_x_hi', 'ball_y', 'ball_y_hi'):
            ensure(indexed['run-release']['game'][field] == indexed['run-observe']['game'][field],
                   'ball moved while software-stub pause was held')
    return {'captures': captures, 'run_pause_observations': paused, 'pause_verified': verified}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', type=Path, help='local unmodified 32 KiB PCE release build of freem pong')
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--emu-root', type=Path, default=ROOT)
    parser.add_argument('--compare-root', type=Path, help='optional second emulator checkout/root')
    parser.add_argument('--repeat', type=int, default=2)
    parser.add_argument('--reset-repeat', type=int, default=1, help='same-process RESET passes per cold process')
    parser.add_argument('--hv', type=int, choices=(0, 1), default=0)
    parser.add_argument('--single-player-stub', action='store_true', help='diagnostic ROM-specific X-index input stub; not multitap support')
    parser.add_argument('--output', type=Path, default=ROOT / 'build/homebrew')
    args = parser.parse_args()
    if not args.rom.is_file():
        parser.error('local ROM file does not exist; no automatic download is performed')
    if args.repeat < 1 or args.reset_repeat < 1:
        parser.error('--repeat and --reset-repeat must be positive')
    if sha(args.rom.read_bytes()) != ROM_SHA256:
        parser.error('ROM does not match the documented freem pong build; RAM assertions would be invalid')
    rom = args.rom.resolve(); output = args.output.resolve()
    if '"' in str(output):
        parser.error('output path must not contain a double quote')
    report = {'rom_sha256': ROM_SHA256, 'scenario': SEQUENCE,
              'reset_repeat': args.reset_repeat, 'single_player_software_stub': args.single_player_stub,
              'hv_enabled': args.hv,
              'limits': 'digital observations, no hardware comparison; one pad; upstream sound unimplemented',
              'runs': []}
    roots = [(args.emu_root.resolve(), f'run-{i}') for i in range(args.repeat)]
    if args.compare_root:
        roots.append((args.compare_root.resolve(), 'comparison'))
    source_sets = {}
    for root, _ in roots:
        if root not in source_sets:
            source_sets[root] = {str(p.relative_to(root)): p.read_bytes()
                                 for p in sorted((root / 'emu/pce').glob('*.fs'))}
    reference = None
    for root, name in roots:
        # Freeze the exact sources before launching, even if another agent edits the checkout.
        snapshot = output / name / 'emulator'
        frozen = {}
        for relative, data in source_sets[root].items():
            target = snapshot / relative; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(data)
            frozen[relative] = sha(data)
        ensure('emu/pce/play.fs' in frozen, 'emulator root is missing emu/pce/play.fs')
        print(f'{name}: starting 600-frame scenario against {root}', flush=True)
        item = exercise(args.sigma, snapshot, output / name, rom, args.reset_repeat, args.single_player_stub, args.hv)
        item['emulator_sources'] = frozen
        item['name'] = name
        if reference is None:
            reference = item['captures']
        item['matches_first_run'] = item['captures'] == reference
        if name != 'comparison':
            ensure(item['matches_first_run'], 'same scenario is not reproducible')
        report['runs'].append(item)
        print(f'{name}: finished in {item["elapsed_seconds"]:.2f}s; matches_first_run={item["matches_first_run"]}; pause_verified={item["pause_verified"]}', flush=True)
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'report.json'; path.write_text(json.dumps(report, indent=2) + '\n')
    print(path)


if __name__ == '__main__':
    main()
