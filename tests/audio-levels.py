#!/usr/bin/env python3
"""Independent adopted digital gain/DC/point-sampling contracts; no analog capture."""
import argparse
from decimal import Decimal, localcontext, ROUND_HALF_UP
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
ROOT = Path(__file__).resolve().parents[1]
MASTER, RATE = 21477270, 48000


def level(n):
    return 0 if n == 0 else 16 if n == 8 else 2*n+1


def gain(attenuation):
    if attenuation >= 31:
        return 0
    with localcontext() as ctx:
        ctx.prec = 60
        return int((Decimal(8192)*Decimal(10)**(-Decimal(3)*attenuation/40)).to_integral_value(rounding=ROUND_HALF_UP))


def digital(raw, volume=31, master=255, balance=255, on=True):
    output = []
    for shift in (4, 0):
        attenuation = 31-volume + 31-level(master >> shift & 15) + 31-level(balance >> shift & 15)
        output.append((raw-16)*gain(attenuation)//32 if on else 0)
    return tuple(output)


def metrics(values):
    mean = sum(values)/len(values)
    return {'minimum': min(values), 'maximum': max(values), 'mean_DC': mean,
            'rms_AC': math.sqrt(sum((x-mean)**2 for x in values)/len(values))}


def pack(frames):
    return b''.join(struct.pack('<hh', *frame) for frame in frames)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--output', type=Path, default=ROOT/'build/audio-levels')
    parser.add_argument('--gain-cache', action='store_true')
    parser.add_argument('--psg',type=Path,default=ROOT/'emu/pce/psg.fs')
    args = parser.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    source = args.psg.read_bytes()
    frozen = out/'psg.fs'; frozen.write_bytes(source)
    code = ['VOCABULARY PCE ALSO PCE DEFINITIONS', f'S" {frozen}" INCLUDED',
            ': SAVE { name length -- } name length W/O BIN CREATE-FILE THROW { fd }',
            ' PCM-DATA PCM-SIZE @ fd WRITE-FILE THROW fd CLOSE-FILE THROW ;']
    if args.gain_cache: code.append('1 PSG-GAIN-CACHE !')
    cases = []
    def save(name, expected, detail):
        pcm = out/(name+'.pcm')
        code.append(f'S" {pcm}" SAVE')
        cases.append((name, pcm, expected, detail))
    dimensions = [('volume', range(32)), ('master-left', range(16)),
                  ('master-right', range(16)), ('channel-left', range(16)), ('channel-right', range(16))]
    sweep_table = []
    for name, values in dimensions:
        code.append('PSG-RESET')
        expected = []
        for value in values:
            volume = value if name == 'volume' else 31
            master = value*16+15 if name == 'master-left' else 240+value if name == 'master-right' else 255
            balance = value*16+15 if name == 'channel-left' else 240+value if name == 'channel-right' else 255
            pair = []
            for raw in (0, 16, 31):
                code += [f'{master} 1 PSG-WRITE {balance} 5 PSG-WRITE {192+volume} 4 PSG-WRITE',
                         f'{raw} 6 PSG-WRITE SAMPLE']
                sample = digital(raw, volume, master, balance); expected.append(sample); pair.append(sample)
            sweep_table.append({'dimension': name, 'setting': value, 'raw0_16_31': pair})
        save(name, expected, {'settings': len(list(values))})
    code.append('PSG-RESET')
    expected = []
    for volume in range(32):
        for channel, raw in ((0, 1), (1, 31)):
            code += [f'{channel} 0 PSG-WRITE 255 1 PSG-WRITE 255 5 PSG-WRITE',
                     f'{192+volume} 4 PSG-WRITE {raw} 6 PSG-WRITE']
        code.append('SAMPLE')
        a = digital(1, volume); b = digital(31, volume)
        expected.append(tuple(max(-32768, min(32767, x+y)) for x,y in zip(a,b)))
    save('round-before-mix', expected, {'purpose':'equal opposite DAC deltas retain per-channel floor rounding DC'})
    code.append('PSG-RESET')
    steps = [(0,31,True),(16,31,True),(31,31,True),(31,31,False),
             (31,31,True),(31,15,True),(16,15,True),(16,31,True)]
    expected = []; step_table = []
    for raw, volume, on in steps:
        code += [f'255 1 PSG-WRITE 255 5 PSG-WRITE {64+volume+(128 if on else 0)} 4 PSG-WRITE',
                 f'{raw} 6 PSG-WRITE', ': EMIT-STEP 256 0 DO SAMPLE LOOP ; EMIT-STEP']
        # Unique names avoid warnings from redefining helper words in one driver.
        code[-1] = code[-1].replace('EMIT-STEP', 'EMIT-STEP-'+str(len(step_table)))
        sample = digital(raw, volume, on=on)
        expected += [sample]*256
        step_table.append({'raw': raw, 'volume': volume, 'on': on, 'expected': sample,
                           'first_sample_after_write': len(expected)-256, 'settling_samples': 0})
    save('center-step', expected, {'steps': step_table})
    # Closed-form phase, independent of PSG-RUN/timer batching and existing Reference.
    wave = [round(16+15*math.sin(2*math.pi*i/32)) for i in range(32)]
    for period in (4, 8, 16, 64, 128, 512):
        code += ['PSG-RESET', '255 1 PSG-WRITE 255 5 PSG-WRITE']
        code += [f'{value} 6 PSG-WRITE' for value in wave]
        code += [f'{period & 255} 2 PSG-WRITE {period >> 8} 3 PSG-WRITE 159 4 PSG-WRITE']
        ticks = (4096*MASTER+RATE-1)//RATE
        code += [f'{ticks} AUDIO-TICK PSG-SYNC']
        expected = []
        for n in range(1, 4097):
            at = (n*MASTER+RATE-1)//RATE
            position = (at//6//period)%32
            expected.append(digital(wave[position]))
        frequency = MASTER/(6*32*period)
        alias = abs((frequency+RATE/2)%RATE-RATE/2)
        save('bandwidth-'+str(period), expected,
             {'period': period, 'master_ticks': ticks, 'samples': 4096,
              'oscillator_hz': frequency, 'folded_fundamental_hz': alias,
              'above_nyquist': frequency > RATE/2})
    code += [': CLEAN DEPTH IF -4893 THROW THEN ; CLEAN BYE']
    driver = out/'driver.fs'; driver.write_text('\n'.join(code)+'\n')
    run = subprocess.run([args.sigma,str(driver)],cwd=ROOT,capture_output=True,text=True,timeout=60)
    (out/'stdout.txt').write_text(run.stdout+run.stderr)
    if run.returncode:
        raise RuntimeError(run.stdout+run.stderr)
    report = {'scope':'adopted digital model; no physical chip/ADC/analog claims', 'gain_cache':args.gain_cache,
              'psg_sha256':hashlib.sha256(source).hexdigest(), 'driver_sha256':hashlib.sha256(driver.read_bytes()).hexdigest(),
              'master_hz':MASTER,'sample_rate':RATE,'sweep':sweep_table,'cases':[]}
    for name, pcm, expected, detail in cases:
        actual = pcm.read_bytes(); wanted = pack(expected)
        if actual != wanted:
            at = next((i for i,(a,b) in enumerate(zip(actual,wanted)) if a != b),min(len(actual),len(wanted)))
            raise AssertionError(f'{name}: PCM differs at frame {at//4}; {len(actual)} vs {len(wanted)} bytes')
        left, right = zip(*struct.iter_unpack('<hh',actual))
        item = {'name':name,'frames':len(expected),'sha256':hashlib.sha256(actual).hexdigest(),
                'left':metrics(left),'right':metrics(right),**detail}
        if name.startswith('bandwidth-'):
            f = item['folded_fundamental_hz']; mean = sum(left)/len(left)
            real = sum((x-mean)*math.cos(2*math.pi*f*n/RATE) for n,x in enumerate(left))
            imag = sum((x-mean)*math.sin(2*math.pi*f*n/RATE) for n,x in enumerate(left))
            item['projection_peak_at_folded_hz'] = 2*math.hypot(real,imag)/len(left)
        report['cases'].append(item)
        print(name,len(expected),'stereo frames independently matched')
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(sum(x['frames'] for x in report['cases']),'frames matched in',len(cases),'cases')

if __name__ == '__main__':
    main()
