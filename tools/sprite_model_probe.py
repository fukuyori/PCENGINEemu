#!/usr/bin/env python3
"""Observe existing ST0/ST1 models in frozen copies; diagnostics are not timings."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('event_batching', ROOT/'tests/event-batching.py')
eb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eb)
COUNTERS = ['MODEL-READS', 'MODEL-BEGIN', 'MODEL-BEGIN-OK', 'MODEL-WINDOW-REJECT',
            'MODEL-DMA-REJECT', 'MODEL-CANCEL', 'MODEL-RENDER', 'MODEL-CACHE', 'MODEL-PARTS']
ENGINE = ['FRAME-BATCH-ENTRIES', 'FRAME-SCALAR-ENTRIES', 'WAIT-BRA-BULKS', 'POLL-BULKS', 'SPIN-BULKS']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError('model instrumentation marker changed: '+old)
    return text.replace(old, new, 1)


def instrument(root):
    video = root/'emu/pce/video.fs'
    text = video.read_text()
    text = replace_once(text, ': VR@ ', 'VARIABLE MODEL-READS\n: VR@ 1 MODEL-READS +! ')
    video.write_text(text, encoding='utf-8')
    path = root/'emu/pce/sprite-timed.fs'
    text = path.read_text()
    text = ' '.join('VARIABLE '+name for name in COUNTERS[1:])+'\n'+text
    text = replace_once(text, ': ST-BEGIN { frame line bank -- flag }',
                        ': ST-BEGIN { frame line bank -- flag } 1 MODEL-BEGIN +!')
    text = replace_once(text, 'ST-WINDOW? 0= SAT-RUNNING @ VRAM-RUNNING @ OR OR IF FALSE EXIT THEN',
                        'ST-WINDOW? 0= IF 1 MODEL-WINDOW-REJECT +! FALSE EXIT THEN\n'
                        ' SAT-RUNNING @ VRAM-RUNNING @ OR IF 1 MODEL-DMA-REJECT +! FALSE EXIT THEN')
    text = replace_once(text, 'THEN TRUE ;\n: ST-ADVANCE', 'THEN 1 MODEL-BEGIN-OK +! TRUE ;\n: ST-ADVANCE')
    text = replace_once(text, ': ST-CANCEL\n ST-ACTIVE @ IF', ': ST-CANCEL\n ST-ACTIVE @ IF 1 MODEL-CANCEL +!')
    text = replace_once(text, ': ST-RENDER? { line -- flag }', ': ST-RENDER? { line -- flag } 1 MODEL-RENDER +!')
    text = replace_once(text, 'I SC-DRAW TRUE UNLOOP EXIT',
                        '1 MODEL-CACHE +! I SD-H-COUNT SC-H @ MODEL-PARTS +! I SC-DRAW TRUE UNLOOP EXIT')
    path.write_text(text, encoding='utf-8')


def visible_pixels(data, width, height):
    return b''.join(data[y*512*4:y*512*4+width*4] for y in range(height))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--frames', type=int, default=240)
    parser.add_argument('--manifest', type=Path, default=ROOT/'docs/task-optimization-baseline.json')
    args = parser.parse_args()
    if args.frames < 1:
        parser.error('frames must be positive')
    sigma, source, out = args.sigma.resolve(), args.source.resolve(), args.output.resolve()
    manifest = json.loads(args.manifest.read_text(encoding='utf-8-sig'))
    if sha(sigma.read_bytes()) != manifest['reference_sigma']['sha256']:
        raise RuntimeError('Sigma hash mismatch')
    for item in manifest['source_files']:
        if sha((source/item['path']).read_bytes()) != item['sha256']:
            raise RuntimeError('source hash mismatch: '+item['path'])
    rom_data = (source/'build/input.pce').read_bytes()
    if sha(rom_data) != manifest['rom_payload']['sha256']:
        raise RuntimeError('ROM hash mismatch')
    names = eb.scalars(source)
    if len(set(names+COUNTERS+ENGINE)) != len(names+COUNTERS+ENGINE):
        raise RuntimeError('duplicate observation fields')
    fields = names+COUNTERS+ENGINE
    arrays = [(name, size) for name, size in eb.ARRAYS if name != 'PCM-DATA']
    captures = sorted({frame for frame in (1, 60, 120, 121, 180, args.frames) if frame <= args.frames})
    out.mkdir(parents=True, exist_ok=False)
    report = {'status': 'running', 'frames': args.frames, 'captures': captures, 'fields': fields,
              'source_files': manifest['source_files'], 'sigma_sha256': manifest['reference_sigma']['sha256'],
              'rom_sha256': sha(rom_data), 'tool_sha256': sha(Path(__file__).read_bytes()),
              'method': 'instrumented ST0/ST1 observations; no wall-time comparison or hardware validation',
              'models': {}}
    rows = {}

    def save():
        (out/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

    save()
    try:
        for mode in (0, 1):
            folder = out/f'st{mode}'
            shutil.copytree(source/'emu', folder/'emu')
            rom = folder/'build/input.pce'
            rom.parent.mkdir(parents=True)
            rom.write_bytes(rom_data)
            instrument(folder)
            scalar_path, pcm_path = folder/'scalars.bin', folder/'sound.pcm'
            statements = '\n'.join(f' {name} @ MODEL-VALUES {i} CELLS + !' for i, name in enumerate(fields))
            image_code = '\n'.join(f' FRAME# @ {frame} = IF FRAME-RGB 512 256 * 4 * S" {(folder/f"frame-{frame}.rgb").as_posix()}" MODEL-FILE THEN'
                                   for frame in captures)
            array_code = '\n'.join(f' {name} {size} S" {(folder/(name+".bin")).as_posix()}" MODEL-FILE' for name, size in arrays)
            driver = folder/'observe.fs'
            driver.write_text(f'''INCLUDE emu/pce/pce.fs
ALSO PCE DEFINITIONS DECIMAL
VARIABLE MODEL-STATE-FD VARIABLE MODEL-PCM-FD
CREATE MODEL-VALUES {len(fields)} CELLS ALLOT
: MODEL-FILE {{ addr size name len -- }} name len W/O BIN CREATE-FILE THROW {{ fd }}
 addr size fd WRITE-FILE THROW fd CLOSE-FILE THROW ;
: MODEL-SCALARS
{statements}
 MODEL-VALUES {len(fields)} CELLS MODEL-STATE-FD @ WRITE-FILE THROW ;
: MODEL-DRAIN PCM-DATA PCM-SIZE @ MODEL-PCM-FD @ WRITE-FILE THROW 0 PCM-SIZE ! ;
S" {scalar_path.as_posix()}" W/O BIN CREATE-FILE THROW MODEL-STATE-FD !
S" {pcm_path.as_posix()}" W/O BIN CREATE-FILE THROW MODEL-PCM-FD !
S" {rom.as_posix()}" LOAD-ROM RESET {mode} ST-ENABLED ! ' MODEL-DRAIN IS PCM-FULL
: OBSERVE {args.frames} 0 DO RUN-FRAME MODEL-DRAIN MODEL-SCALARS
{image_code}
 LOOP
{array_code}
 ; OBSERVE
MODEL-STATE-FD @ CLOSE-FILE THROW MODEL-PCM-FD @ CLOSE-FILE THROW
." MODEL-COMPLETE " FRAME# @ . DEPTH . CR BYE
''', encoding='utf-8')
            run = subprocess.run([str(sigma), str(driver)], cwd=folder, capture_output=True, text=True, timeout=240)
            driver.with_suffix('.stdout').write_text(run.stdout, encoding='utf-8')
            driver.with_suffix('.stderr').write_text(run.stderr, encoding='utf-8')
            if run.returncode or f'MODEL-COMPLETE {args.frames} 0' not in run.stdout:
                raise RuntimeError(f'ST{mode} execution failed; see logs')
            raw = scalar_path.read_bytes()
            record_size = len(fields)*8
            if len(raw) != args.frames*record_size:
                raise RuntimeError('invalid observation record size')
            rows[mode] = [dict(zip(fields, struct.unpack('<'+'q'*len(fields), raw[i:i+record_size])))
                          for i in range(0, len(raw), record_size)]
            images = {}
            for frame in captures:
                row = rows[mode][frame-1]
                width, height = row['WIDTH'], row['HEIGHT']
                if not (1 <= width <= 512 and 1 <= height <= 256):
                    raise RuntimeError('invalid captured dimensions')
                data = visible_pixels((folder/f'frame-{frame}.rgb').read_bytes(), width, height)
                images[str(frame)] = {'width': width, 'height': height, 'sha256': sha(data)}
            pcm = pcm_path.read_bytes()
            report['models'][str(mode)] = {'last_state': rows[mode][-1], 'images': images,
                'pcm_bytes': len(pcm), 'pcm_sha256': sha(pcm),
                'arrays': {name: sha((folder/(name+'.bin')).read_bytes()) for name, _ in arrays}}
            save()
            print(f'ST{mode}: cache={rows[mode][-1]["MODEL-CACHE"]}, reads={rows[mode][-1]["MODEL-READS"]}', flush=True)
        differences = {}
        for name in fields:
            for i, (a, b) in enumerate(zip(rows[0], rows[1]), 1):
                if a[name] != b[name]:
                    differences[name] = {'first_frame': i, 'st0': a[name], 'st1': b[name]}
                    break
        report['scalar_differences'] = differences
        report['array_differences'] = [name for name, _ in arrays
            if report['models']['0']['arrays'][name] != report['models']['1']['arrays'][name]]
        report['image_differences'] = [frame for frame in map(str, captures)
            if report['models']['0']['images'][frame] != report['models']['1']['images'][frame]]
        a, b = (out/'st0/sound.pcm').read_bytes(), (out/'st1/sound.pcm').read_bytes()
        first = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)
        if first is None and len(a) != len(b):
            first = min(len(a), len(b))
        report['pcm_first_different_byte'] = first
        report['status'] = 'complete'
        if sha(sigma.read_bytes()) != manifest['reference_sigma']['sha256']:
            raise RuntimeError('Sigma changed during observation')
        save()
    except Exception as error:
        report['status'], report['error'] = 'failed', str(error)
        save()
        raise
    print(out/'report.json')


if __name__ == '__main__':
    main()
