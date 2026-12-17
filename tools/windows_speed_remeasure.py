#!/usr/bin/env python3
"""Serialize fixed Windows measurements and record host CPU load throughout."""
import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]


class ProcessEntry(ctypes.Structure):
    _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD),
                ('process_id', wintypes.DWORD), ('heap', ctypes.c_size_t),
                ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
                ('parent_id', wintypes.DWORD), ('priority', wintypes.LONG),
                ('flags', wintypes.DWORD), ('name', wintypes.WCHAR*260)]


def process_times():
    kernel = ctypes.windll.kernel32
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
    kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE, *([ctypes.POINTER(wintypes.FILETIME)]*4)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError()
    result = {}
    entry = ProcessEntry()
    entry.dwSize = ctypes.sizeof(entry)
    try:
        more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            handle = kernel.OpenProcess(0x1000, False, entry.process_id)
            cpu = None
            if handle:
                try:
                    created, exited, kern, user = (wintypes.FILETIME() for _ in range(4))
                    if kernel.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited), ctypes.byref(kern), ctypes.byref(user)):
                        cpu = ((kern.dwHighDateTime << 32 | kern.dwLowDateTime) +
                               (user.dwHighDateTime << 32 | user.dwLowDateTime))/1e7
                finally:
                    kernel.CloseHandle(handle)
            result[entry.process_id] = {'name': entry.name, 'parent': entry.parent_id, 'cpu': cpu}
            more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    return result


def system_times():
    idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
    if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        raise ctypes.WinError()
    def value(item):
        return item.dwHighDateTime << 32 | item.dwLowDateTime
    return value(idle), value(kernel)+value(user)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=('baseline', 'row', 'models', 'core-cost'), required=True)
    parser.add_argument('--sigma', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if os.name != 'nt':
        parser.error('Windows host CPU collection is required')
    out = args.output.resolve()/args.stage
    out.mkdir(parents=True, exist_ok=False)
    stop = threading.Event()
    samples, monitor_errors = [], []
    phase = 'quiet-check'
    report = {'status': 'running', 'stage': args.stage, 'commands': [], 'logical_cpus': os.cpu_count(),
              'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'load_method': 'GetSystemTimes and process CPU times once per second; runner descendant tree separated',
              'load_limits': 'inaccessible/short-lived processes and frequency/IO interference can escape attribution'}

    def monitor():
        try:
            previous_idle, previous_total = system_times()
            prior_processes, previous_wall = process_times(), time.monotonic()
            while not stop.wait(1):
                idle, total = system_times()
                processes, wall = process_times(), time.monotonic()
                delta = total-previous_total
                if delta > 0:
                    own = {os.getpid()}
                    for _ in range(8):
                        expanded = own | {pid for pid, item in processes.items() if item['parent'] in own}
                        if expanded == own:
                            break
                        own = expanded
                    process_load = []
                    for pid, item in processes.items():
                        if item['cpu'] is None:
                            continue
                        old = prior_processes.get(pid, {}).get('cpu')
                        used = item['cpu']-(old if old is not None else item['cpu'])
                        percent = max(0, used)/(wall-previous_wall)/os.cpu_count()*100
                        if percent > 0.01:
                            process_load.append({'pid': pid, 'name': item['name'], 'host_cpu_percent': percent,
                                                 'measurement_tree': pid in own})
                    busy = 100*(1-(idle-previous_idle)/delta)
                    external = sum(item['host_cpu_percent'] for item in process_load if not item['measurement_tree'])
                    accounted = sum(item['host_cpu_percent'] for item in process_load)
                    samples.append({'utc': datetime.now(timezone.utc).isoformat(), 'phase': phase,
                                    'busy_percent': busy, 'external_cpu_percent': external,
                                    'unattributed_cpu_percent': max(0, busy-accounted),
                                    'top_processes': sorted(process_load, key=lambda item: item['host_cpu_percent'], reverse=True)[:8]})
                previous_idle, previous_total = idle, total
                prior_processes, previous_wall = processes, wall
        except Exception as error:
            monitor_errors.append(str(error))

    def save():
        report['cpu_samples'] = list(samples)
        report['monitor_errors'] = list(monitor_errors)
        (out/'host-and-commands.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()
    try:
        # Require three quiet one-second intervals before any benchmark.
        deadline = time.monotonic()+60
        while True:
            time.sleep(1)
            if monitor_errors:
                raise RuntimeError('CPU monitor failed: '+str(monitor_errors))
            if len(samples) >= 3 and all(s['busy_percent'] <= 5 for s in samples[-3:]):
                break
            if time.monotonic() >= deadline:
                raise RuntimeError('host did not become quiet; no measurement was started')
        report['quiet_check'] = list(samples[-3:])

        def run(label, command):
            nonlocal phase
            phase = label
            print('START '+label, flush=True)
            started = datetime.now(timezone.utc).isoformat()
            result = subprocess.run([sys.executable, *command], cwd=ROOT)
            report['commands'].append({'label': label, 'arguments': command, 'start_utc': started,
                'end_utc': datetime.now(timezone.utc).isoformat(), 'exit_code': result.returncode})
            save()
            if result.returncode:
                raise RuntimeError(label+' failed')

        sigma = str(args.sigma.resolve())
        core = ROOT/'build/task-optimization/windows-afterburner-baseline/source'
        rom = ROOT/'roms/After Burner II (Japan) (En).zip'
        common = ['--sigma', sigma, '--rom', str(rom), '--warmup', '120', '--frames', '120', '--runs', '3']
        if args.stage == 'baseline':
            for label, variants in [('audio', ['full', 'no-audio']), ('render', ['full', 'no-render', 'cpu-devices'])]:
                run(label, ['tools/task_core_probe.py', *common, '--output', str(out/label), '--variants', *variants])
        elif args.stage == 'core-cost':
            run('core-cost', ['tools/core_cost_probe.py', '--sigma', sigma,
                '--source', str(core), '--output', str(out/'probe')])
        elif args.stage == 'row':
            run('row-comparison', ['tools/compare_core.py', '--sigma', sigma,
                '--baseline', str(core), '--candidate', str(ROOT/'build/windows-sprite-row-candidate'),
                '--baseline-mode', 'auto', '--mode', 'auto', '--warmup', '120', '--frames', '120', '--runs', '3',
                '--rom', str(core/'build/input.pce'), '--output', str(out/'performance.json')])
        else:
            results = {'0': [], '1': []}
            for index in range(3):
                for mode in ([0, 1] if index % 2 == 0 else [1, 0]):
                    label = f'run-{index+1}-st{mode}'
                    run(label, ['tools/task_core_probe.py', '--sigma', sigma, '--rom', str(rom),
                        '--output', str(out/label), '--warmup', '120', '--frames', '120', '--runs', '1',
                        '--variants', 'full', '--sprite-mode', str(mode)])
                    measured = json.loads((out/label/'report.json').read_text(encoding='utf-8'))
                    item = measured['variants']['full']['samples'][0]
                    prior = results[str(mode)]
                    if prior and (prior[0]['cpu_state'] != item['cpu_state'] or prior[0]['sample_frames'] != item['sample_frames']):
                        raise RuntimeError('model terminal state differs between runs')
                    prior.append(item)
            summary = {'samples': results, 'method': 'normal ST0/ST1, alternating; model states may differ'}
            for mode, data in results.items():
                summary['st'+mode] = {'median_seconds': statistics.median(item['seconds'] for item in data),
                    'median_realtime_ratio': statistics.median(item['realtime_ratio'] for item in data)}
            summary['observed_speed_ratio'] = summary['st0']['median_seconds']/summary['st1']['median_seconds']
            (out/'performance.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
        report['status'] = 'complete'
    except Exception as error:
        report['status'], report['error'] = 'failed', str(error)
        raise
    finally:
        stop.set()
        thread.join(timeout=2)
        busy = [s['busy_percent'] for s in samples if s['phase'] != 'quiet-check']
        report['maximum_busy_percent'] = max(busy, default=None)
        report['mean_busy_percent'] = statistics.mean(busy) if busy else None
        observed = [s for s in samples if s['phase'] != 'quiet-check']
        report['maximum_external_cpu_percent'] = max((s['external_cpu_percent'] for s in observed), default=None)
        report['maximum_unattributed_cpu_percent'] = max((s['unattributed_cpu_percent'] for s in observed), default=None)
        # More than half of one logical core outside the measurement tree needs review.
        threshold = 100/os.cpu_count()/2
        report['external_load_review_threshold'] = threshold
        report['high_load_observed'] = any(s['external_cpu_percent'] > threshold or s['unattributed_cpu_percent'] > threshold for s in observed)
        save()
    print(out/'host-and-commands.json')


if __name__ == '__main__':
    main()
