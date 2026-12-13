#!/usr/bin/env python3
"""Optional Linux/Xvfb keyboard and close-event integration checks (no xdotool)."""
import argparse
import ctypes as C
import ctypes.util
import json
import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


class ClientData(C.Union):
    _fields_ = [('b', C.c_char * 20), ('s', C.c_short * 10), ('l', C.c_long * 5)]


class ClientMessage(C.Structure):
    _fields_ = [('type', C.c_int), ('serial', C.c_ulong), ('send_event', C.c_int),
                ('display', C.c_void_p), ('window', C.c_ulong), ('message_type', C.c_ulong),
                ('format', C.c_int), ('data', ClientData)]


class Event(C.Union):
    _fields_ = [('client', ClientMessage), ('pad', C.c_long * 24)]


class X11:
    def __init__(self):
        self.x = C.CDLL(ctypes.util.find_library('X11') or 'libX11.so.6')
        self.xt = C.CDLL(ctypes.util.find_library('Xtst') or 'libXtst.so.6')
        signatures = {
            'XOpenDisplay': (C.c_void_p, [C.c_char_p]),
            'XCloseDisplay': (C.c_int, [C.c_void_p]),
            'XDefaultRootWindow': (C.c_ulong, [C.c_void_p]),
            'XQueryTree': (C.c_int, [C.c_void_p, C.c_ulong, C.POINTER(C.c_ulong), C.POINTER(C.c_ulong), C.POINTER(C.POINTER(C.c_ulong)), C.POINTER(C.c_uint)]),
            'XFetchName': (C.c_int, [C.c_void_p, C.c_ulong, C.POINTER(C.c_void_p)]),
            'XFree': (C.c_int, [C.c_void_p]),
            'XStringToKeysym': (C.c_ulong, [C.c_char_p]),
            'XKeysymToKeycode': (C.c_ubyte, [C.c_void_p, C.c_ulong]),
            'XSetInputFocus': (C.c_int, [C.c_void_p, C.c_ulong, C.c_int, C.c_ulong]),
            'XSync': (C.c_int, [C.c_void_p, C.c_int]),
            'XInternAtom': (C.c_ulong, [C.c_void_p, C.c_char_p, C.c_int]),
            'XSendEvent': (C.c_int, [C.c_void_p, C.c_ulong, C.c_int, C.c_long, C.POINTER(Event)]),
        }
        for name, (result, arguments) in signatures.items():
            fn = getattr(self.x, name); fn.restype = result; fn.argtypes = arguments
        self.xt.XTestFakeKeyEvent.argtypes = [C.c_void_p, C.c_uint, C.c_int, C.c_ulong]
        self.xt.XTestFakeKeyEvent.restype = C.c_int
        self.d = self.x.XOpenDisplay(None)
        if not self.d:
            raise RuntimeError('cannot open private Xvfb display')
        self.held = set()

    def find_window(self):
        root = self.x.XDefaultRootWindow(self.d)
        parent = C.c_ulong(); returned_root = C.c_ulong(); children = C.POINTER(C.c_ulong)(); count = C.c_uint()
        if not self.x.XQueryTree(self.d, root, C.byref(returned_root), C.byref(parent), C.byref(children), C.byref(count)):
            return None
        try:
            for index in range(count.value):
                name = C.c_void_p(); window = children[index]
                if self.x.XFetchName(self.d, window, C.byref(name)) and name.value:
                    try:
                        if C.string_at(name.value) == b'FORTH/Sigma graphics':
                            return window
                    finally:
                        self.x.XFree(name)
        finally:
            if children:
                self.x.XFree(children)
        return None

    def focus(self, window):
        self.x.XSetInputFocus(self.d, window, 2, 0)
        self.x.XSync(self.d, 0)

    def key(self, name, down):
        symbol = self.x.XStringToKeysym(name.encode())
        code = self.x.XKeysymToKeycode(self.d, symbol)
        if not code or not self.xt.XTestFakeKeyEvent(self.d, code, int(down), 0):
            raise RuntimeError('cannot inject ' + name)
        if down:
            self.held.add(name)
        else:
            self.held.discard(name)
        self.x.XSync(self.d, 0)

    def close_request(self, window):
        event = Event(); event.client.type = 33; event.client.send_event = 1
        event.client.display = self.d; event.client.window = window
        event.client.message_type = self.x.XInternAtom(self.d, b'WM_PROTOCOLS', 0)
        event.client.format = 32
        event.client.data.l[0] = self.x.XInternAtom(self.d, b'WM_DELETE_WINDOW', 0)
        if not self.x.XSendEvent(self.d, window, 0, 0, C.byref(event)):
            raise RuntimeError('cannot send WM_DELETE_WINDOW')
        self.x.XSync(self.d, 0)

    def close(self):
        for name in list(self.held):
            self.key(name, False)
        self.x.XCloseDisplay(self.d)


def wait_for(fn, message, process=None):
    end = time.monotonic() + 10
    while time.monotonic() < end:
        result = fn()
        if result:
            return result
        if process is not None and process.poll() is not None:
            raise RuntimeError(message + ': Sigma exited early')
        time.sleep(0.01)
    raise TimeoutError(message)


def status(path):
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None
    if len(raw) != 88:
        return None
    serial, buttons, stopped, opened, window, focused, frame, audio, escape, closes, last = struct.unpack('<11q', raw)
    if serial != last:
        return None
    return {'serial': serial, 'buttons': buttons, 'stopped': stopped, 'opened': opened,
            'window': window, 'focused': focused, 'frame': frame, 'audio': audio, 'escape_held': escape, 'close_count': closes}


def driver(folder, loop_mode, restart=False, prior_close=False):
    state_path = folder / 'state.bin'; go = folder / 'go'
    load = 'INCLUDE emu/pce/play.fs'
    if loop_mode:
        source = (ROOT / 'emu/pce/play.fs').read_text()
        if source.count('HOST-OPEN OPEN-WAVE') != 1:
            raise RuntimeError('PLAY-LOOP gate marker changed')
        gated = folder / 'play-gated.fs'
        gated.write_text(source.replace('HOST-OPEN OPEN-WAVE', 'HOST-OPEN INPUT-GATE OPEN-WAVE'))
        load = 'INCLUDE emu/pce/pce.fs ALSO PCE DEFINITIONS DEFER INPUT-GATE PREVIOUS DEFINITIONS\nS" ' + str(gated) + '" INCLUDED'
    text = '''TRUE CONSTANT NO-PLAY-START
''' + load + ''' ALSO GRAPHICS ALSO PCE DEFINITIONS
NEXT-ARG LOAD-ROM RESET 1 SCALE ! -1 MUTED ! 0 HEADLESS ! 0 STOPPED ! 1 LIMIT !
VARIABLE CAP-SERIAL CREATE CAP-STATUS 11 CELLS ALLOT
: CAP! CELLS CAP-STATUS + ! ;
: RECORD
 1 CAP-SERIAL +! CAP-SERIAL @ 0 CAP! BUTTONS @ 1 CAP! STOPPED @ 2 CAP!
 OPENED @ 3 CAP! WINDOW-OPEN? 4 CAP! WINDOW-FOCUSED? 5 CAP!
 FRAME# @ 6 CAP! AUDIO-HANDLE @ 7 CAP! 27 KEY-HELD? 8 CAP!
 GFX-WINDOW-FLAGS NIP NIP NIP 9 CAP! CAP-SERIAL @ 10 CAP!
 S" ''' + str(state_path) + '''" W/O BIN CREATE-FILE THROW { fd }
 CAP-STATUS 11 CELLS fd WRITE-FILE { err } fd CLOSE-FILE { close-err } err THROW close-err THROW ;
'''
    if not loop_mode:
        text += 'HOST-OPEN HOST-DRAW\n'
    if loop_mode:
        text += '''VARIABLE GATE-NUMBER
: GO? GATE-NUMBER @ 1 = IF S" ''' + str(go) + '''" ELSE S" ''' + str(folder / 'restart-go') + '''" THEN
 R/O OPEN-FILE DUP IF 2DROP FALSE ELSE DROP CLOSE-FILE THROW TRUE THEN ;
: WAIT-GO 1 GATE-NUMBER +! HOST-DRAW 0 { attempts } BEGIN GO? 0= WHILE RECORD 5 MS
 attempts 1+ TO attempts attempts 3000 > IF -4798 THROW THEN REPEAT ;
' WAIT-GO IS INPUT-GATE
: EXIT-PLAY ['] PLAY-LOOP CATCH { play-error } HOST-CLOSE RECORD play-error THROW ;
'''
        text += 'HOST-OPEN WAIT-GO HOST-CLOSE RECORD\n' if prior_close else 'EXIT-PLAY\n'
    else:
        text += ''': POLL 0 { attempts } BEGIN STOPPED @ 0= WHILE
 HOST-INPUT STOPPED @ 0= IF HOST-DRAW THEN RECORD 5 MS
 attempts 1+ TO attempts attempts 3000 > IF -4798 THROW THEN REPEAT ;
POLL HOST-CLOSE RECORD
'''
    if restart:
        text += ''': SAVE-STOP S" ''' + str(folder / 'first-stop.bin') + '''" W/O BIN CREATE-FILE THROW { stop-fd }
CAP-STATUS 11 CELLS stop-fd WRITE-FILE THROW stop-fd CLOSE-FILE THROW ;
SAVE-STOP RESET 0 STOPPED ! EXIT-PLAY
'''
    text += ':NONAME DEPTH IF -4799 THROW THEN ; EXECUTE BYE\n'
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--output', type=Path, default=ROOT / 'build/host-input')
    parser.add_argument('--inside-xvfb', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.inside_xvfb:
        if not shutil.which('xvfb-run'):
            parser.error('optional host-input checks require xvfb-run')
        result = subprocess.run(['xvfb-run', '-a', sys.executable, str(Path(__file__).resolve()),
                                 '--inside-xvfb', '--sigma', args.sigma, '--output', str(args.output.resolve())])
        raise SystemExit(result.returncode)
    # Own original fixture; no third-party ROM is required.
    sys.path.insert(0, str(ROOT / 'tools'))
    from demo import make_demo
    output = args.output.resolve(); output.mkdir(parents=True, exist_ok=True)
    if '"' in str(output):
        parser.error('output path must not contain a double quote')
    rom = output / 'fixture.pce'; rom.write_bytes(make_demo())
    x = X11(); checks = []
    try:
        for name, loop_mode, closing, unfocused in [('keys', False, 'Escape', False), ('escape-loop', True, 'Escape', False),
                                                     ('close-loop', True, 'window', False), ('unfocused-close-loop', True, 'window', True),
                                                     ('prior-close-loop', True, 'prior-window', False)]:
            window_event = closing in ('window', 'prior-window')
            prior_close = closing == 'prior-window'
            folder = output / name; folder.mkdir(exist_ok=True)
            for stale in ('state.bin', 'first-stop.bin', 'go', 'restart-go'):
                (folder / stale).unlink(missing_ok=True)
            script = folder / 'driver.fs'; script.write_text(driver(folder, loop_mode, restart=window_event, prior_close=prior_close))
            log = (folder / 'sigma.log').open('w')
            process = subprocess.Popen([args.sigma, str(script), str(rom)], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
            try:
                window = wait_for(x.find_window, name + ': no Sigma window', process)
                wait_for(lambda: (s := status(folder / 'state.bin')) and s['window'] and s, name + ': window not mapped', process)
                x.focus(window)
                wait_for(lambda: (s := status(folder / 'state.bin')) and s['focused'] and s, name + ': no focus', process)
                def expect(label, buttons, focused=True):
                    found = wait_for(lambda: (s := status(folder / 'state.bin')) and s['buttons'] == buttons and not s['stopped'] and bool(s['focused']) == focused and s,
                                     label + ': incorrect BUTTONS', process)
                    checks.append({'case': label, 'expected_buttons': buttons, 'state': found})
                expect(name + '-initial', 0)
                if not loop_mode:
                    for key, mask in [('x', 1), ('z', 2), ('Tab', 4), ('Return', 8),
                                      ('Up', 16), ('Right', 32), ('Down', 64), ('Left', 128)]:
                        x.key(key, True); expect(key + '-press', mask)
                        x.key(key, False); expect(key + '-release', 0)
                    for key, mask in [('x', 1), ('z', 2)]:
                        x.key('Shift_L', True); x.key(key, True); expect('shift-' + key.upper() + '-press', mask)
                        x.key(key, False); x.key('Shift_L', False); expect('shift-' + key.upper() + '-release', 0)
                    for key in ('x', 'z', 'Up', 'Right'):
                        x.key(key, True)
                    expect('simultaneous', 51)
                    for key in ('x', 'z', 'Up', 'Right'):
                        x.key(key, False)
                    expect('simultaneous-release', 0)
                    x.key('Up', True); expect('focus-held', 16)
                    x.focus(x.x.XDefaultRootWindow(x.d)); expect('focus-loss', 0, focused=False)
                    x.key('Up', False); x.focus(window); expect('focus-return', 0)
                if unfocused:
                    x.focus(x.x.XDefaultRootWindow(x.d))
                    unfocused_state = wait_for(lambda: (s := status(folder / 'state.bin')) and not s['focused'] and s,
                                               name + ': focus did not leave window', process)
                    checks.append({'case': name + '-focus-lost', 'state': unfocused_state})
                if window_event:
                    x.close_request(window)
                else:
                    x.key('Escape', True)
                if loop_mode:
                    field = 'close_count' if window_event else 'escape_held'
                    wait_for(lambda: (s := status(folder / 'state.bin')) and s[field] and not s['stopped'] and s,
                             name + ': pending input not observed', process)
                    (folder / 'go').write_text('go\n')
                if window_event:
                    stopped_state = wait_for(lambda: status(folder / 'first-stop.bin'), name + ': missing first stop', process)
                    wait_for(lambda: (s := status(folder / 'state.bin')) and s['serial'] > stopped_state['serial'] and s['opened'] and s['window'] and not s['stopped'] and s,
                             name + ': restart window not ready', process)
                    restart_window = wait_for(x.find_window, name + ': no restart window', process)
                    x.focus(restart_window)
                    wait_for(lambda: (s := status(folder / 'state.bin')) and s['focused'] and not s['stopped'] and s,
                             name + ': restart did not receive focus', process)
                    (folder / 'restart-go').write_text('go\n')
                process.wait(timeout=10)
                final = status(folder / ('first-stop.bin' if window_event else 'state.bin'))
                if process.returncode != 0 or not final or bool(final['stopped']) == prior_close or final['opened'] or final['window'] or final['audio']:
                    raise AssertionError(name + ': shutdown failed: ' + str(final) + '\n' + (folder / 'sigma.log').read_text())
                if final['frame'] != 0:
                    raise AssertionError(name + ': PLAY-LOOP ran an extra frame after stop input')
                checks.append({'case': name + '-shutdown', 'state': final, 'no_extra_frame': True})
                if window_event:
                    restarted = status(folder / 'state.bin')
                    if not restarted or restarted['frame'] != 1 or restarted['stopped'] or restarted['opened'] or restarted['window'] or restarted['audio'] or restarted['close_count'] != final['close_count']:
                        raise AssertionError('same-process restart after close request failed: ' + str(restarted))
                    checks.append({'case': name + '-restart', 'state': restarted, 'programmatic_close_count_unchanged': True})
                print(name + ': successful', flush=True)
                if not window_event:
                    x.key('Escape', False)
            finally:
                if process.poll() is None:
                    process.kill(); process.wait()
                log.close()
    finally:
        x.close()
    report = {'play_source_sha256': hashlib.sha256((ROOT / 'emu/pce/play.fs').read_bytes()).hexdigest(),
              'play_loop_instrumentation': 'INPUT-GATE added after HOST-OPEN in a generated copy; input/stop branches unchanged',
              'method': 'private Xvfb; libX11/libXtst XTest events; actual KEY-HELD? / HOST-INPUT / PLAY-LOOP',
              'limits': 'synthetic X11 events, not physical/manual keyboard; native Linux window only; muted device',
              'checks': checks}
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'{len(checks)} host input checks, 0 failures; {output / "report.json"}')


if __name__ == '__main__':
    main()
