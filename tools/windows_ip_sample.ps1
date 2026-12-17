[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Sigma,
    [Parameter(Mandatory)][string]$Driver,
    [Parameter(Mandatory)][string]$WorkingDirectory,
    [Parameter(Mandatory)][string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitProcess) { throw 'A 64-bit PowerShell process is required.' }
$sampleDirectory = [IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $sampleDirectory) { throw 'Use a new output directory.' }
New-Item -ItemType Directory -Path $sampleDirectory | Out-Null
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

public static class SigmaIpSampler {
    [DllImport("kernel32", SetLastError=true)] static extern IntPtr OpenThread(uint access, bool inherit, uint id);
    [DllImport("kernel32", SetLastError=true)] static extern uint SuspendThread(IntPtr thread);
    [DllImport("kernel32", SetLastError=true)] static extern uint ResumeThread(IntPtr thread);
    [DllImport("kernel32", SetLastError=true)] static extern bool GetThreadContext(IntPtr thread, IntPtr context);
    [DllImport("kernel32")] static extern bool CloseHandle(IntPtr handle);
    [DllImport("kernel32", CharSet=CharSet.Unicode, SetLastError=true)] static extern IntPtr CreateWaitableTimerExW(IntPtr attributes, string name, uint flags, uint access);
    [DllImport("kernel32", SetLastError=true)] static extern bool SetWaitableTimer(IntPtr timer, ref long dueTime, int period, IntPtr routine, IntPtr argument, bool resume);
    [DllImport("kernel32", SetLastError=true)] static extern uint WaitForSingleObject(IntPtr handle, uint milliseconds);

    public static string Run(string sigma, string driver, string cwd, string output) {
        var start = new ProcessStartInfo(sigma);
        start.ArgumentList.Add(driver);
        start.WorkingDirectory = cwd;
        start.UseShellExecute = false;
        start.CreateNoWindow = true;
        start.WindowStyle = ProcessWindowStyle.Hidden;
        start.RedirectStandardOutput = true;
        start.RedirectStandardError = true;
        var stdout = new StringBuilder();
        var stderr = new StringBuilder();
        int active = 0, seenReady = 0, seenDone = 0, failures = 0;
        long startStamp = 0, endStamp = 0, startCpuTicks = 0, endCpuTicks = 0;
        var rows = new List<string>();
        using (var process = new Process()) {
            process.StartInfo = start;
            process.OutputDataReceived += (sender, e) => {
                if (e.Data == null) return;
                lock(stdout) stdout.AppendLine(e.Data);
                if (e.Data.StartsWith("SAMPLE-READY")) {
                    Interlocked.Exchange(ref startCpuTicks, process.TotalProcessorTime.Ticks);
                    Interlocked.Exchange(ref startStamp, Stopwatch.GetTimestamp());
                    Interlocked.Exchange(ref seenReady, 1);
                    Interlocked.Exchange(ref active, 1);
                }
                if (e.Data.StartsWith("SAMPLE-DONE")) {
                    Interlocked.Exchange(ref active, 0);
                    Interlocked.Exchange(ref endCpuTicks, process.TotalProcessorTime.Ticks);
                    Interlocked.Exchange(ref endStamp, Stopwatch.GetTimestamp());
                    Interlocked.Exchange(ref seenDone, 1);
                }
            };
            process.ErrorDataReceived += (sender, e) => { if (e.Data != null) lock(stderr) stderr.AppendLine(e.Data); };
            IntPtr thread = IntPtr.Zero, raw = IntPtr.Zero, timer = IntPtr.Zero;
            try {
                if (!process.Start()) throw new Exception("Process did not start");
                process.BeginOutputReadLine();
                process.BeginErrorReadLine();
                // The earliest thread is the main thread; warmup provides time to attach.
                ProcessThread first = null;
                for (int attempt=0; attempt<100 && first==null && !process.HasExited; attempt++) {
                    process.Refresh();
                    foreach (ProcessThread candidate in process.Threads)
                        if (first == null || candidate.StartTime < first.StartTime) first = candidate;
                    if (first == null) Thread.Sleep(10);
                }
                if (first == null) throw new Exception("No target thread");
                thread = OpenThread(0x0002 | 0x0008 | 0x0040, false, (uint)first.Id);
                if (thread == IntPtr.Zero) throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
                timer = CreateWaitableTimerExW(IntPtr.Zero, null, 2, 0x001F0003);
                if (timer == IntPtr.Zero) throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "High-resolution waitable timer unavailable");
                raw = Marshal.AllocHGlobal(1232+15);
                IntPtr context = new IntPtr((raw.ToInt64()+15)&~15L);
                Marshal.Copy(new byte[1232], 0, context, 1232);
                Marshal.WriteInt32(context, 48, 0x00100003);
                long imageBase = process.MainModule.BaseAddress.ToInt64();
                int imageSize = process.MainModule.ModuleMemorySize;
                var random = new Random(7193);
                var timeout = Stopwatch.StartNew();
                while (!process.HasExited) {
                    if (timeout.Elapsed.TotalSeconds > 180) throw new Exception("Target timeout");
                    if (Volatile.Read(ref active) != 0) {
                        uint suspended = SuspendThread(thread);
                        if (suspended == uint.MaxValue) { failures++; }
                        else {
                            long ip = 0, stamp = 0;
                            bool got = false;
                            try {
                                got = GetThreadContext(thread, context);
                                if (got) {
                                    ip = Marshal.ReadInt64(context, 248);
                                    stamp = Stopwatch.GetTimestamp();
                                } else failures++;
                            } finally {
                                if (ResumeThread(thread) == uint.MaxValue)
                                    throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "Could not resume own target");
                            }
                            if (got && Volatile.Read(ref active) != 0) {
                                bool own = ip >= imageBase && ip < imageBase+imageSize;
                                double seconds = (stamp-Interlocked.Read(ref startStamp))/(double)Stopwatch.Frequency;
                                rows.Add(seconds.ToString("F9", CultureInfo.InvariantCulture)+","+
                                    (own ? "sigma" : "external")+",0x"+
                                    (own ? ip-imageBase : ip).ToString("x"));
                            }
                        }
                    }
                    // Jitter reduces phase-lock with a repeated interpreter loop.
                    long due = -random.Next(10, 41)*1000L;
                    if (!SetWaitableTimer(timer, ref due, 0, IntPtr.Zero, IntPtr.Zero, false) ||
                        WaitForSingleObject(timer, 1000) != 0)
                        throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "Timer wait failed");
                }
                process.WaitForExit();
                File.WriteAllText(Path.Combine(output, "stdout.txt"), stdout.ToString());
                File.WriteAllText(Path.Combine(output, "stderr.txt"), stderr.ToString());
                File.WriteAllText(Path.Combine(output, "samples.csv"), "seconds,module,rva_or_ip\n"+String.Join("\n", rows)+"\n");
                double wall = (Interlocked.Read(ref endStamp)-Interlocked.Read(ref startStamp))/(double)Stopwatch.Frequency;
                string info = "exit="+process.ExitCode+" samples="+rows.Count+" failures="+failures+
                    " ready="+seenReady+" done="+seenDone+" interval_seconds="+wall.ToString("F6", CultureInfo.InvariantCulture)+
                    " interval_process_cpu_seconds="+((Interlocked.Read(ref endCpuTicks)-Interlocked.Read(ref startCpuTicks))/(double)TimeSpan.TicksPerSecond).ToString("F6", CultureInfo.InvariantCulture)+
                    " total_process_cpu_seconds="+process.TotalProcessorTime.TotalSeconds.ToString("F6", CultureInfo.InvariantCulture);
                File.WriteAllText(Path.Combine(output, "summary.txt"), info+"\n");
                if (process.ExitCode != 0 || seenReady == 0 || seenDone == 0 || rows.Count == 0 || failures != 0)
                    throw new Exception("Invalid sample run: "+info);
                return info;
            } finally {
                if (!process.HasExited) process.Kill(true);
                if (thread != IntPtr.Zero) CloseHandle(thread);
                if (timer != IntPtr.Zero) CloseHandle(timer);
                if (raw != IntPtr.Zero) Marshal.FreeHGlobal(raw);
            }
        }
    }
}
'@
[SigmaIpSampler]::Run([IO.Path]::GetFullPath($Sigma), [IO.Path]::GetFullPath($Driver),
    [IO.Path]::GetFullPath($WorkingDirectory), $sampleDirectory)
