#!/usr/bin/env python3
"""Compare explicit sprite-fetch private state and read traces across chunking."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FETCH_SHA = 'b787e20f25a8cea6f1f8a9a9ffc9342bf4f6540032ee035f2370ac88645541a7'
FIELDS = ['SF-CLOCK', 'SF-RUNNING', 'SF-NEXT-EDGE', 'SF-READ-CLOCK',
          'SF-PART', 'SF-PLANE', 'SF-DONE', 'SF-READS', 'SF-LAST-OWNED',
          'SF-BANK', 'SF-REVISION', 'SF-DIVISOR', 'SF-SM', 'SF-START-TIME',
          'SF-END-TIME', 'VRAM-OPEN', 'SC-DISPLAY-BANK', 'SD-GENERATION',
          'SFC-SUM', 'SFC-COUNT']
ARRAYS = [('SC-HEADERS', 22), ('SC-ENTRIES', 384), ('SC-WORDS', 128),
          ('SC-MASKS', 32), ('SC-REVISIONS', 2), ('SFC-TRACE', 192)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cases():
    output = []
    for sm in range(4):
        for pair in range(2):
            for divisor in (2, 3, 4):
                for count in (0, 1, 2, 16):
                    cost = (4, 4, 8, 16)[sm] * divisor
                    first = (1, 2, 2, 4)[sm] * divisor
                    for start in (0, 1, 1359, 1365, 2729):
                        for budget in sorted({0, max(0, count*cost-1), count*cost, count*cost+1}):
                            end = start + budget
                            checkpoints = sorted({0, start, min(end, start+first-1),
                                                  min(end, start+first),
                                                  min(end, start+cost), end, end+1})
                            output.append((sm, pair, divisor, count, start, end, checkpoints))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--output', type=Path, default=ROOT/'build/sprite-fetch-chunks')
    args = parser.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    source = out/'source'
    if source.exists():
        shutil.rmtree(source)
    hashes = {p.name: digest(p) for p in sorted((ROOT/'emu/pce').glob('*.fs'))}
    if hashes['sprite-fetch.fs'] != FETCH_SHA:
        raise RuntimeError('explicit fetch revision changed; review the expected contract')
    shutil.copytree(ROOT/'emu/pce', source/'emu/pce')
    if hashes != {p.name: digest(p) for p in sorted((source/'emu/pce').glob('*.fs'))}:
        raise RuntimeError('source changed during freeze')
    (source/'tests').mkdir()
    shutil.copyfile(ROOT/'tests/sprite-fetch.fs', source/'tests/sprite-fetch.fs')
    video = source/'emu/pce/video.fs'; text = video.read_text()
    marker = next(line for line in text.splitlines() if line.startswith(': VR@ '))
    if text.count(marker) != 1:
        raise RuntimeError('VRAM read marker not unique')
    replacement = marker.replace(': VR@ ', ': SFC-RAW@ ', 1) + '''
VARIABLE SFC-ON VARIABLE SFC-COUNT
CREATE SFC-TRACE 192 CELLS ALLOT
DEFER SFC-READ-TIME : SFC-NO-TIME 0 ; ' SFC-NO-TIME IS SFC-READ-TIME
: SFC-NOTE { address value -- value }
 SFC-ON @ IF
  SFC-COUNT @ 64 >= IF -4798 THROW THEN
  SFC-TRACE SFC-COUNT @ 3 * CELLS + { entry }
  address entry ! value entry CELL+ ! SFC-READ-TIME entry 2 CELLS + !
  1 SFC-COUNT +!
 THEN value ;
: VR@ DUP SFC-RAW@ SFC-NOTE ;'''
    video.write_text(text.replace(marker, replacement))
    common = '''INCLUDE emu/pce/pce.fs
ALSO PCE DEFINITIONS
VARIABLE CHECKS
: EQ = 0= IF -4995 THROW THEN 1 CHECKS +! ;
INCLUDE tests/sprite-fetch.fs
: SFC-TIME SF-READ-CLOCK @ ; ' SFC-TIME IS SFC-READ-TIME
VARIABLE SFC-OUT VARIABLE SFC-SUM VARIABLE SFC-MODE VARIABLE SFC-SEED
CREATE SFC-CELL-BUFFER 1 CELLS ALLOT
: SFC-CELL SFC-CELL-BUFFER ! SFC-CELL-BUFFER 1 CELLS SFC-OUT @ WRITE-FILE THROW ;
: SFC-ADVANCE { target -- }
 BEGIN SF-CLOCK @ target < WHILE
  SFC-MODE @ CASE
   0 OF 1 ENDOF
   1 OF 7 ENDOF
   2 OF SFC-SEED @ 1664525 * 1013904223 + $FFFFFFFF AND DUP SFC-SEED ! 31 MOD 1+ ENDOF
  ENDCASE target SF-CLOCK @ - MIN SF-ADVANCE
  SF-LAST-READS @ SFC-SUM +!
 REPEAT SFC-SUM @ SF-READS @ EQ ;
: SFC-SNAPSHOT
'''
    common += '\n'.join(name+' @ SFC-CELL' for name in FIELDS)
    common += '\nSF-DEADLINE SFC-CELL\n'
    common += '\n'.join(f'{name} {count} CELLS SFC-OUT @ WRITE-FILE THROW' for name, count in ARRAYS)
    common += ''' ;
: SFC-CHECKPOINT { target -- }
 target SFC-ADVANCE SFC-SNAPSHOT
 SF-READS @ { prior } 0 SF-ADVANCE
 SF-READS @ prior EQ SF-LAST-READS @ 0 EQ SF-LAST-OWNED @ 0 EQ
 SFC-SNAPSHOT ;
: SFC-BEGIN { sm pair count -- }
 0 SFC-ON ! sm pair count SFT-FIXTURE
 0 SFC-SUM ! 0 SFC-COUNT ! SFC-TRACE 192 CELLS ERASE
 12345 SFC-SEED ! -1 SFC-ON ! ;
'''
    all_cases = cases(); body = []
    snapshots = 0
    for number, (sm, pair, divisor, count, start, end, checkpoints) in enumerate(all_cases):
        bank = number % 2
        body += [f'{sm} {pair} {count} SFC-BEGIN', f'{bank} SC-CAPTURE',
                 f'{bank} {start} {end} {divisor} SF-START']
        first = start + (1, 2, 2, 4)[sm] * divisor
        for point in checkpoints:
            # Explicit input order: mutate plane0 one tick before its edge,
            # then mutate it again AFTER the checkpoint at that exact edge.
            if point == first-1:
                body += [f'{point} SFC-ADVANCE', '$A55A 0 VR!']
            body += [f'{point} SFC-CHECKPOINT']; snapshots += 2
            if point == first:
                body += ['$5AA5 0 VR!']
    # Representative same-bank cancellation and reset, with identical ordering.
    body += ['0 0 2 SFC-BEGIN 1 SC-CAPTURE 1 0 100 4 SF-START',
             '4 SFC-CHECKPOINT', '1 SC-CAPTURE', '100 SFC-CHECKPOINT',
             'VIDEO-RESET 0 SFC-SUM !', '100 SFC-CHECKPOINT']
    snapshots += 6
    body += ['0 SFC-ON ! SFC-OUT @ CLOSE-FILE THROW CHECKS @ . DEPTH . BYE']
    record_size = (len(FIELDS)+1+sum(count for _, count in ARRAYS))*8
    baseline = None
    reports = []
    for mode in range(3):
        output = out/f'mode-{mode}.bin'
        script = source/f'mode-{mode}.fs'
        script.write_text(common+f'\n{mode} SFC-MODE !\nS" {output}" W/O BIN CREATE-FILE THROW SFC-OUT !\n'+
                          '\n'.join(body)+'\n')
        run = subprocess.run([args.sigma, str(script)], cwd=source,
                             capture_output=True, text=True, timeout=120)
        (out/f'mode-{mode}.log').write_text(run.stdout+run.stderr)
        words = run.stdout.split()
        if run.returncode or len(words) != 2 or words[1] != '0':
            raise AssertionError(run.stdout+run.stderr)
        data = output.read_bytes()
        if len(data) != snapshots*record_size:
            raise AssertionError(('snapshot size', mode, len(data), snapshots*record_size))
        if baseline is None:
            baseline = data
        elif data != baseline:
            offset = next(i for i, (a, b) in enumerate(zip(data, baseline)) if a != b)
            raise AssertionError(f'mode {mode}: snapshot {offset//record_size}, byte {offset%record_size}')
        reports.append({'mode': mode, 'checks': int(words[0]), 'sha256': digest(output)})
    report = {'cases': len(all_cases)+1, 'snapshots': snapshots,
              'record_bytes': record_size, 'modes': reports, 'source_sha256': hashes,
              'fields': FIELDS+['SF-DEADLINE'], 'arrays_cells': ARRAYS,
              'trace': 'address/value/read-edge; zero tick checked after pre-zero ownership snapshot',
              'scope': 'explicit aligned model chunk equivalence, not hardware validation'}
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(report['cases'], 'cases,', snapshots, 'snapshots identical across 1-master/7-master/seeded chunks')


if __name__ == '__main__':
    main()
