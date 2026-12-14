#!/usr/bin/env python3
"""Probe existing Sigma native coverage without changing Sigma or building it."""
import argparse, hashlib, importlib.util, json, platform, re, shutil, subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description='Minimal coverage proof for an existing isolated Sigma native build; no build or performance benchmark.')
parser.add_argument('--output',type=Path,default=root/'build/native-probe')
parser.add_argument('--sigma',type=Path)
args=parser.parse_args()
out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
binary=args.sigma.resolve() if args.sigma else out/'sigma-l1-proof/bin/sigma'
CASE_SOURCES={'arithmetic': ': LONG 1+ 1+ 1+ 1+ 1+ ;\n: PROBE 7 LONG 12 <> IF -4892 THROW THEN ;\nPROBE DEPTH . CR BYE\n', 'case': ': PROBE 2 CASE 1 OF 11 ENDOF 2 OF 22 ENDOF 33 SWAP ENDCASE\n 22 <> IF -4892 THROW THEN ;\nPROBE DEPTH . CR BYE\n', 'catch': ": FAIL -4891 THROW ;\n: PROBE ['] FAIL CATCH -4891 <> IF -4892 THROW THEN ;\nPROBE DEPTH . CR BYE\n", 'defer': "DEFER ACTION ' DUP IS ACTION\n: PROBE 7 ACTION + 14 <> IF -4892 THROW THEN ;\nPROBE DEPTH . CR BYE\n", 'locals': ': PROBE { n -- } n 1+ 1+ 1+ 1+ 1+ 12 <> IF -4892 THROW THEN ;\n7 PROBE DEPTH . CR BYE\n', 'loops': ': PROBE 0 8 0 DO I + LOOP 28 <> IF -4892 THROW THEN ;\nPROBE DEPTH . CR BYE\n', 'memory': 'VARIABLE VALUE-CELL\n: PROBE 12 VALUE-CELL ! VALUE-CELL @ 12 <> IF -4892 THROW THEN ;\nPROBE DEPTH . CR BYE\n'}
(out/'cases').mkdir(exist_ok=True)
for name,text in CASE_SOURCES.items(): (out/'cases'/(name+'.fs')).write_text(text)
report={'scope':'existing native prototype coverage and deterministic minimal ON/OFF checks, not a performance benchmark',
 'sigma_source_revision':'d35b101c96d513b19a6fb4e5390d4216af8b8c9d',
 'build_flags':['-Doptimize=fast','-Dnative-code=l1','-Dnative-code-limit-mib=16','-Dnative-code-proof=true','-j1'],
 'host':platform.platform(),'cases':[]}
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def run(name,driver,cwd):
 results={}
 for mode in ['native','vm']:
  cmd=[str(binary),'--native-code-proof-report']+(['--no-native-code'] if mode=='vm' else [])+[str(driver)]
  p=subprocess.run(cmd,cwd=cwd,capture_output=True,text=True,timeout=120)
  prefix=out/(name+'-'+mode)
  prefix.with_suffix('.stdout').write_text(p.stdout)
  prefix.with_suffix('.stderr').write_text(p.stderr)
  m=re.search(r'NATIVE-PROOF ([^\n]+)',p.stderr)
  proof={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',m.group(1))} if m else {}
  results[mode]={'returncode':p.returncode,'stdout':p.stdout,'proof':proof,
   'native_ops':re.findall(r'NATIVE-OP ([^\n]+)',p.stderr),
   'generated_words':re.findall(r'NATIVE-WORD[^\n]*name=([^ ]+)[^\n]*generated=true',p.stderr)}
  if p.returncode: raise RuntimeError(name+' '+mode+' failed: '+p.stdout+p.stderr[-2000:])
 if results['native']['stdout']!=results['vm']['stdout']: raise AssertionError(name+' stdout mismatch')
 return results
report['binary_sha256']=sha(binary)
for path in sorted((out/'cases').glob('*.fs')):
 results=run(path.stem,path,out)
 assert results['native']['stdout'].strip()=='0'
 report['cases'].append({'name':path.stem,'kind':'minimal Forth','source_sha256':sha(path),'results':results})
spec=importlib.util.spec_from_file_location('eb',root/'tests/event-batching.py')
eb=importlib.util.module_from_spec(spec);spec.loader.exec_module(eb)
source=out/'pce-source'
if source.exists(): shutil.rmtree(source)
shutil.copytree(root/'emu/pce',source/'emu/pce')
report['pce_source_sha256']=eb.source_hashes(source)
variables=eb.scalars(source)
report['pce_scalar_fields']=variables; report['pce_arrays']=eb.ARRAYS
roms={'demo':root/'build/performance-baseline/demo/demo.pce',
      'six-waves':root/'build/performance-baseline/six-waves/six-waves.pce',
      'pong':root/'build/homebrew-research/freem_pong/bin/freempong.pce'}
for name,rom in roms.items():
 state=out/'pce-state.bin'
 driver=out/('pce-'+name+'.fs')
 driver.write_text(eb.driver(rom,state,variables,'','2 0 DO RUN-FRAME LOOP EB-SAVE',0,True))
 states={}
 # Separate invocations retain the same Forth driver text and logical addresses.
 results={}
 for mode in ['native','vm']:
  cmd=[str(binary),'--native-code-proof-report']+(['--no-native-code'] if mode=='vm' else [])+[str(driver)]
  p=subprocess.run(cmd,cwd=source,capture_output=True,text=True,timeout=120)
  (out/('pce-'+name+'-'+mode+'.stdout')).write_text(p.stdout)
  (out/('pce-'+name+'-'+mode+'.stderr')).write_text(p.stderr)
  if p.returncode: raise RuntimeError(name+' '+mode+' failed '+p.stdout+p.stderr[-2000:])
  states[mode]=state.read_bytes(); shutil.copy2(state,out/('pce-'+name+'-'+mode+'.bin'))
  m=re.search(r'NATIVE-PROOF ([^\n]+)',p.stderr)
  proof={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',m.group(1))} if m else {}
  results[mode]={'returncode':p.returncode,'stdout':p.stdout,'proof':proof,
    'native_ops':re.findall(r'NATIVE-OP ([^\n]+)',p.stderr),
    'generated_words':re.findall(r'NATIVE-WORD[^\n]*name=([^ ]+)[^\n]*generated=true',p.stderr)}
 assert states['native']==states['vm'],name+' model/memory/PCM mismatch'
 report['cases'].append({'name':name,'kind':'PCE 2 frames','rom_sha256':sha(rom),
  'rom_bytes':rom.stat().st_size,'snapshot_bytes':len(states['native']),
  'snapshot_sha256':hashlib.sha256(states['native']).hexdigest(),'results':results})
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
for c in report['cases']:
 print(c['name'],c['results']['native']['proof'], 'ON/OFF identical')
