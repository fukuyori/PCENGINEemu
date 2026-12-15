#!/usr/bin/env python3
"""Original wait-loop fixtures: scalar equivalence, with optional real acceleration coverage."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REVISION = '081f4ae5eab91c4723f08cba858d837acb776099'
spec = importlib.util.spec_from_file_location('event_batching', ROOT/'tests/event-batching.py')
eb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eb)
EXTRA = [('ROM', 16384), ('OPEN-BUS', 8192), ('SD-HEADER', 80), ('SD-ENTRIES', 1536),
         ('SC-HEADERS', 176), ('SC-ENTRIES', 3072), ('SC-WORDS', 1024), ('SC-MASKS', 256)]
OBSERVATIONS = ['WL-CB-A', 'WL-CB-X', 'WL-CB-Y', 'WL-CB-P', 'WL-CB-TRANSFER',
                'WL-CB-OPCODE', 'WL-CB-FAST', 'WL-CB-STEP-START', 'WL-CB-CLOCKED']
PRELUDE = r'''
VARIABLE WL-CB-A VARIABLE WL-CB-X VARIABLE WL-CB-Y VARIABLE WL-CB-P
VARIABLE WL-CB-TRANSFER VARIABLE WL-CB-OPCODE VARIABLE WL-CB-FAST
VARIABLE WL-CB-STEP-START VARIABLE WL-CB-CLOCKED
: WL-NOTE
 EB-NOTE-CALLBACK A @ WL-CB-A ! X @ WL-CB-X ! Y @ WL-CB-Y ! P @ WL-CB-P !
 TRANSFER @ WL-CB-TRANSFER ! OPCODE @ WL-CB-OPCODE ! FAST @ WL-CB-FAST !
 STEP-START @ WL-CB-STEP-START ! CLOCKED-CYCLES @ WL-CB-CLOCKED ! ;
: WL-SOUND
 0 0 PSG-WRITE 255 1 PSG-WRITE 0 4 PSG-WRITE
 32 0 DO I 6 PSG-WRITE LOOP
 64 2 PSG-WRITE 0 3 PSG-WRITE 255 5 PSG-WRITE 159 4 PSG-WRITE ;
VARIABLE WL-PCM-FD
: WL-ASSERT 0= IF -4880 THROW THEN ;
: WL-DRAIN PCM-DATA PCM-SIZE @ WL-PCM-FD @ WRITE-FILE THROW 0 PCM-SIZE ! ;
: WL-SINK WL-NOTE WL-DRAIN ;
: WL-FAIL WL-NOTE -4781 THROW ;
: WL-PC WL-NOTE WL-DRAIN $E020 PC ! ;
: WL-MPR WL-NOTE WL-DRAIN 1 MPR 7 + C! ;
: WL-CODE
 WL-NOTE WL-DRAIN $4C ROM C! $20 ROM 1+ C! $E0 ROM 2 + C! ;
: WL-MAP WL-NOTE WL-DRAIN 8192 ROM-SIZE ! MAP-CART ;
: WL-RESET WL-NOTE WL-DRAIN RESET EB-EXPECT-HOOKS ;
: WL-NEST
 WL-NOTE WL-DRAIN EB-CALLBACKS @ 1 = IF RUN-FRAME THEN EB-CHECK-HOOKS ;
: WL-STEP WL-NOTE WL-DRAIN MACHINE-STEP EB-CHECK-HOOKS ;
: WL-POLL-OP 1 X +! OP-AD ;
: WL-POLL-OPS WL-NOTE WL-DRAIN ['] WL-POLL-OP OPS $AD CELLS + ! ;
: WL-POLL-TIMES WL-NOTE WL-DRAIN 6 TIMES $AD CELLS + ! ;
: WL-POLL-STATUS WL-NOTE WL-DRAIN 32 VSTATUS ! VIRQ-UPDATE ;
: WL-POLL-CODE WL-NOTE WL-DRAIN $21 ROM 4 + C! ;
: WL-POLL-PC WL-NOTE WL-DRAIN $E040 PC ! ;
: WL-BRA-OP 1 X +! OP-80 ;
: WL-OPS WL-NOTE WL-DRAIN ['] WL-BRA-OP OPS $80 CELLS + ! ;
: WL-TIMES WL-NOTE WL-DRAIN 3 TIMES $80 CELLS + ! ;
: WL-FT WL-NOTE WL-DRAIN P @ FT OR P ! 99 TRANSFER ! ;
: WL-POINTER
 WL-NOTE WL-DRAIN $E8 RAM C! $80 RAM 1+ C! $FD RAM 2 + C!
 RAM READ-BANKS ! RAM WRITE-BANKS ! ;
: WL-REBIND
 WL-NOTE WL-DRAIN ['] EB-OBS-IO@ IS IO@ ['] EB-OBS-IO! IS IO!
 ['] EB-BLOCK-TICK IS BLOCK-TICK ['] WL-SINK IS PCM-FULL EB-EXPECT-HOOKS ;
: WL-REBIND-FAIL
 WL-NOTE WL-DRAIN ['] EB-OBS-IO@ IS IO@ ['] EB-OBS-IO! IS IO!
 ['] EB-BLOCK-TICK IS BLOCK-TICK ['] WL-SINK IS PCM-FULL
 EB-EXPECT-HOOKS -4783 THROW ;
: WL-CODE-IO { port -- byte }
 EB-OBSERVE port 8191 AND CASE 0 OF $80 ENDOF 1 OF $FE ENDOF $EA SWAP ENDCASE ;
'''


def rom_image(prefix=b'\x80\xfe'):
    bank = bytearray([0xEA]*8192)
    bank[:len(prefix)] = prefix
    bank[0x20:0x22] = b'\x80\xfe'; bank[0x24:0x26] = b'\x80\xfe'
    bank[0x100:0x103] = b'\xe6\x10\x40'  # IRQ: INC RAM $10, RTI.
    for pos in range(0x1FF6, 0x1FFE, 2):
        bank[pos:pos+2] = b'\x00\xe1'
    bank[0x1FFE:] = b'\x00\xe0'
    second = bytearray(bank); second[:3] = b'\xe8\x80\xfd'
    return bank+second


def scenarios():
    frame = '4 0 DO RUN-FRAME EB-SAVE WL-DRAIN LOOP MACHINE-STEP EB-SAVE'
    trap = "['] RUN-FRAME CATCH EB-RESULT ! EB-SAVE"
    base = '1 FAST ! '
    capacity = '200 LINE-CLOCK ! 3 SCROLL-LATCHED ! PCM-CAPACITY PCM-SIZE ! '
    cases = []
    def add(name, setup='', body=frame, image=None, coverage='optional'):
        cases.append((name, image if image is not None else rom_image(), setup, body, coverage))
    for name, setup, prefix in [('bra-fast', '1 FAST !', b'\x80\xfe'),
                                ('bra-slow', '0 FAST !', b'\x80\xfe'),
                                ('bra-csh', '0 FAST !', b'\xd4\x80\xfe'),
                                ('bra-csl', '1 FAST !', b'\x54\x80\xfe')]:
        add(name, setup, image=rom_image(prefix), coverage='required')
    page = rom_image(); page[0x1FFF] = 0x80; page[8192] = 0xFE
    add('bra-page-split', base+'0 MPR 6 + C! 1 MPR 7 + C! $DFFF PC !', image=page, coverage='required')
    wrap = rom_image(); wrap[0x1FFF] = 0x80; wrap[0] = 0xFE
    add('bra-pc-wrap', base+'0 MPR C! 0 MPR 7 + C! $FFFF PC !', image=wrap, coverage='required')
    add('bra-ft-first-steady', base+'FT FI OR P !',
        'MACHINE-STEP EB-SAVE TRANSFER @ FT = WL-ASSERT P @ FT AND 0= WL-ASSERT '
        'CYCLES @ 4 = WL-ASSERT OPCODE @ $80 = WL-ASSERT '
        'MACHINE-STEP EB-SAVE TRANSFER @ 0= WL-ASSERT CYCLES @ 8 = WL-ASSERT', coverage='forbidden')
    add('bra-fast-ft', base+'FT FI OR P !', coverage='required')
    add('bra-ft-first-sample', base+'FT FI OR P ! '+capacity+
        "21477270 48000 6 * - SAMPLE-CLOCK ! ' WL-SINK IS PCM-FULL")
    add('bra-timer-irq', base+'0 P ! 0 0 TIMER-WRITE 1 1 TIMER-WRITE')
    add('bra-timer-masked', base+'FI P ! 0 0 TIMER-WRITE 1 1 TIMER-WRITE')
    add('bra-vdc-irq', base+'0 P ! 4 VSTATUS ! VIRQ-UPDATE')
    map_rom = rom_image(b'\xe8\x80\xfd'); map_rom[8192:8194] = b'\x80\xfe'
    for name, sink in [('sample-callback', 'WL-SINK'), ('callback-pc', 'WL-PC'),
                       ('callback-mpr', 'WL-MPR'), ('callback-code', 'WL-CODE'),
                       ('callback-rom-size', 'WL-MAP'), ('callback-reset', 'WL-RESET'),
                       ('callback-ops', 'WL-OPS'), ('callback-times', 'WL-TIMES'),
                       ('callback-ft', 'WL-FT'), ('callback-pointer', 'WL-POINTER'),
                       ('callback-rebind', 'WL-REBIND'),
                       ('nested-frame', 'WL-NEST'), ('public-step-callback', 'WL-STEP')]:
        add('bra-'+name, base+capacity+f"' {sink} IS PCM-FULL"+
            (' 1 MPR 7 + C!' if name == 'callback-rom-size' else ''),
            image=map_rom if name == 'callback-rom-size' else None,
            coverage='required' if name in {'callback-ops', 'callback-times', 'callback-ft',
                                            'callback-pointer', 'callback-rebind'} else 'optional')
    add('bra-pcm-throw', base+capacity+"' WL-FAIL IS PCM-FULL", trap)
    add('bra-rebind-throw', base+capacity+"' WL-REBIND-FAIL IS PCM-FULL", trap)
    add('bra-foreign-io', base+"' EB-OBS-IO@ IS IO@ ' EB-OBS-IO! IS IO!", coverage='forbidden')
    add('bra-foreign-block', base+"' EB-BLOCK-TICK IS BLOCK-TICK", coverage='forbidden')
    add('bra-ops-replaced', base+"' WL-BRA-OP OPS $80 CELLS + !", coverage='forbidden')
    add('bra-times-replaced', base+'3 TIMES $80 CELLS + !', coverage='forbidden')
    add('bra-ram-code', base+'$80 RAM C! $FE RAM 1+ C! 248 MPR 7 + C!', coverage='forbidden')
    add('bra-foreign-read-pointer', base+'$80 RAM C! $FE RAM 1+ C! RAM READ-BANKS ! 0 WRITE-BANKS !', coverage='forbidden')
    add('bra-open-bus-code', base+'$80 OPEN-BUS C! $FE OPEN-BUS 1+ C! 128 MPR 7 + C!', coverage='forbidden')
    add('bra-io-code', base+"255 MPR 7 + C! ' WL-CODE-IO IS IO@", coverage='forbidden')
    add('public-zero', base+'7 VRAM-CLOCK ! 100 LINE-CLOCK ! 2 CCONTROL !',
        '0 DEVICE-TICK EB-SAVE MACHINE-STEP EB-SAVE 0 DEVICE-TICK EB-SAVE', coverage='forbidden')
    # LDA SR / AND #$20 / BEQ back. Unlike BRA, SR reads acknowledge IRQ flags.
    poll = rom_image(b'\xad\x00\x00\x29\x20\xf0\xf9\x80\xfe')
    add('poll-vblank', base+'255 MPR C! 8 5 REG!', image=poll)
    add('poll-latched-ack', base+'255 MPR C! 32 VSTATUS ! VIRQ-UPDATE', image=poll)
    add('poll-busy', base+'255 MPR C! -1 CPU-WRITE-PENDING ! 21 CPU-WRITE-LEFT !', image=poll)
    add('poll-transient-sat', base+'255 MPR C! 3 SCROLL-LATCHED ! SAT-DMA',
        image=poll, coverage='retry-required')
    add('poll-transient-write', base+'255 MPR C! 3 SCROLL-LATCHED ! '
        '-1 CPU-WRITE-PENDING ! 21 CPU-WRITE-LEFT !', image=poll, coverage='retry-required')
    add('poll-public-flags-wait', base+'255 MPR C! $20 VSTATUS ! VIRQ-UPDATE',
        'MACHINE-STEP EB-SAVE A @ $20 = WL-ASSERT VSTATUS @ 0= WL-ASSERT '
        'CYCLES @ 6 = WL-ASSERT MASTER-CLOCK @ 18 = WL-ASSERT '
        'MACHINE-STEP EB-SAVE P @ FZ AND 0= WL-ASSERT '
        'MACHINE-STEP EB-SAVE PC @ $E007 = WL-ASSERT', image=poll, coverage='forbidden')
    add('poll-public-zero-cycle', base+'255 MPR C!',
        'MACHINE-STEP EB-SAVE CYCLES @ 6 = WL-ASSERT STEP-START @ 0= WL-ASSERT '
        'CLOCKED-CYCLES @ 6 = WL-ASSERT A @ 0= WL-ASSERT '
        'MACHINE-STEP EB-SAVE CYCLES @ 8 = WL-ASSERT STEP-START @ 6 = WL-ASSERT '
        'CLOCKED-CYCLES @ 0= WL-ASSERT '
        'MACHINE-STEP EB-SAVE CYCLES @ 12 = WL-ASSERT STEP-START @ 8 = WL-ASSERT '
        'PC @ $E000 = WL-ASSERT OPCODE @ $F0 = WL-ASSERT TRANSFER @ 0= WL-ASSERT',
        image=poll, coverage='forbidden')
    bne = rom_image(b'\xad\x00\x00\x29\x20\xd0\xf9\x80\xfe')
    add('poll-bne-ack-fallthrough', base+'255 MPR C! 32 VSTATUS ! VIRQ-UPDATE',
        '6 0 DO MACHINE-STEP EB-SAVE LOOP PC @ $E007 = WL-ASSERT '
        'CYCLES @ 22 = WL-ASSERT VSTATUS @ 0= WL-ASSERT', image=bne, coverage='forbidden')
    for name, extra in [('quiet-fast', '1 FAST !'), ('quiet-slow', '0 FAST !'),
                        ('prefix-and', '$E003 PC ! 0 A !'),
                        ('prefix-beq', '$E005 PC ! FZ P !'),
                        ('timer-masked', 'FI P ! 0 0 TIMER-WRITE 1 1 TIMER-WRITE'),
                        ('timer-unmasked', '0 P ! 0 0 TIMER-WRITE 1 1 TIMER-WRITE')]:
        add('poll-'+name, base+'255 MPR C! '+extra, image=poll, coverage='poll-required')
    add('poll-prefix-and-fallthrough', base+'255 MPR C! $E003 PC ! 255 A !', image=poll, coverage='poll-forbidden')
    for name, extra in [('ft-first', 'FT FI OR P !'), ('transfer-first', 'FT TRANSFER !')]:
        add('poll-'+name, base+'255 MPR C! '+extra, image=poll)
    for name, sink in [('callback-status', 'WL-POLL-STATUS'),
                       ('callback-code', 'WL-POLL-CODE'), ('callback-other-loop', 'WL-POLL-PC'),
                       ('callback-ops', 'WL-POLL-OPS'), ('callback-times', 'WL-POLL-TIMES'),
                       ('callback-mpr', 'WL-MPR'), ('callback-pointer', 'WL-POINTER'),
                       ('callback-ft', 'WL-FT'), ('callback-rebind', 'WL-REBIND'),
                       ('callback-reset', 'WL-RESET'), ('nested-frame', 'WL-NEST'),
                       ('public-step-callback', 'WL-STEP'), ('sample-callback', 'WL-SINK')]:
        image = bytearray(poll); image[0x40:0x47] = image[:7]
        add('poll-'+name, base+'255 MPR C! '+capacity+f"' {sink} IS PCM-FULL",
            image=image, coverage='optional' if name == 'callback-reset' else 'poll-required')
    for name, sink in [('pcm-throw', 'WL-FAIL'), ('rebind-throw', 'WL-REBIND-FAIL')]:
        add('poll-'+name, base+'255 MPR C! '+capacity+f"' {sink} IS PCM-FULL",
            trap, image=poll, coverage='poll-required')
    for name, extra in [('foreign-io', "' EB-OBS-IO@ IS IO@"),
                        ('foreign-block', "' EB-BLOCK-TICK IS BLOCK-TICK"),
                        ('ops-replaced', "' WL-POLL-OP OPS $AD CELLS + !"),
                        ('times-replaced', '6 TIMES $AD CELLS + !'),
                        ('ram-code', 'ROM RAM 7 MOVE 248 MPR 7 + C!'),
                        ('foreign-pointer', 'ROM RAM 7 MOVE RAM READ-BANKS ! 0 WRITE-BANKS !'),
                        ('bad-status-map', '0 MPR C!')]:
        add('poll-'+name, base+'255 MPR C! '+extra, image=poll, coverage='poll-forbidden')
    pagepoll = bytearray(poll)
    pagepoll[8190:8192] = poll[:2]; pagepoll[8192:8197] = poll[2:7]
    add('poll-page-split', base+'255 MPR C! 0 MPR 6 + C! 1 MPR 7 + C! $DFFE PC !',
        image=pagepoll, coverage='poll-required')
    wrappoll = bytearray(poll)
    wrappoll[8188:8192] = b'\xad\x00\x20\x29'; wrappoll[8192:8195] = b'\x20\xf0\xf9'
    add('poll-pc-wrap', base+'1 MPR C! 255 MPR 1+ C! 0 MPR 7 + C! $FFFC PC !',
        image=wrappoll, coverage='poll-required')
    add('poll-vblank-unmasked', base+'255 MPR C! 0 P ! 8 5 REG!', image=poll, coverage='poll-required')
    for cycles in (5, 6, 8, 12):
        add('poll-sample-boundary-'+str(cycles), base+'255 MPR C! '+capacity+
            f"21477270 48000 {cycles} 3 * * - SAMPLE-CLOCK ! ' WL-SINK IS PCM-FULL",
            image=poll, coverage='poll-required')
    # A Pong-like RNG/wait loop: its RAM writes must not be replaced by a quiet wait.
    add('ram-side-effect-loop', base, image=rom_image(b'\xe6\x10\x80\xfc'), coverage='forbidden')
    return cases


def freeze_revision(target):
    if target.exists():
        shutil.rmtree(target)
    paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', REVISION, 'emu/pce'], cwd=ROOT, text=True).splitlines()
    for name in paths:
        path = target/name; path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(subprocess.check_output(['git', 'show', REVISION+':'+name], cwd=ROOT))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', type=Path, help='default: extract fixed '+REVISION)
    p.add_argument('--candidate', type=Path, default=ROOT)
    p.add_argument('--mode', choices=['auto', 'scalar', 'batch', 'all'], default='all')
    p.add_argument('--wait-engine', choices=['auto', 'off', 'force'], default='auto')
    p.add_argument('--poll-engine', choices=['auto', 'off', 'force'], default='off')
    p.add_argument('--require-poll-acceleration', action='store_true')
    p.add_argument('--poll-retry', action='store_true')
    p.add_argument('--video-erase', action='store_true')
    p.add_argument('--gain-cache', action='store_true')
    p.add_argument('--require-acceleration', action='store_true', help='require real BRA bulk entries for eligible cases')
    p.add_argument('--case', action='append', help='run only named case(s)')
    p.add_argument('--sigma', default='sigma')
    p.add_argument('--output', type=Path, default=ROOT/'build/wait-loops')
    args = p.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    baseline = args.baseline.resolve() if args.baseline else out/'baseline'
    if not args.baseline:
        freeze_revision(baseline)
    candidate = out/'candidate'
    if candidate.exists():
        shutil.rmtree(candidate)
    expected = eb.source_hashes(args.candidate.resolve())
    shutil.copytree(args.candidate.resolve()/'emu/pce', candidate/'emu/pce')
    if expected != eb.source_hashes(candidate) or expected != eb.source_hashes(args.candidate.resolve()):
        raise RuntimeError('candidate changed while freezing')
    eb.ARRAYS = eb.ARRAYS + EXTRA
    variables = [n for n in eb.scalars(baseline) if not n.startswith(('WAIT-', 'POLL-', 'SPIN-'))] + eb.EXTRA + OBSERVATIONS
    record_size = len(variables)*8+sum(size for _, size in eb.ARRAYS)
    report = {'baseline_revision': REVISION if not args.baseline else None,
              'source_sha256': {'scalar': eb.source_hashes(baseline), 'candidate': expected},
              'scope': 'digital state/callback/PCM equivalence; diagnostic counters separately prove selected acceleration coverage',
              'require_acceleration': args.require_acceleration,
              'require_poll_acceleration': args.require_poll_acceleration,
              'poll_retry': args.poll_retry,
              'video_erase': args.video_erase, 'gain_cache': args.gain_cache,
              'pcm_scope': 'full emitted stream; callback fixtures explicitly prefill 65536 zero bytes to trigger early callbacks',
              'scalar_fields': variables,
              'arrays': eb.ARRAYS, 'cases': []}
    selected = [case for case in scenarios() if not args.case or case[0] in args.case]
    if not selected or args.case and set(args.case)-{case[0] for case in selected}:
        p.error('unknown or empty case selection')
    modes = [('auto', 0), ('batch', 2)] if args.mode == 'all' else [(args.mode, {'auto': 0, 'scalar': 1, 'batch': 2}[args.mode])]
    for mode_name, mode in modes:
        for name, rom, setup, body, coverage in selected:
            results = {}; diagnostics = {}
            for label, source, engine in [('scalar', baseline, 1), ('candidate', candidate, mode)]:
                folder = out/(name+'-'+mode_name+'-'+label)
                if folder.exists():
                    shutil.rmtree(folder)
                shutil.copytree(source/'emu/pce', folder/'emu/pce')
                image = folder/'test.pce'; image.write_bytes(rom)
                state, pcm = folder/'state.bin', folder/'pcm.bin'
                wait_mode = {'auto': 0, 'off': 1, 'force': 2}[args.wait_engine] if label == 'candidate' else 1
                poll_mode = {'auto': 0, 'off': 1, 'force': 2}[args.poll_engine] if label == 'candidate' else 1
                prepare = (f'S" {pcm}" W/O BIN CREATE-FILE THROW WL-PCM-FD ! '
                           f'[DEFINED] WAIT-ENGINE [IF] {wait_mode} WAIT-ENGINE ! [THEN] '
                           f'[DEFINED] POLL-ENGINE [IF] {poll_mode} POLL-ENGINE ! [THEN] '
                           f'[DEFINED] SPIN-ENGINE [IF] {0 if label == "candidate" else 1} SPIN-ENGINE ! [THEN] '
                           f'[DEFINED] POLL-RETRY [IF] {int(args.poll_retry and label == "candidate")} POLL-RETRY ! [THEN] '
                           f'[DEFINED] VIDEO-ERASE [IF] {int(args.video_erase and label == "candidate")} VIDEO-ERASE ! [THEN] '
                           f'[DEFINED] PSG-GAIN-CACHE [IF] {int(args.gain_cache and label == "candidate")} PSG-GAIN-CACHE ! [THEN] '
                           "' WL-SINK IS PCM-FULL WL-SOUND "+setup)
                finish = (' WL-DRAIN WL-PCM-FD @ CLOSE-FILE THROW '
                          '[DEFINED] WAIT-BRA-BULKS [IF] WAIT-BRA-BULKS @ . WAIT-BRA-INSTRUCTIONS @ . '
                          'WAIT-ENTRIES @ . [ELSE] 0 . 0 . 0 . [THEN] '
                          '[DEFINED] POLL-BULKS [IF] POLL-BULKS @ . POLL-ITERATIONS @ . '
                          'POLL-ENTRIES @ . [ELSE] 0 . 0 . 0 . [THEN] ')
                script = eb.driver(image, state, variables, prepare, body+finish, engine, True)
                script = script.replace(eb.PRELUDE, eb.PRELUDE+PRELUDE)
                driver = folder/'driver.fs'; driver.write_text(script)
                run = subprocess.run([args.sigma, str(driver)], cwd=folder, capture_output=True, text=True, timeout=60)
                (folder/'stdout.txt').write_text(run.stdout+run.stderr)
                words = run.stdout.split()
                if run.returncode or len(words) != 11 or words[-1] != '0':
                    raise RuntimeError(name+' '+label+'\n'+run.stdout+run.stderr)
                diagnostics[label] = dict(zip(['bra_bulks', 'bra_instructions', 'wait_entries',
                                              'poll_bulks', 'poll_iterations', 'poll_entries',
                                              'batch_entries', 'probe_entries', 'scalar_entries', 'last_engine'], map(int, words[:-1])))
                data = state.read_bytes()
                if not data or len(data) % record_size:
                    raise AssertionError((name, label, 'snapshot size', len(data), record_size))
                results[label] = (data, pcm.read_bytes())
            if results['scalar'] != results['candidate']:
                for kind, a, b in zip(['state', 'PCM stream'], results['scalar'], results['candidate']):
                    if a != b:
                        at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                        offset = at % record_size
                        field = variables[offset//8] if kind == 'state' and offset < len(variables)*8 else 'memory/stream'
                        raise AssertionError(f'{name}/{mode_name}: {kind} {field} byte {at} differs')
            bulks = diagnostics['candidate']['bra_bulks']
            poll_bulks = diagnostics['candidate']['poll_bulks']
            if mode in (1, 2) and diagnostics['candidate']['poll_entries']:
                raise AssertionError(name+': forced frame engine must override POLL entry')
            if mode in (1, 2) and poll_bulks:
                raise AssertionError(name+': forced BATCH must override POLL acceleration')
            if args.require_poll_acceleration and mode == 0 and coverage == 'poll-required' and poll_bulks < 1:
                raise AssertionError(name+': eligible poll was not accelerated')
            if args.poll_retry and args.require_poll_acceleration and mode == 0 and coverage == 'retry-required' and poll_bulks < 1:
                raise AssertionError(name+': transient busy never reached poll acceleration')
            if coverage in ('forbidden', 'poll-forbidden') and poll_bulks:
                raise AssertionError(name+': forbidden fixture entered poll acceleration')
            if mode == 2 and bulks:
                raise AssertionError(name+': forced BATCH must take precedence over WAIT acceleration')
            if args.require_acceleration and mode == 0 and coverage == 'required' and bulks < 1:
                raise AssertionError(name+': eligible BRA was not accelerated')
            if coverage == 'forbidden' and bulks:
                raise AssertionError(name+': forbidden fixture entered BRA bulk acceleration')
            data, pcm = results['scalar']
            report['cases'].append({'name': name, 'mode': mode_name, 'coverage': coverage,
                                    'snapshots': len(data)//record_size, 'diagnostics': diagnostics,
                                    'state_sha256': hashlib.sha256(data).hexdigest(),
                                    'pcm_bytes': len(pcm), 'pcm_sha256': hashlib.sha256(pcm).hexdigest(),
                                    'rom_sha256': hashlib.sha256(rom).hexdigest(),
                                    'callback_prefill_bytes': 65536 if 'PCM-CAPACITY PCM-SIZE !' in setup else 0,
                                    'observations': [{field: int.from_bytes(
                                        data[base+variables.index(field)*8:base+variables.index(field)*8+8],
                                        'little', signed=True) for field in eb.EXTRA+OBSERVATIONS}
                                        for base in range(0, len(data), record_size)]})
            print(mode_name, name, 'state/callback/PCM identical', flush=True)
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(len(report['cases']), 'comparisons passed; real acceleration required:', args.require_acceleration)


if __name__ == '__main__':
    main()
