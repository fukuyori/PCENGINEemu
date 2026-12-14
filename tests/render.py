#!/usr/bin/env python3
"""Golden render regression, with optional differential VRAM fetch tracing."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# Captured before the loop optimization, then verified against the new renderer.
# Includes 64-bit-cell state, RGB/index pixels, and exact VRAM address traces.
GOLDEN_VIDEO_SHA256 = 'e619e84c64cac377fec44d6fd2c268e277cd5b89c1c1932600bff73e849d8b01'
GOLDEN_RESULT_SHA256 = 'd9b866fc2012c66cc0e9d02bad20d7587662b79e72ee2ac84a2a313f00646b0d'
GOLDEN_BYTES = 1879648
FIXTURE = r'''
ALSO PCE DEFINITIONS
VARIABLE FIX-SEED VARIABLE FIX-FD VARIABLE FIX-CASE
VARIABLE FIX-FAST-HITS
CREATE FIX-STATE 9 CELLS ALLOT
CREATE FIX-WIDTHS 1 , 7 , 8 , 9 , 31 , 32 , 63 , 64 , 127 , 256 , 511 , 512 ,
: FIX-RANDOM FIX-SEED @ 1664525 * 1013904223 + $FFFFFFFF AND DUP FIX-SEED ! ;
: FIX-WRITE ( addr len -- ) FIX-FD @ WRITE-FILE THROW ;
: FIX-RECORD { line -- }
 FIX-READS @ FIX-STATE ! FIX-READ-HASH @ FIX-STATE CELL+ !
 VRAM-OPEN @ FIX-STATE 2 CELLS + ! VSTATUS @ FIX-STATE 3 CELLS + !
 VIRQ @ FIX-STATE 4 CELLS + ! SPRITE-COUNT @ FIX-STATE 5 CELLS + !
 COLOR-NEXT @ FIX-STATE 6 CELLS + ! BG-Y @ FIX-STATE 7 CELLS + !
 BG-X @ FIX-STATE 8 CELLS + !
 FIX-STATE 9 CELLS FIX-WRITE
 PIXELS line MAX-W * CELLS + MAX-W CELLS FIX-WRITE
 FRAME-RGB line MAX-W * 4 * + MAX-W 4 * FIX-WRITE
 BG-LINE MAX-W CELLS FIX-WRITE SP-LINE MAX-W CELLS FIX-WRITE
 LINE-RGB 512 CELLS FIX-WRITE
 FIX-READ-ADDRESSES FIX-READS @ CELLS FIX-WRITE ;
: FIX-LINE { width-kind flags timed -- }
 VIDEO-RESET FIX-CASE @ 3 MOD CCONTROL ! 6280 FIX-CASE @ + FIX-SEED !
 32768 0 DO FIX-RANDOM 65535 AND I VR! LOOP
 512 0 DO FIX-RANDOM 511 AND I COLOR! LOOP
 0 COLOR-COUNT ! 0 COLOR-NEXT ! RGB LINE-RGB 512 CELLS MOVE
 FIX-WIDTHS width-kind CELLS + @ WIDTH !
 FIX-RANDOM 255 AND DUP 9 REG! MWR-LATCH !
 FIX-RANDOM 1023 AND 7 REG! FIX-RANDOM 511 AND 8 REG!
 64 0 DO
  64 FIX-RANDOM 15 AND + SATB I 4 * CELLS + !
  FIX-RANDOM WIDTH @ 64 + MOD SATB I 4 * 1+ CELLS + !
  FIX-RANDOM 2047 AND SATB I 4 * 2 + CELLS + !
  FIX-RANDOM 65535 AND SATB I 4 * 3 + CELLS + !
 LOOP
 flags 64 * 15 OR 5 REG!
 FIX-RANDOM 511 AND { row } FIX-CASE @ 255 AND { line }
 timed TIMED-PALETTE ! 5 REG@ DISPLAY-ENABLE ! 7 REG@ BG-X !
 timed IF
  80 LINE-CLOCK ! $1FF 0 COLOR!
  256 LINE-CLOCK ! $00F 257 COLOR!
  900 LINE-CLOCK ! $038 1 COLOR!
 THEN
 0 FIX-READS ! 0 FIX-READ-HASH ! row line RENDER-LINE
 [DEFINED] RENDER-FAST-ROWS [IF] RENDER-FAST-ROWS @ FIX-FAST-HITS +! [THEN]
 line FIX-RECORD 1 FIX-CASE +! ;
: FIX-RUN
 12 0 DO 4 0 DO I { flags } J { width-kind }
  width-kind flags 0 FIX-LINE width-kind flags -1 FIX-LINE
 LOOP LOOP ;
'''


def instrument_video(source):
    if 'DEFER RENDER-SPRITE-LINE' not in source:
        source += ("\n: LEGACY-SPRITE-LINE ( line -- )\n"
                   " SP-LINE MAX-W CELLS ERASE 0 SPRITE-COUNT !\n"
                   " DISPLAY-FLAGS 64 AND IF 64 0 DO I OVER DRAW-SPRITE LOOP THEN DROP ;\n"
                   "DEFER RENDER-SPRITE-LINE\n"
                   "' LEGACY-SPRITE-LINE IS RENDER-SPRITE-LINE\n")
    # Common current modules also load against a frozen pre-descriptor video.
    # This fixture never uses the descriptor/cache state on that old renderer.
    if 'DEFER SPRITE-DESCRIPTOR-RESET' not in source:
        source = ("DEFER SPRITE-DESCRIPTOR-RESET\n"
                  ": FIX-NO-DESCRIPTOR-RESET ;\n"
                  "' FIX-NO-DESCRIPTOR-RESET IS SPRITE-DESCRIPTOR-RESET\n" + source)
    # Align effective/raw mode in these static render fixtures. Older baselines
    # need a compatibility cell for the common current VRAM scheduler.
    if "VARIABLE MWR-LATCH" not in source:
        source = "VARIABLE MWR-LATCH\n" + source
    if source.count(': VR@ ') != 1 or source.count(': VR! ') != 1:
        raise RuntimeError('VRAM instrumentation marker changed')
    source = source.replace(': VR@ ', ': FIX-RAW-VR@ ', 1)
    probe = r'''
VARIABLE FIX-READS VARIABLE FIX-READ-HASH
CREATE FIX-READ-ADDRESSES 4096 CELLS ALLOT
: VR@ ( addr -- word )
 FIX-READS @ 4096 >= IF -4798 THROW THEN
 DUP FIX-READ-ADDRESSES FIX-READS @ CELLS + ! 1 FIX-READS +!
 DUP FIX-READ-HASH @ 65599 * XOR $FFFFFFFF AND FIX-READ-HASH !
 FIX-RAW-VR@ ;
'''
    return source.replace(': VR! ', probe + ': VR! ', 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, help='also compare a frozen root containing emu/pce/video.fs')
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--fast', choices=('default', 'on', 'off'), default='default')
    parser.add_argument('--video-erase', action='store_true')
    parser.add_argument('--candidate',type=Path,default=ROOT)
    parser.add_argument('--output', type=Path, default=ROOT/'build/render-equivalence')
    args = parser.parse_args(); args.output = args.output.resolve()
    if '"' in str(args.output) or '\n' in str(args.output):
        parser.error('output path must not contain a double quote or newline')
    args.output.mkdir(parents=True, exist_ok=True)
    common = {p.name: p.read_bytes() for p in sorted((args.candidate/'emu/pce').glob('*.fs'))}
    videos = {'after': common['video.fs']}
    if args.baseline:
        videos = {'before': (args.baseline/'emu/pce/video.fs').read_bytes(), **videos}
    report = {'cases': 96, 'fast': args.fast, 'video_erase': args.video_erase, 'baseline_comparison': args.baseline is not None,
              'method': 'deterministic render fixture with a fixed pre-optimization golden; optional before/after uses identical frozen common modules',
              'covered': '12 widths including partial tiles, 4 BG/SP combinations, timed palette/no-event branches, three dot clocks, scroll, modes, sprites and invalid VRAM',
              'common_source_sha256': {name: hashlib.sha256(data).hexdigest() for name,data in common.items() if name != 'video.fs'},
              'golden_video_sha256': GOLDEN_VIDEO_SHA256, 'golden_result_sha256': GOLDEN_RESULT_SHA256,
              'variants': {}}
    for name, video in videos.items():
        with tempfile.TemporaryDirectory(prefix='render-'+name+'-', dir=args.output) as directory:
            folder = Path(directory); (folder/'emu/pce').mkdir(parents=True)
            for filename, data in common.items():
                (folder/'emu/pce'/filename).write_bytes(data)
            (folder/'emu/pce/video.fs').write_text(instrument_video(video.decode()))
            target = args.output/(name+'.bin')
            driver = 'INCLUDE emu/pce/pce.fs\n'+FIXTURE+'\nS" '+str(target)+'" W/O BIN CREATE-FILE THROW FIX-FD !\n'
            if name == 'after' and args.video_erase:
                driver += '1 VIDEO-ERASE !\n'
            if args.fast != 'default':
                driver += '[DEFINED] RENDER-FAST [IF] '+str(int(args.fast == 'on'))+' RENDER-FAST ! [THEN]\n'
            driver += 'FIX-RUN FIX-FD @ CLOSE-FILE THROW\nDEPTH . FIX-CASE @ . FIX-FAST-HITS @ . BYE\n'
            script = folder/'driver.fs'; script.write_text(driver)
            result = subprocess.run([args.sigma, str(script)], cwd=folder, text=True, capture_output=True, timeout=120)
            (args.output/(name+'.log')).write_text(result.stdout+result.stderr)
            fields = result.stdout.split()
            if result.returncode or len(fields) != 3 or fields[:2] != ['0', '96']:
                raise RuntimeError(result.stdout+result.stderr)
            hits = int(fields[2])
            if name == 'after' and args.fast == 'on' and hits == 0:
                raise AssertionError('fast composition was not exercised')
            data = target.read_bytes()
            report['variants'][name] = {'video_sha256': hashlib.sha256(video).hexdigest(),
                'result_sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data), 'fast_rows': hits}
    after = (args.output/'after.bin').read_bytes()
    before = (args.output/'before.bin').read_bytes() if args.baseline else None
    report['golden_match'] = len(after) == GOLDEN_BYTES and hashlib.sha256(after).hexdigest() == GOLDEN_RESULT_SHA256
    report['identical'] = before is None or before == after
    (args.output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    if not report['identical']:
        index = next((i for i,(a,b) in enumerate(zip(before,after)) if a != b), min(len(before),len(after)))
        raise AssertionError(f'render state/fetch sequence differs at byte {index}')
    if not report['golden_match']:
        raise AssertionError('render golden mismatch: '+hashlib.sha256(after).hexdigest())
    print(f'96 render cases: {len(after):,} golden bytes including exact VRAM fetch sequences match; stack depth 0')
    print(args.output/'report.json')


if __name__ == '__main__':
    main()
