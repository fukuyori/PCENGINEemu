#!/usr/bin/env python3
"""Generate an isolated sprite row-address candidate; never modify the source root."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil


HELPERS = '''\
\\ Row-base helpers retain every original VR@ in pixel order.
: SPRITE-ROW4 { base col -- color }
 base col 4 RSHIFT 64 * + { addr } 15 col 15 AND - { bit }
 addr VR@ addr 16 + VR@ addr 32 + VR@ addr 48 + VR@
 bit SPRITE-DECODE4 ;
: SPRITE-ROW2 { base col -- color }
 base col 4 RSHIFT 64 * + { addr } 15 col 15 AND - { bit }
 addr VR@ addr 16 + VR@ bit SPRITE-DECODE2 ;
'''


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError('candidate source marker changed: '+old)
    return text.replace(old, new, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    source, out = args.source.resolve(), args.output.resolve()
    if out == source or out in source.parents or source in out.parents:
        parser.error('use independent source/output directories')
    out.mkdir(parents=True, exist_ok=False)
    shutil.copytree(source/'emu/pce', out/'emu/pce')
    path = out/'emu/pce/video.fs'
    text = path.read_text()
    text = replace_once(text, 'VARIABLE SPRITE-COUNT', HELPERS+'VARIABLE SPRITE-COUNT')
    text = replace_once(text, 'attr 32768 AND IF sh 1- row - TO row THEN',
        'attr 32768 AND IF sh 1- row - TO row THEN\n'
        ' pattern row 4 RSHIFT 2* + 64 * row 15 AND + { row-base }\n'
        ' two-plane IF row-base raw-pattern 1 AND 32 * + TO row-base THEN')
    text = replace_once(text,
        'two-plane IF pattern row col raw-pattern 1 AND SPRITE-TWO\n   ELSE pattern row col SPRITE-PIXEL THEN',
        'two-plane IF row-base col SPRITE-ROW2\n   ELSE row-base col SPRITE-ROW4 THEN')
    path.write_text(text, encoding='utf-8')
    report = {'method': 'isolated DRAW-SPRITE row-base hoist; original public pixel words unchanged',
              'generator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'before': {}, 'after': {}}
    for label, root in [('before', source), ('after', out)]:
        report[label] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in sorted((root/'emu/pce').glob('*.fs'))}
    (out/'candidate.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(out)


if __name__ == '__main__':
    main()
