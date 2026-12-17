"""Group saved baseline/native VM samples by their innermost source locations."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--input', required=True, type=Path, help='directory with steady-baseline and steady-native runs')
parser.add_argument('--output', required=True, type=Path, help='new directory for summary and sanitized run reports')
args = parser.parse_args()
base, output = args.input.resolve(), args.output.resolve()
output.mkdir(parents=True, exist_ok=False)
summary = {'method': 'mutually exclusive groups of innermost PDB source locations; sample counts, not exact CPU time fractions',
           'limits': 'diagnostic builds only; runHot is mixed opcode work and is not pure dispatch overhead; '
                     'group costs cannot all be removed, and sampling fractions do not establish achievable speedups',
           'builds': {}}

def normalize(file):
    file = file.replace('\\', '/')
    if '/source-python/' in file:
        return file.split('/source-python/', 1)[1]
    if '/lib/' in file:
        return '<zig-lib>/'+file.split('/lib/', 1)[1]
    return Path(file).name

def group(function, file):
    if file in ('src/core/fast_loop.zig', 'src/forth.zig') and function in ('push', 'pop'):
        return 'stack_push_pop'
    if file == 'src/core/fast_loop.zig':
        if function in ('enterColon', 'leaveColon', 'copyFrame', 'eligible', 'codeAddress', 'codeIndex'):
            return 'colon_boundaries_and_code_ranges'
        if function == 'next':
            return 'next_opcode_kind'
        if function == 'runHot':
            return 'runHot_mixed_opcode_work'
    if file == 'src/core/address_registry.zig' or (file == 'src/forth.zig' and function in ('memoryAddress', 'readCell', 'writeCell')) or (file == '<zig-lib>/std/mem.zig' and function in ('readInt', 'writeInt')) or (file == 'src/core/fast_loop.zig' and function in ('readCell', 'writeCell')):
        return 'memory_access_and_address_registry'
    return 'other'

for name in ('baseline', 'native'):
    folder = base/('steady-'+name)
    report = json.loads((folder/'report.json').read_text())
    assert report['status'] == 'complete' and len(report['runs']) == 3
    aggregate, per_run, counts, locations = Counter(), [], [], Counter()
    cpu_ratios = []
    for index, run in enumerate(report['runs']):
        with (folder/f'run-{index+1}/samples.csv').open(newline='', encoding='utf-8-sig') as f:
            rows = list(csv.DictReader(f))
        addresses = Counter(r['rva_or_ip'] for r in rows if r['module'] == 'sigma')
        entries = [json.loads(line) for line in (folder/f'run-{index+1}/symbols.jsonl').read_text().splitlines()]
        assert len(entries) == len(addresses)
        parts = Counter()
        for address, entry in zip(addresses, entries):
            assert int(address, 16) == int(entry['Address'], 16)
            leaf = entry['Symbol'][0]
            f, p, line = leaf['FunctionName'], normalize(leaf['FileName']), leaf['Line']
            parts[group(f, p)] += addresses[address]
            locations[(f, p, line)] += addresses[address]
        parts['outside_sigma'] += len(rows)-sum(addresses.values())
        assert sum(parts.values()) == len(rows) == run['samples'] == run['resolved_samples']
        assert run['terminal_state'] == report['reference_terminal_state']
        counts.append(len(rows))
        per_run.append({key: value/len(rows)*100 for key, value in parts.items()})
        aggregate.update(parts)
        terms = dict(t.split('=', 1) for t in run['summary'].split())
        assert terms['failures'] == '0' and terms['ready'] == terms['done'] == '1'
        cpu_ratios.append(float(terms['interval_process_cpu_seconds'])/float(terms['interval_seconds']))
    groups = {}
    for key, n in aggregate.items():
        values = [p.get(key, 0) for p in per_run]
        groups[key] = {'samples': n, 'pooled_percent': n/sum(counts)*100,
                       'minimum_run_percent': min(values), 'maximum_run_percent': max(values)}
    summary['builds'][name] = {'total_samples': sum(counts), 'samples_per_run': counts,
        'minimum_process_cpu_wall_ratio': min(cpu_ratios), 'maximum_process_cpu_wall_ratio': max(cpu_ratios),
        'groups': groups,
        'top_locations': [{'function': f, 'file': p, 'line': line, 'samples': n, 'pooled_percent': n/sum(counts)*100}
                          for (f, p, line), n in locations.most_common(30)]}
    (output/f'windows-sigma-vm-{name}.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(name, counts, {k: round(v['pooled_percent'], 2) for k, v in groups.items()}, 'cpu/wall', cpu_ratios)
(output/'windows-sigma-vm-summary.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
