#!/usr/bin/env python3
"""Optional native PCM error/lifecycle checks under a private Xvfb display."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def driver(output):
    rom = output / 'fixture.pce'
    return fr'''TRUE CONSTANT NO-PLAY-START
INCLUDE emu/pce/play.fs
ALSO GRAPHICS ALSO AUDIO ALSO PCE DEFINITIONS
VARIABLE CHECKS VARIABLE FAILURES VARIABLE ID VARIABLE INJECTED
: CHECK {{ got expected -- }} 1 CHECKS +! got expected <> IF
  1 FAILURES +! ." FAIL audio errors: " got . expected . CR THEN ;
: CLEAN
 AUDIO-HANDLE @ 0 CHECK WAV-FD @ 0 CHECK OPENED @ 0 CHECK
 WINDOW-OPEN? 0 CHECK ;
: OPEN-PCM SAMPLE-RATE 2 8192 PCM-OPEN 0 CHECK DUP 0> -1 CHECK ID ! ;
: REAL-API
 OPEN-PCM
 PCM-DATA 256 ERASE PCM-DATA 64 ID @ PCM-WRITE 0 CHECK 64 CHECK
 1 100 ID @ PCM-WAIT 0 CHECK -1 CHECK
 SAMPLE-RATE 2 8192 PCM-OPEN -528 CHECK 0 CHECK
 0 1000 ID @ PCM-STOP 0 CHECK -1 CHECK
 PCM-DATA 1 ID @ PCM-WRITE -534 CHECK 0 CHECK
 1 0 ID @ PCM-WAIT -534 CHECK 0 CHECK
 ID @ PCM-CLOSE 0 CHECK
 PCM-DATA 1 ID @ PCM-WRITE -521 CHECK 0 CHECK
 1 0 ID @ PCM-WAIT -521 CHECK 0 CHECK
 ID @ PCM-CLOSE -521 CHECK
 ." REAL-API stale write/wait/close = -521; stopped write/wait = -534" CR
 OPEN-PCM ID @ PCM-CLOSE 0 CHECK ;
REAL-API
." AUDIO-DEVICE " AUDIO? . CR
: STALE-CLEANUP
 OPEN-PCM ID @ AUDIO-HANDLE ! ID @ PCM-CLOSE 0 CHECK
 ['] HOST-CLOSE CATCH -521 CHECK CLEAN
 ['] HOST-CLOSE CATCH 0 CHECK ;
STALE-CLEANUP
S" {rom}" DUP ROM-LEN ! ROM-NAME SWAP MOVE
0 HEADLESS ! 0 MUTED ! 1 LIMIT ! 1 SCALE ! 0 PPM-LEN !
: WAVE-NAME {{ addr len -- }} len WAV-LEN ! addr WAV-NAME len MOVE ;
: STALE-WRITE {{ addr frames handle -- written ior }}
 1 INJECTED +! handle PCM-CLOSE 0 CHECK
 addr frames handle PCM-WRITE ;
: STALE-WAIT {{ space timeout handle -- flag ior }}
 1 INJECTED +! handle PCM-CLOSE 0 CHECK
 space timeout handle PCM-WAIT ;
: ZERO-WRITE ( addr frames handle -- written ior ) DROP 2DROP 0 0 ;
: PRIMARY-WRITE {{ addr frames handle -- written ior }}
 1 INJECTED +! handle PCM-CLOSE 0 CHECK 0 -4711 ;
: REAL-CLOSE-THEN-ERROR ( handle -- ior ) PCM-CLOSE 0 CHECK -4712 ;
: REAL-CLOSE-THEN-THROW ( handle -- ) PCM-CLOSE 0 CHECK -265 THROW ;
: RESTORE ['] PCM-WRITE IS HOST-PCM-WRITE ['] PCM-WAIT IS HOST-PCM-WAIT
 ['] PCM-CLOSE IS HOST-PCM-CLOSE ;
: RUN-CASES
 S" {output / 'write-error.wav'}" WAVE-NAME
 ['] STALE-WRITE IS HOST-PCM-WRITE
 ['] PCE-PLAY CATCH -521 CHECK CLEAN INJECTED @ 1 CHECK
 RESTORE S" {output / 'restart.wav'}" WAVE-NAME
 ['] PCE-PLAY CATCH 0 CHECK CLEAN FRAME# @ 1 CHECK
 S" {output / 'wait-error.wav'}" WAVE-NAME
 ['] ZERO-WRITE IS HOST-PCM-WRITE ['] STALE-WAIT IS HOST-PCM-WAIT
 ['] PCE-PLAY CATCH -521 CHECK CLEAN INJECTED @ 2 CHECK
 RESTORE S" {output / 'priority.wav'}" WAVE-NAME
 ['] PRIMARY-WRITE IS HOST-PCM-WRITE
 ['] PCE-PLAY CATCH -4711 CHECK CLEAN INJECTED @ 3 CHECK
 RESTORE S" {output / 'close-error.wav'}" WAVE-NAME
 ['] REAL-CLOSE-THEN-ERROR IS HOST-PCM-CLOSE
 ['] PCE-PLAY CATCH -4712 CHECK
 \ An unknown error retains the ID conservatively. Real API proves it stale.
 WAV-FD @ 0 CHECK OPENED @ 0 CHECK WINDOW-OPEN? 0 CHECK
 AUDIO-HANDLE @ 0> -1 CHECK
 RESTORE ['] HOST-CLOSE CATCH -521 CHECK CLEAN
 S" {output / 'close-throw.wav'}" WAVE-NAME
 ['] REAL-CLOSE-THEN-THROW IS HOST-PCM-CLOSE
 ['] PCE-PLAY CATCH -265 CHECK
 WAV-FD @ 0 CHECK OPENED @ 0 CHECK WINDOW-OPEN? 0 CHECK
 AUDIO-HANDLE @ 0> -1 CHECK
 RESTORE ['] HOST-CLOSE CATCH -521 CHECK CLEAN
 S" {output / 'final-restart.wav'}" WAVE-NAME
 ['] PCE-PLAY CATCH 0 CHECK CLEAN FRAME# @ 1 CHECK ;
RUN-CASES
DEPTH 0 CHECK
CHECKS @ . ." host audio error checks, " FAILURES @ . ." failures" CR
:NONAME FAILURES @ IF -4799 THROW THEN ; EXECUTE
." AUDIO-ERRORS-PASS" CR BYE
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--output', type=Path, default=ROOT / 'build/audio-errors')
    parser.add_argument('--inside-xvfb', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.inside_xvfb:
        if not shutil.which('xvfb-run'):
            parser.error('optional audio checks require xvfb-run')
        return subprocess.call(['xvfb-run', '-a', sys.executable, str(Path(__file__).resolve()),
                                '--inside-xvfb', '--sigma', args.sigma,
                                '--output', str(args.output.resolve())])
    output = args.output.resolve()
    if '"' in str(output) or '\n' in str(output):
        parser.error('output path must not contain quotes or newlines')
    output.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / 'tools'))
    from demo import make_demo
    (output / 'fixture.pce').write_bytes(make_demo())
    play_source = (ROOT / 'emu/pce/play.fs').read_text()
    fixed_guard = 'audio-error 0= audio-error -521 = OR IF 0 AUDIO-HANDLE ! THEN THEN'
    if play_source.count(fixed_guard) != 1:
        raise RuntimeError('HOST-CLOSE guard changed; review legacy reproduction before running')
    legacy_play = output / 'legacy-play.fs'
    legacy_play.write_text(play_source.replace(fixed_guard,
                           'audio-error 0= IF 0 AUDIO-HANDLE ! THEN THEN'))
    legacy_script = output / 'legacy-driver.fs'
    legacy_script.write_text(f'''TRUE CONSTANT NO-PLAY-START
S" {legacy_play}" INCLUDED
ALSO GRAPHICS ALSO AUDIO ALSO PCE DEFINITIONS
: CHECK <> IF -4799 THROW THEN ;
: LEGACY-REPRO
 SAMPLE-RATE 2 8192 PCM-OPEN 0 CHECK DUP AUDIO-HANDLE ! PCM-CLOSE 0 CHECK
 ['] HOST-CLOSE CATCH -521 CHECK AUDIO-HANDLE @ 0> -1 CHECK
 ['] PCE-PLAY CATCH -4707 CHECK ['] PCE-PLAY CATCH -4707 CHECK
 0 AUDIO-HANDLE ! SAMPLE-RATE 2 8192 PCM-OPEN 0 CHECK PCM-CLOSE 0 CHECK ;
LEGACY-REPRO
DEPTH 0 CHECK ." LEGACY-REPRO-PASS stale handle blocks two PCE-PLAY retries (-4707)" CR BYE
''')
    legacy_result = subprocess.run([args.sigma, str(legacy_script)], cwd=ROOT, text=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
    (output / 'legacy-sigma.log').write_text(legacy_result.stdout)
    if legacy_result.returncode or 'LEGACY-REPRO-PASS' not in legacy_result.stdout:
        raise RuntimeError('legacy reproduction failed:\n' + legacy_result.stdout)
    script = output / 'driver.fs'
    script.write_text(driver(output))
    play_hash = hashlib.sha256(play_source.encode()).hexdigest()
    result = subprocess.run([args.sigma, str(script)], cwd=ROOT, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
    (output / 'sigma.log').write_text(result.stdout)
    if result.returncode or 'AUDIO-ERRORS-PASS' not in result.stdout or 'Audio unavailable' in result.stdout:
        raise RuntimeError('native PCM checks did not pass:\n' + result.stdout)
    waves = {}
    for name in ['write-error', 'restart', 'wait-error', 'priority', 'close-error', 'close-throw', 'final-restart']:
        path = output / (name + '.wav')
        data = path.read_bytes()
        assert data[:4] == b'RIFF' and data[8:12] == b'WAVE', name
        assert struct.unpack_from('<I', data, 4)[0] == len(data) - 8, name
        assert data[36:40] == b'data', name
        assert struct.unpack_from('<I', data, 40)[0] == len(data) - 44 > 0, name
        waves[name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    device_match = re.search(r'AUDIO-DEVICE\s+(-?\d+)', result.stdout)
    if not device_match:
        raise RuntimeError('missing actual AUDIO? observation')
    sigma_path = Path(shutil.which(args.sigma) or args.sigma).resolve()
    report = {'play_sha256': play_hash,
              'sigma_sha256': hashlib.sha256(sigma_path.read_bytes()).hexdigest(),
              'audio_device': bool(int(device_match[1])),
              'checks': int(re.search(r'(\d+) host audio error checks', result.stdout)[1]),
              'legacy_reproduced': True, 'native_api': True,
              'stale_ior': -521, 'busy_ior': -528, 'stopped_ior': -534,
              'waves': waves, 'log': str(output / 'sigma.log')}
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(legacy_result.stdout.strip())
    print(result.stdout.strip())
    print('Seven WAV headers/data lengths verified; report:', output / 'report.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
