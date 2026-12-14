#!/usr/bin/env python3
"""CPU ROM boundary sweeps with byte-commit traces and independent pixel oracles."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from scroll_demo import make_scroll_demo
from mwr_demo import make_mwr_demo


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def expected(kind, divisor, writes):
    events = sorted((r*1365+p, port, value) for frame, r, p, port, value, _, _ in writes if frame == 4)
    raw = 3 if kind == 'cm' else 0
    pending = False; yy = 0; cursor = 0; out = bytearray()
    palette = [0, 0x038, 0x1c0, 0x007, 0x1ff, 0x1c7, 0x03f, 0x1f8,
               0x092, 0x124, 0x16d, 0x0db, 0x1b6, 0x049, 0x0e4, 0x11b]
    for y in range(32):
        latch = y*1365 + (16*divisor if kind == 'bxr' else 14*divisor if kind == 'byr' else 0)
        while cursor < len(events) and events[cursor][0] < latch:
            _, port, value = events[cursor]
            raw = ((raw & 0xff00) | value) if port == 2 else ((raw & 255) | value << 8)
            pending = True; cursor += 1
        if kind == 'byr':
            yy = raw if y == 0 else raw+1 if pending else yy+1
            yy &= 511; pending = False
        for x in range(64):
            if kind == 'bxr':
                color = 1 + (((x+raw)//8) % 2)
                word = [0, 0x038, 0x1c0][color]
            elif kind == 'byr':
                word = [0x038, 0x1c0, 0x007, 0x1f8][(yy//8) % 4]
            else:
                tile = (x//8 + y//8) % 2
                color = (x%8 + 3*(y%8) + 5*tile) % 16
                color &= 12 if raw & 128 else 3
                word = palette[color] if color else 0x049
            out.extend(((word >> 3 & 7)*255//7, (word >> 6 & 7)*255//7, (word & 7)*255//7))
    return bytes(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sigma', default='sigma')
    p.add_argument('--output', type=Path, default=ROOT/'build/latch-sweep')
    args = p.parse_args(); out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    source = out/'source'
    if source.exists(): shutil.rmtree(source)
    hashes = {x.name: digest(x) for x in sorted((ROOT/'emu/pce').glob('*.fs'))}
    shutil.copytree(ROOT/'emu/pce', source/'emu/pce')
    if hashes != {x.name: digest(x) for x in sorted((source/'emu/pce').glob('*.fs'))}:
        raise RuntimeError('source changed during freeze')
    video = source/'emu/pce/video.fs'; original = video.read_text()
    assert original.count(': VDC! ') == original.count(': COLOR! ') == 1
    instrumented = original.replace(': VDC! ', ': LS-VDC! ', 1).replace(': COLOR! ', '''DEFER LS-NOTE
: LS-NO-NOTE 2DROP ; ' LS-NO-NOTE IS LS-NOTE
: VDC! { value port -- } value port LS-VDC! value port LS-NOTE ;
: COLOR! ''', 1)

    def execute(kind, divisor, consumer, delay, trace=True, suffix=''):
        key = f'{kind}-d{divisor}-w{int(consumer)}-n{delay}{suffix}'
        if kind == 'cm':
            image, labels = make_mwr_demo(with_labels=True, delay=delay, divisor=divisor, consumer=consumer)
        else:
            image, labels = make_scroll_demo(kind, with_labels=True, delay=delay, divisor=divisor, consumer=consumer)
        rom = out/(key+'.pce'); rom.write_bytes(image)
        ppm = out/(key+'.ppm'); script = out/(key+'.fs')
        reg = {'bxr': 7, 'byr': 8, 'cm': 9}[kind]
        probe = labels.get('probe-consume', -100)+2
        issue = labels.get('probe-issue', -100)+6
        video.write_text(instrumented if trace else original)
        script.write_text(f'''TRUE CONSTANT NO-PLAY-START
INCLUDE emu/pce/play.fs ALSO PCE DEFINITIONS
: DRAIN 0 PCM-SIZE ! ;
: NOTE {{ value port -- }}
 FRAME# @ 0> port 3 AND 1 > AND VSELECT @ {reg} = AND IF
  ." WRITE " FRAME# @ . SCANLINE @ VISIBLE-START - . LINE-CLOCK @ .
  port 3 AND . value . CPU-WAIT-TICKS @ . {reg} REG@ . CR
 THEN ;
: PROBE {{ value port -- }}
 CPU-WAIT-TICKS @ {{ prior }} MASTER-CLOCK @ {{ before }}
 value port MACHINE-IO!
 PC @ {issue} = IF
  ." ISSUE " FRAME# @ . before . MASTER-CLOCK @ . prior . CPU-WAIT-TICKS @ . CR
 THEN
 PC @ {probe} = IF
  ." WAIT " FRAME# @ . before . MASTER-CLOCK @ . prior . CPU-WAIT-TICKS @ . CR
 THEN ;
S" {rom}" LOAD-ROM RESET 1 FRAME-ENGINE ! ' DRAIN IS PCM-FULL
{'\x27 NOTE IS LS-NOTE' if trace else ''}
' PROBE IS IO!
: RUN 5 0 DO RUN-FRAME DRAIN LOOP ; RUN
S" {ppm}" DUP PPM-LEN ! PPM-NAME SWAP MOVE CAPTURE-PPM
." END " FRAME# @ . MASTER-CLOCK @ . CYCLES @ . PC @ . SAMPLE-COUNT @ . CPU-WAIT-TICKS @ . DEPTH . CR
BYE
''')
        run = subprocess.run([args.sigma, str(script)], cwd=source, capture_output=True, text=True, timeout=30)
        (out/(key+'.log')).write_text(run.stdout+run.stderr)
        if run.returncode: raise AssertionError(run.stdout+run.stderr)
        values = lambda tag: [list(map(int, line.split()[1:])) for line in run.stdout.splitlines() if line.startswith(tag+' ')]
        end = values('END')[0]
        if end[0] != 5 or end[-1] != 0: raise AssertionError((key, end))
        magic, geometry, maximum, pixels = ppm.read_bytes().split(b'\n', 3)
        if (magic, geometry, maximum) != (b'P6', b'64 32', b'255'): raise AssertionError(key)
        writes = values('WRITE')
        if trace and pixels != expected(kind, divisor, writes):
            wanted = expected(kind, divisor, writes)
            rows = sorted({i//192 for i, (a, b) in enumerate(zip(pixels, wanted)) if a != b})
            raise AssertionError((key, 'pixel mismatch rows', rows, writes))
        return {'case': key, 'kind': kind, 'divisor': divisor, 'consumer': consumer, 'delay': delay,
                'writes_frame_row_phase_port_value_wait_raw': writes, 'waits': values('WAIT'),
                'issues': values('ISSUE'), 'end': end,
                'rom_sha256': digest(rom), 'ppm_sha256': digest(ppm)}, pixels

    results = []; groups = []
    for kind in ('bxr', 'byr', 'cm'):
        for divisor in (2, 3, 4):
            for consumer in (False, True):
                calibration, pixels = execute(kind, divisor, consumer, 210, suffix='-cal')
                lows = [w for w in calibration['writes_frame_row_phase_port_value_wait_raw'] if w[0] == 4 and w[3] == 2 and w[1] < 25]
                if len(lows) != 1: raise AssertionError(calibration)
                stamp = lows[0][1]*1365+lows[0][2]
                target = 17*1365 + (16*divisor if kind == 'bxr' else 14*divisor if kind == 'byr' else 0)
                center = round(210+(target-stamp)/6)
                before = after = False
                delays = list(range(center-2, center+3))
                # Queue waits may jump over the desired phase instead of
                # varying linearly with NOP count. Expand the same sweep.
                for distance in range(3, 17):
                    delays.extend((center-distance, center+distance))
                for number, delay in enumerate(delays):
                    if number >= 5 and before and after:
                        break
                    result, _ = execute(kind, divisor, consumer, delay)
                    low = next(w for w in result['writes_frame_row_phase_port_value_wait_raw'] if w[0] == 4 and w[3] == 2 and w[1] < 25)
                    delta = low[1]*1365+low[2]-target
                    result['low_delta_from_boundary'] = delta
                    before |= delta < 0; after |= delta >= 0
                    results.append(result)
                if not (before and after): raise AssertionError(('did not straddle boundary', kind, divisor, consumer))
                # Instrumentation must not change execution or output.
                control, control_pixels = execute(kind, divisor, consumer, 210, trace=False, suffix='-control')
                if control['end'] != calibration['end'] or control_pixels != pixels:
                    raise AssertionError(('trace affects model', calibration['case']))
                groups.append({'kind': kind, 'divisor': divisor, 'consumer': consumer,
                               'center_delay': center, 'straddled': True, 'control_equal': True})
    if not any(w[4] > w[3] for r in results if r['consumer'] for w in r['waits']):
        raise AssertionError('consumer path did not wait')
    if any((w[4]-w[3]) % 3 for r in results for w in r['waits']):
        raise AssertionError('wait is not in adopted three-master units')
    if any(w[4] != w[3] for r in results for w in r['issues']):
        raise AssertionError('read issue blocked on its own request')
    if any(w[2]-w[1]-(w[4]-w[3]) != 15 for r in results for w in r['issues']+r['waits']):
        raise AssertionError('fixed five fast CPU cycles changed')
    report = {'scope': 'adopted latch/CPU-queue model; not hardware phase validation',
              'cases': results, 'groups': groups, 'source_sha256': hashes,
              'instrumented_video_sha256': hashlib.sha256(instrumented.encode()).hexdigest(),
              'pixels': len(results)*2048, 'boundary_order': 'latch first when write phase equals latch',
              'unsupported': ['mid-transfer divider changes', 'external sync/invalid timing corruption']}
    report['sigma_sha256'] = digest(Path(shutil.which(args.sigma) or args.sigma).resolve())
    report['generator_sha256'] = {name: digest(ROOT/'tools'/name)
                                 for name in ('scroll_demo.py', 'mwr_demo.py')}
    report['test_sha256'] = digest(Path(__file__))
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(len(results), 'sweep ROMs,', report['pixels'], 'pixels; 18 boundary groups straddled and trace controls identical')


if __name__ == '__main__':
    main()
