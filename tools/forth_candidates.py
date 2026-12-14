#!/usr/bin/env python3
"""Build isolated, reproducible Forth candidates; never modify the source core."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
VARIANTS=('cpu-nz','cpu-irq','solid','bg-pair','gain-pair','all')


def once(text,old,new):
    if text.count(old)!=1:raise RuntimeError('candidate marker changed: '+old[:70])
    return text.replace(old,new,1)


def candidate(files,variant):
    files=files.copy()
    if variant in ('cpu-nz','all'):
        files['cpu.fs']=once(files['cpu.fs'],
            ': NZ ( n -- byte ) 255 AND DUP 0= FZ FLAG! DUP 128 AND FN FLAG! ;',
            ': NZ { value -- byte } value 255 AND { byte }\n'
            ' P @ FN FZ OR INVERT AND byte 0= FZ AND OR byte FN AND OR P ! byte ;')
    if variant in ('cpu-irq','all'):
        files['system.fs']=once(files['system.fs'],
            ' P @ FI AND IF 0 EXIT THEN\n TIMER-IRQ @',
            ' P @ FI AND IF 0 EXIT THEN\n'
            ' TIMER-IRQ @ VIRQ @ OR 0= IF 0 EXIT THEN\n TIMER-IRQ @')
    if variant in ('solid','all'):
        files['video.fs']=once(files['video.fs'],': MONO-LINE { rendered -- }',r'''
: SOLID-RGB { dest width color -- }
 color dest L! 1 { filled }
 BEGIN filled width < WHILE
  filled width filled - MIN { chunk }
  dest dest filled 4 * + chunk 4 * MOVE filled chunk + TO filled
 REPEAT ;
: MONO-LINE { rendered -- }''')
        files['video.fs']=once(files['video.fs'],
            '   WIDTH @ 0 DO color rendered I 4 * + L! LOOP EXIT',
            '   WIDTH @ 1 MAX-W 1+ WITHIN IF rendered WIDTH @ color SOLID-RGB\n'
            '   ELSE WIDTH @ 0 DO color rendered I 4 * + L! LOOP THEN EXIT')
    if variant in ('bg-pair','all'):
        files['video.fs']=once(files['video.fs'],': DRAW-BG { row -- }',r'''
CREATE BG-PAIR-TABLE 16 256 * 2 * CELLS ALLOT
: INIT-BG-PAIRS
 16 0 DO 256 0 DO
  J 256 * I + 2* CELLS BG-PAIR-TABLE + { dest }
  I 15 AND DUP IF J 4 LSHIFT OR THEN dest !
  I 4 RSHIFT DUP IF J 4 LSHIFT OR THEN dest CELL+ !
 LOOP LOOP ; INIT-BG-PAIRS
: BG-PAIR-COPY { packed table dest -- }
 table packed 255 AND 2* CELLS + dest 2 CELLS MOVE ;
: BG-EIGHT { packed palette dest -- }
 BG-PAIR-TABLE palette 4 LSHIFT 2* CELLS + { table }
 packed table dest BG-PAIR-COPY
 packed 8 RSHIFT table dest 2 CELLS + BG-PAIR-COPY
 packed 16 RSHIFT table dest 4 CELLS + BG-PAIR-COPY
 packed 24 RSHIFT table dest 6 CELLS + BG-PAIR-COPY ;
: DRAW-BG { row -- }''')
        old='''  count 0 DO
   packed 15 AND DUP IF palette OR THEN dest I CELLS + !
   packed 4 RSHIFT TO packed
  LOOP'''
        files['video.fs']=once(files['video.fs'],old,'''  count 8 = palette 0 256 WITHIN AND IF
   packed palette dest BG-EIGHT
  ELSE
'''+old+'''
  THEN''')
    if variant in ('gain-pair','all'):
        files['psg.fs']=once(files['psg.fs'],': S16, ( sample -- )',r'''
: GAIN-PAIR { ch master-left master-right -- left right }
 ch 5 PSG@ { balance } 93 ch 4 PSG@ 31 AND - { base }
 base master-left - balance 4 RSHIFT 15 AND CELLS BALANCE-LEVEL + @ -
 31 MIN CELLS ATTENUATION + @
 base master-right - balance 15 AND CELLS BALANCE-LEVEL + @ -
 31 MIN CELLS ATTENUATION + @ ;
: S16, ( sample -- )''')
        files['psg.fs']=once(files['psg.fs'],''' PSG-GAIN-CACHE @ IF
  BALANCE @ DUP 4 RSHIFT 15 AND CELLS BALANCE-LEVEL + @
  SWAP 15 AND CELLS BALANCE-LEVEL + @
 ELSE 0 0 THEN { master-left master-right }''',''' BALANCE @ DUP 4 RSHIFT 15 AND CELLS BALANCE-LEVEL + @
 SWAP 15 AND CELLS BALANCE-LEVEL + @ { master-left master-right }''')
        files['psg.fs']=once(files['psg.fs'],'''   val I 1 GAIN * 32 / left + TO left
   val I 0 GAIN * 32 / right + TO right''','''   I master-left master-right GAIN-PAIR { pair-left pair-right }
   val pair-left * 32 / left + TO left val pair-right * 32 / right + TO right''')
    return files


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT)
    p.add_argument('--output',type=Path,default=ROOT/'build/forth-candidates')
    p.add_argument('--variant',choices=VARIANTS,action='append')
    args=p.parse_args();source=args.source.resolve();out=args.output.resolve()
    if out==source:p.error('output must be a separate candidate directory')
    files={q.name:q.read_text() for q in (source/'emu/pce').glob('*.fs')}
    if 'system.fs' not in files:p.error('source is missing the PCE core')
    for variant in args.variant or VARIANTS:
        updated=candidate(files,variant);folder=out/variant;core=folder/'emu/pce';core.mkdir(parents=True,exist_ok=True)
        for name,text in updated.items():(core/name).write_text(text)
        sha=lambda data:{name:hashlib.sha256(text.encode()).hexdigest() for name,text in sorted(data.items())}
        report={'variant':variant,'source':str(source),'source_sha256':sha(files),'candidate_sha256':sha(updated),
                'generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                'scope':'isolated source transformation only; validation/performance/adoption are separate'}
        (folder/'candidate.json').write_text(json.dumps(report,indent=2)+'\n')
        print(variant,folder)


if __name__=='__main__':main()
