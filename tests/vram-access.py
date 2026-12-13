#!/usr/bin/env python3
"""CPU VRAM issue, BUSY, consumer wait and readback in fast and slow modes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from vram_demo import make_vram_demo, MODES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--play', type=Path, default=Path('emu/pce/play.fs'))
    args = parser.parse_args()
    folder = ROOT / 'build' / 'vram-access'; folder.mkdir(parents=True, exist_ok=True)
    reports = []; failures = []
    for mode in MODES:
        rom = folder / (mode + '.pce'); ppm = folder / (mode + '.ppm')
        image, labels = make_vram_demo(mode, with_labels=True); rom.write_bytes(image)
        script = folder / (mode + '.fs')
        script.write_text('''TRUE CONSTANT NO-PLAY-START
S" ''' + str(args.play.resolve()) + '''" INCLUDED ALSO PCE DEFINITIONS
\\ Earlier revisions lack this statistic. A zero-only variable permits a
\\ diagnostic comparison without altering their ROM or device behavior.
[UNDEFINED] CPU-WAIT-TICKS [IF]
 TRUE CONSTANT VRAM-STATS-SHIM VARIABLE CPU-WAIT-TICKS
[ELSE] FALSE CONSTANT VRAM-STATS-SHIM [THEN]
: DRAIN 0 PCM-SIZE ! ;
: TRACE-IO! { val port -- }
 MASTER-CLOCK @ { before-master } CYCLES @ { before-cycles }
 CPU-WAIT-TICKS @ { before-wait }
 PC @ ''' + str(labels['issue-vwr-high'] + 2) + ''' = { issue }
 PC @ ''' + str(labels['consume-vwr-low'] + 2) + ''' = { consume }
 val port MACHINE-IO!
 issue consume OR IF
  issue IF ." ISSUE " ELSE ." CONSUME " THEN
  before-master . MASTER-CLOCK @ . before-cycles . CYCLES @ .
  before-wait . CPU-WAIT-TICKS @ . CR
 THEN ;
: TRACE-IO@ { port -- val }
 port MACHINE-IO@
 PC @ ''' + str(labels['busy-status'] + 3) + ''' = IF
  ." BUSY " MASTER-CLOCK @ . CYCLES @ . CPU-WAIT-TICKS @ . DUP 64 AND . CR THEN
 PC @ ''' + str(labels['idle-status'] + 3) + ''' = IF
  ." IDLE " MASTER-CLOCK @ . CYCLES @ . CPU-WAIT-TICKS @ . DUP 64 AND . CR THEN ;
NEXT-ARG LOAD-ROM RESET ' DRAIN IS PCM-FULL
' TRACE-IO! IS IO! ' TRACE-IO@ IS IO@
: RUN 5 0 DO RUN-FRAME DRAIN LOOP ; RUN
S" ''' + str(ppm) + '''" DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM
: RESULT ." RESULT " 6 0 DO RAM I + C@ . LOOP CR ; RESULT
." WORD " $4200 VR@ . CR
." SHIM " VRAM-STATS-SHIM . CR
: VERIFIED DEPTH IF -4799 THROW THEN ; VERIFIED BYE
''')
        r = subprocess.run([args.sigma, str(script), str(rom)], cwd=ROOT,
                           text=True, capture_output=True, timeout=30)
        if r.returncode:
            raise RuntimeError(r.stdout + r.stderr)
        lines = r.stdout.splitlines()
        def values(tag):
            return [list(map(int, line.split()[1:])) for line in lines if line.startswith(tag + ' ')]
        recorded = values('RESULT')[0]; word = values('WORD')[0][0]
        compatibility_shim = bool(values('SHIM')[0][0])
        issue = values('ISSUE'); consume = values('CONSUME')
        busy = values('BUSY'); idle = values('IDLE')
        magic, size, maxval, pixels = ppm.read_bytes().split(b'\n', 3)
        if (magic, size, maxval) != (b'P6', b'64 32', b'255'):
            raise AssertionError((mode, 'PPM geometry', magic, size, maxval))
        wanted_pixels = bytes([0, 255, 0]) * 2048
        mismatch = sum(pixels[i:i+3] != wanted_pixels[i:i+3] for i in range(0, len(pixels), 3))
        report = {'mode': mode, 'cpu_bytes': recorded, 'readback_word': word,
                  'issue_master_cycles_wait_before_after': issue,
                  'consume_master_cycles_wait_before_after': consume,
                  'busy_master_cycles_wait_flag': busy, 'idle_master_cycles_wait_flag': idle,
                  'image_sha256': hashlib.sha256(pixels).hexdigest(), 'pixels': 2048,
                  'mismatched_pixels': mismatch,
                  'zero_only_wait_statistic_shim': compatibility_shim,
                  'compatibility': 'missing old CPU-WAIT-TICKS gets zero-only driver variable; device behavior unchanged',
                  'scope': 'adopted CPU VRAM queue functionality, not exact hardware timing'}
        reports.append(report)
        print(mode, 'CPU:', recorded, 'issue:', issue, 'consume:', consume,
              'busy:', busy, 'idle:', idle, 'pixel mismatches:', mismatch, flush=True)
        valid = all(len(samples) == 1 for samples in [issue, consume, busy, idle])
        if valid:
            issued = issue[0]; consumed = consume[0]; divisor = 3 if mode == 'fast' else 12
            issue_wait = issued[5] - issued[4]; consume_wait = consumed[5] - consumed[4]
            valid = (issue_wait == 0 and consume_wait > 0 and consume_wait % 3 == 0
                     and issued[3]-issued[2] == consumed[3]-consumed[2] == 1
                     and issued[1]-issued[0]-issue_wait == 5*divisor
                     and consumed[1]-consumed[0]-consume_wait == 5*divisor
                     and busy[0][2] == issued[5] and idle[0][2] == consumed[5]
                     and busy[0][3] == 64 and idle[0][3] == 0)
            report['issue_added_wait_ticks'] = issue_wait
            report['consumer_added_wait_ticks'] = consume_wait
            report['consumer_wait_is_cpu_divisor_multiple'] = consume_wait % divisor == 0
        if not (valid and recorded == [64, 0, 0x78, 0x56, 0xA5, 1]
                and word == 0x5678 and pixels == wanted_pixels):
            failures.append(mode)
    (folder / 'report.json').write_text(json.dumps(reports, indent=2) + '\n')
    if failures:
        raise AssertionError('VRAM issue/consumer/BUSY failures: ' + ', '.join(failures))
    print('VRAM queue ROMs: fast/slow traces and 4096 pass pixels matched, 0 failures')


if __name__ == '__main__':
    main()
