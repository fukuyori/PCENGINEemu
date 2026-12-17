#!/usr/bin/env python3
"""Sample an isolated symbol-bearing Sigma and compare terminal state with a reference."""
import argparse
from bisect import bisect_right
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess

import benchmark
from coff_function_map import function_map

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def executable_sections(path):
    data = path.read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    if data[pe:pe+4] != b'PE\0\0' or struct.unpack_from('<H', data, pe+4)[0] != 0x8664:
        raise RuntimeError('expected x64 PE: '+str(path))
    count = struct.unpack_from('<H', data, pe+6)[0]
    optional = struct.unpack_from('<H', data, pe+20)[0]
    result = []
    for index in range(count):
        off = pe+24+optional+index*40
        virtual_size, rva, raw_size, raw = struct.unpack_from('<IIII', data, off+8)
        flags = struct.unpack_from('<I', data, off+36)[0]
        if flags & 0x20000000:
            result.append({'name': data[off:off+8].rstrip(b'\0').decode('ascii'), 'rva': rva,
                           'virtual_size': virtual_size, 'raw_size': raw_size,
                           'sha256': hashlib.sha256(data[raw:raw+raw_size]).hexdigest()})
    if not result:
        raise RuntimeError('no executable sections')
    return result


def terminal(stdout):
    values = list(map(int, next(line for line in stdout.splitlines() if line.startswith('BENCH ')).split()[1:]))
    if len(values) != 12 or values[-1] != 0:
        raise RuntimeError('invalid terminal state/stack')
    return values[1:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', required=True, type=Path)
    parser.add_argument('--symbols-exe', required=True, type=Path)
    parser.add_argument('--coff-object', type=Path, help='match function sections from this object instead of using a PDB')
    parser.add_argument('--source', required=True, type=Path, help='fixed PCE source containing build/input.pce')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--warmup', default=120, type=int)
    parser.add_argument('--frames', default=600, type=int)
    parser.add_argument('--runs', default=3, type=int)
    args = parser.parse_args()
    if min(args.warmup, args.frames, args.runs) < 1:
        parser.error('warmup, frames and runs must be positive')
    reference, symbols, source, out = (p.resolve() for p in (args.reference, args.symbols_exe, args.source, args.output))
    manifest = json.loads((ROOT/'docs/task-optimization-baseline.json').read_text(encoding='utf-8-sig'))
    if sha(reference) != manifest['reference_sigma']['sha256'] or sha(source/'build/input.pce') != manifest['rom_payload']['sha256']:
        raise RuntimeError('reference binary or ROM differs')
    for item in manifest['source_files']:
        if sha(source/item['path']) != item['sha256']:
            raise RuntimeError('PCE source changed: '+item['path'])
    out.mkdir(parents=True, exist_ok=False)
    benchmark.ROOT = source
    text = benchmark.script('full', (source/'build/input.pce').as_posix(), args.frames)
    text = benchmark.replace_once(text, ': MEASURE\n',
        f': WARM {args.warmup} 0 DO RUN-FRAME DRAIN LOOP ; WARM\n'
        '.\" SAMPLE-READY\" CR STDOUT FLUSH-FILE THROW\n: MEASURE\n')
    text = benchmark.replace_once(text, 'CR BYE', 'CR .\" SAMPLE-DONE\" CR STDOUT FLUSH-FILE THROW BYE')
    driver = out/'driver.fs'
    driver.write_text(text, encoding='utf-8')
    report = {'status': 'running', 'reference_sha256': sha(reference), 'symbols_exe_sha256': sha(symbols),
              'rom_sha256': sha(source/'build/input.pce'), 'pce_source_files': manifest['source_files'],
              'driver_sha256': sha(driver), 'warmup': args.warmup, 'frames': args.frames,
              'tools': {p.name: sha(p) for p in (Path(__file__), ROOT/'tools/windows_ip_sample.ps1')},
              'executable_sections': {'reference': executable_sections(reference), 'symbols': executable_sections(symbols)},
              'method': 'high-resolution timer with jittered 1-4ms SuspendThread/GetThreadContext/ResumeThread on own main thread; '
                        'only between stdout ready/done markers; separate normal reference control',
              'limits': 'wall-time instruction-pointer sampling, not ETW CPU-weighted stacks; suspension and scheduling '
                        'bias remain. Symbol-build results do not automatically apply to the fixed binary. '
                        'Not a speed benchmark or a whole-state/PCM/image equivalence test.', 'runs': []}
    report['executable_sections_identical'] = report['executable_sections']['reference'] == report['executable_sections']['symbols']
    mapped = None
    if args.coff_object:
        mapped = function_map(symbols, args.coff_object.resolve())
        report['coff_object_sha256'] = sha(args.coff_object)
        report['function_map_method'] = mapped['method']
        report['function_map_limits'] = mapped['limits']
        report['mapped_functions'] = len(mapped['functions'])
        report['function_map_rejected'] = mapped['rejected']
        report['tools']['coff_function_map.py'] = sha(ROOT/'tools/coff_function_map.py')
        (out/'function-map.json').write_text(json.dumps(mapped, indent=2)+'\n', encoding='utf-8')

    def save():
        (out/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

    save()
    try:
        control = subprocess.run([str(reference), str(driver)], cwd=source, capture_output=True, text=True, timeout=180)
        (out/'reference.stdout').write_text(control.stdout, encoding='utf-8')
        (out/'reference.stderr').write_text(control.stderr, encoding='utf-8')
        if control.returncode:
            raise RuntimeError('reference control failed')
        report['reference_terminal_state'] = terminal(control.stdout)
        if report['reference_terminal_state'][0] != args.warmup+args.frames:
            raise RuntimeError('wrong reference frame count')
        save()
        symbolizer = shutil.which('llvm-symbolizer')
        shell = shutil.which('pwsh')
        if not shell or (not mapped and not symbolizer):
            raise RuntimeError('pwsh and, for PDB mode, llvm-symbolizer are required')
        for index in range(args.runs):
            target = out/f'run-{index+1}'
            run = subprocess.run([shell, '-NoProfile', '-File', str(ROOT/'tools/windows_ip_sample.ps1'),
                '-Sigma', str(symbols), '-Driver', str(driver), '-WorkingDirectory', str(source),
                '-OutputDirectory', str(target)], capture_output=True, text=True, encoding='utf-8', timeout=210)
            (out/f'sampler-{index+1}.stdout').write_text(run.stdout, encoding='utf-8')
            (out/f'sampler-{index+1}.stderr').write_text(run.stderr, encoding='utf-8')
            if run.returncode:
                raise RuntimeError('sampler failed; see logs')
            state = terminal((target/'stdout.txt').read_text(encoding='utf-8-sig'))
            if state != report['reference_terminal_state']:
                raise RuntimeError('sampled VM terminal differs from reference')
            with (target/'samples.csv').open(encoding='utf-8-sig', newline='') as f:
                rows = list(csv.DictReader(f))
            addresses = Counter(r['rva_or_ip'] for r in rows if r['module'] == 'sigma')
            if mapped:
                functions = mapped['functions']
                starts = [f['rva'] for f in functions]
                entries = []
                for address in addresses:
                    value = int(address, 16)
                    pos = bisect_right(starts, value)-1
                    item = functions[pos] if pos >= 0 and value < functions[pos]['rva']+functions[pos]['size'] else None
                    entries.append({'Address': address, 'Symbol': [{'FunctionName': item['function'], 'FileName': '', 'Line': 0}] if item else []})
                (target/'symbols.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in entries), encoding='utf-8')
            else:
                decoded = subprocess.run([symbolizer, '--obj='+str(symbols), '--relative-address', '--output-style=JSON'],
                    input='\n'.join(addresses)+'\n', capture_output=True, text=True, timeout=90, check=True)
                (target/'symbols.jsonl').write_text(decoded.stdout, encoding='utf-8')
                entries = [json.loads(line) for line in decoded.stdout.splitlines() if line.strip()]
            if len(entries) != len(addresses):
                raise RuntimeError('symbolizer result count differs')
            functions, locations = Counter(), Counter()
            resolved = 0
            for address, entry in zip(addresses, entries):
                chain = entry.get('Symbol', [])
                leaf = chain[0] if chain else {}
                function, file = leaf.get('FunctionName', '??'), leaf.get('FileName', '')
                if function and function != '??':
                    resolved += addresses[address]
                # Retain full unmodified paths and inline chains only in build logs.
                normalized = file.replace('\\', '/')
                if '/source-python/' in normalized:
                    normalized = normalized.split('/source-python/', 1)[1]
                elif '/lib/' in normalized:
                    normalized = '<zig-lib>/'+normalized.split('/lib/', 1)[1]
                else:
                    normalized = Path(normalized).name
                functions[function] += addresses[address]
                locations[(function, normalized, leaf.get('Line', 0))] += addresses[address]
            item = {'terminal_state': state, 'samples': len(rows), 'sigma_samples': sum(addresses.values()),
                    'resolved_samples': resolved, 'summary': (target/'summary.txt').read_text().strip(),
                    'top_functions': [{'function': f, 'samples': n} for f, n in functions.most_common(40)],
                    'top_locations': [{'function': f, 'file': p, 'line': line, 'samples': n}
                                      for (f, p, line), n in locations.most_common(60)]}
            report['runs'].append(item)
            save()
            print(f'run {index+1}: {len(rows)} samples, {resolved} resolved, terminal match', flush=True)
        if sha(reference) != report['reference_sha256'] or sha(symbols) != report['symbols_exe_sha256']:
            raise RuntimeError('binary changed during measurement')
        for item in manifest['source_files']:
            if sha(source/item['path']) != item['sha256']:
                raise RuntimeError('PCE source changed during measurement')
        report['status'] = 'complete'
        save()
    except Exception as error:
        report['status'], report['error'] = 'failed', str(error)
        save()
        raise
    print(out/'report.json')


if __name__ == '__main__':
    main()
