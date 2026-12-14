#!/usr/bin/env python3
"""Independent gain oracle for raw tables/registers and PCM callback mutations."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline',type=Path,default=ROOT)
    p.add_argument('--candidate',type=Path,default=ROOT)
    p.add_argument('--gain-cache',type=int,choices=(0,1),default=1)
    p.add_argument('--sigma',default='sigma')
    p.add_argument('--output',type=Path,default=ROOT/'build/psg-gain-cache')
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    levels=[0,3,5,7,9,11,13,15,16,19,21,23,25,27,29,31]
    gains=[round(8192*10**(-1.5*i/20)) for i in range(31)]+[0]
    regs=[[0]*8 for _ in range(6)];master=255;commands=['255 BALANCE !'];expected=[]
    def reg(ch,r,v):
        regs[ch][r]=v;commands.append(f'{v} {ch} {r} PSG!')
    def sample():
        commands.append('SAMPLE');pair=[]
        for shift in (4,0):
            mixed=0
            for ch in range(6):
                ctrl=regs[ch][4]
                if not ctrl&128:continue
                index=min(31,93-levels[master>>shift&15]-levels[regs[ch][5]>>shift&15]-(ctrl&31))
                mixed+=(regs[ch][6]-16)*gains[index]//32
            pair.append(max(-32768,min(32767,mixed)))
        expected.append(struct.pack('<hh',*pair))
    for ch in range(6):reg(ch,4,223);reg(ch,5,255);reg(ch,6,(ch*7)%32)
    for i in range(96):
        ch=i%6;master=(i*37)&255;commands.append(f'{master} BALANCE !')
        reg(ch,4,192+(i%32));reg(ch,5,(i*19)&255);reg(ch,6,(i*11)%32)
        sample();sample()
    master=255;commands.append('255 BALANCE !')
    for ch in range(6):reg(ch,4,223);reg(ch,5,255)
    sample();sample()
    levels[15]=29;commands.append('29 BALANCE-LEVEL 15 CELLS + !');sample();sample()
    levels[15]=31;commands.append('31 BALANCE-LEVEL 15 CELLS + !');sample();sample()
    gains[0]=7000;commands.append('7000 ATTENUATION !');sample();sample()
    # The following callback changes a live key after the old cache was primed.
    commands += [': GC-CHANGE 0 PCM-SIZE ! 240 BALANCE ! 193 0 4 PSG! 31 0 6 PSG! ;',
                 "PCM-CAPACITY PCM-SIZE ! ' GC-CHANGE IS PCM-FULL"]
    # A full buffer callback discards the previous stream. Save that prefix first.
    split=len(expected)
    commands.insert(len(commands)-2,'GC-SAVE 0 PCM-SIZE !')
    master=240;regs[0][4]=193;regs[0][6]=31;sample();sample()
    commands += [': GC-RESET PSG-RESET 255 BALANCE ! 223 0 4 PSG! 255 0 5 PSG! 0 0 6 PSG! ;',
                 'GC-SAVE 0 PCM-SIZE !', "PCM-CAPACITY PCM-SIZE ! ' GC-RESET IS PCM-FULL"]
    split2=len(expected);regs=[[0]*8 for _ in range(6)];master=255
    regs[0][4]=223;regs[0][5]=255;regs[0][6]=0;sample();sample()
    commands += ['GC-SAVE 0 PCM-SIZE !', ': GC-FAIL -4781 THROW ;',
                 "PCM-CAPACITY PCM-SIZE ! ' GC-FAIL IS PCM-FULL",
                 ": GC-THROW ['] SAMPLE CATCH -4781 <> IF -4881 THROW THEN ; GC-THROW"]
    wanted=b''.join(expected);results={};report={'sample_frames':len(expected),'gain_cache':args.gain_cache,'callback_segments':[split,split2-split,len(expected)-split2],'variants':{}}
    for label,source in [('before',args.baseline/'emu/pce/psg.fs'),('after',args.candidate/'emu/pce/psg.fs')]:
        folder=out/label;folder.mkdir(exist_ok=True)
        code=source.read_bytes();frozen=folder/'psg.fs';frozen.write_bytes(code);pcm=folder/'sound.pcm'
        driver=folder/'run.fs'
        text=f'VOCABULARY PCE ALSO PCE DEFINITIONS S" {frozen}" INCLUDED\nPSG-RESET\n'
        if label=='after':text+=f'{args.gain_cache} PSG-GAIN-CACHE !\n'
        text+=f'S" {pcm}" W/O BIN CREATE-FILE THROW CONSTANT GC-FD\n'
        text+=': GC-SAVE PCM-DATA PCM-SIZE @ GC-FD WRITE-FILE THROW ;\n'
        text+='\n'.join(commands)+'\nGC-FD CLOSE-FILE THROW\n'
        text+='DEPTH . [DEFINED] PSG-GAIN-HITS [IF] PSG-GAIN-HITS @ . PSG-GAIN-MISSES @ . [ELSE] 0 . 0 . [THEN] BYE\n'
        driver.write_text(text)
        run=subprocess.run([args.sigma,str(driver)],capture_output=True,text=True,timeout=30)
        (folder/'stdout.txt').write_text(run.stdout+run.stderr)
        fields=run.stdout.split()
        if run.returncode or len(fields)!=3 or fields[0]!='0':raise RuntimeError(run.stdout+run.stderr)
        if label=='after' and args.gain_cache and min(map(int,fields[1:]))<=0:raise AssertionError('cache hit/miss not covered after RESET')
        data=pcm.read_bytes()
        if data!=wanted:raise AssertionError((label,'independent raw/callback PCM mismatch',len(data),len(wanted)))
        results[label]=data;report['variants'][label]={'source_sha256':hashlib.sha256(code).hexdigest(),'pcm_sha256':hashlib.sha256(data).hexdigest(),'hits_after_reset':int(fields[1]),'misses_after_reset':int(fields[2])}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(expected),'gain frames matched: raw registers/tables, live lookup, callback mutations, RESET and THROW')


if __name__=='__main__':main()
