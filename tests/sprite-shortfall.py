#!/usr/bin/env python3
"""Verify selected partial-fetch behavior and preserve all seven ST0 ROM images."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('sf_rom',ROOT/'tests/sprite-fetch-rom.py')
sf=importlib.util.module_from_spec(spec);spec.loader.exec_module(sf)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sigma',default='sigma');p.add_argument('--source',type=Path,default=ROOT)
    p.add_argument('--output',type=Path,default=ROOT/'build/sprite-shortfall')
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    source=out/'source'
    if source.exists():shutil.rmtree(source)
    hashes=lambda root:{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root/'emu/pce').glob('*.fs'))}
    initial=hashes(args.source);shutil.copytree(args.source/'emu/pce',source/'emu/pce')
    if hashes(source)!=initial or hashes(args.source)!=initial:raise RuntimeError('source changed while freezing')
    (source/'tests').mkdir();shutil.copyfile(ROOT/'tests/sprite-shortfall.fs',source/'tests/sprite-shortfall.fs')
    driver=source/'unit.fs'
    driver.write_text('''INCLUDE emu/pce/pce.fs ALSO PCE DEFINITIONS
VARIABLE CHECKS VARIABLE FAILURES
: CHECK { got expected addr len -- } 1 CHECKS +! got expected <> IF
 1 FAILURES +! addr len TYPE got . expected . CR THEN ;
: EQ S" value" CHECK ;
INCLUDE tests/sprite-shortfall.fs
TEST-SPRITE-SHORTFALL DEPTH 0 S" stack balance" CHECK
CHECKS @ . FAILURES @ . BYE
''')
    result=subprocess.run([args.sigma,str(driver)],cwd=source,capture_output=True,text=True,timeout=30)
    (out/'unit.log').write_text(result.stdout+result.stderr)
    values=result.stdout.split()
    if result.returncode or len(values)!=2 or values[1]!='0':raise RuntimeError(result.stdout+result.stderr)
    sigma=Path(shutil.which(args.sigma) or args.sigma).resolve()
    report={'sigma_path':str(sigma),'sigma_sha256':hashlib.sha256(sigma.read_bytes()).hexdigest(),
            'test_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'rom_fixture_sha256':hashlib.sha256((ROOT/'tests/sprite-fetch-rom.py').read_bytes()).hexdigest(),
            'source_sha256':initial,'checks':int(values[0]),'failures':0,
            'scope':'selected complete-only/partial retention/evaluation IRQ; no shortage IRQ or odd-blank hardware claim',
            'assertion_sha256':hashlib.sha256((source/'tests/sprite-shortfall.fs').read_bytes()).hexdigest(),'roms':[]}
    for name,config in sf.CASES.items():
        rom=out/(name+'.pce');rom.write_bytes(sf.make_sprite_fetch_demo(name))
        state,ppm,_,_=sf.run(source,out/name,rom,5,args.sigma,False)
        magic,size,maximum,pixels=ppm.split(b'\n',3)
        if (magic,size,maximum)!=(b'P6',f"{config['width']} 32".encode(),b'255') or pixels!=sf.expected(config):
            raise AssertionError(name+': ST0 original image changed')
        if state[10]!=(2 if config['count']==17 else 0):raise AssertionError(name+': ST0 evaluation OR differs')
        report['roms'].append({'name':name,'pixels':config['width']*32,
              'rom_sha256':hashlib.sha256(rom.read_bytes()).hexdigest(),
              'image_sha256':hashlib.sha256(pixels).hexdigest(),'evaluation_or':state[10]})
        print(name,'ST0 original pixels/status unchanged',flush=True)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['checks'],'checks and',len(report['roms']),'original ROM images passed')


if __name__=='__main__':main()
