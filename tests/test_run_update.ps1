# About's _run_update on pyRevit's IronPython 2.7 engine (Revit 2024's), with real processes:
#   1. a command that floods stderr (> 100 KB) must finish, not deadlock;
#   2. a command that runs too long must be stopped at the timeout.
# Each case runs in its own PowerShell with a 60 s watchdog, so a hang is reported as FAIL, not a stuck run.
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File tests\test_run_update.ps1
param([string]$Case)
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

if ($Case) {
    # Child: host IronPython 2.7 and run one case.
    $eng = Join-Path $env:APPDATA "pyRevit-Master\bin\netfx\engines\IPY2712PR"
    [AppDomain]::CurrentDomain.add_AssemblyResolve({ param($o, $e)
        $n = (New-Object Reflection.AssemblyName $e.Name).Name
        [AppDomain]::CurrentDomain.GetAssemblies() | Where-Object { $_.GetName().Name -eq $n } | Select-Object -First 1 })
    Get-ChildItem $eng -Filter *.dll | ForEach-Object { try { [void][Reflection.Assembly]::LoadFrom($_.FullName) } catch {} }
    $py = [IronPython.Hosting.Python]::CreateEngine()
    $libs = $py.GetSearchPaths(); $libs.Add("$root\lib"); $libs.Add("$eng\Lib"); $py.SetSearchPaths($libs)
    # pyRevit keeps IronPython's standard library inside its own DLLs, which a bare engine can't see.
    # about.py only needs os.path/os.environ at import time, so a small .NET-backed stand-in is enough;
    # _run_update itself uses only .NET (System.Diagnostics), which is what this test exercises.
    $code = @"
import sys, imp, time
from System import Environment
from System.IO import Path, File
_path = imp.new_module('os.path')
_path.join = lambda *parts: Path.Combine(*parts)
_path.dirname = Path.GetDirectoryName
_path.abspath = Path.GetFullPath
_path.normpath = Path.GetFullPath
_path.normcase = lambda s: s.lower()
_path.isfile = File.Exists
_os = imp.new_module('os')
_os.path = _path
_os.pathsep = ';'
_os.environ = dict((k, Environment.GetEnvironmentVariable(k) or '') for k in ('APPDATA', 'PATH'))
sys.modules['os'] = _os
sys.modules['os.path'] = _path
from bonneytools import about
start = time.time()
if '$Case' == 'flood':
    ok, out = about._run_update('cmd.exe', '/c for /L %i in (1,1,3000) do @echo xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx 1>&2', 30000)
    result = 'PASS flood' if ok and len(out) > 100000 else 'FAIL flood ok=%s len=%d' % (ok, len(out))
else:
    ok, out = about._run_update('ping.exe', '-n 30 127.0.0.1', 2000)
    took = time.time() - start
    result = 'PASS timeout' if (not ok and took < 10) else 'FAIL timeout ok=%s took=%.1fs' % (ok, took)
"@
    $scope = $py.CreateScope(); [void]$py.Execute($code, $scope); $scope.GetVariable('result')
    exit
}

$failed = 0
foreach ($c in 'flood', 'timeout') {
    $p = Start-Process powershell -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$($MyInvocation.MyCommand.Path)`"", '-Case', $c `
        -NoNewWindow -PassThru -RedirectStandardOutput "$env:TEMP\bt_run_update_$c.txt"
    if (-not $p.WaitForExit(60000)) {
        Stop-Process -Id $p.Id -Force
        Get-CimInstance Win32_Process -Filter "ParentProcessId=$($p.Id)" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Write-Output "FAIL $c (hung for 60 s)"; $failed++; continue
    }
    $line = (Get-Content "$env:TEMP\bt_run_update_$c.txt" | Where-Object { $_ -match '^(PASS|FAIL)' } | Select-Object -Last 1)
    if (-not $line) { $line = "FAIL $c (no result: " + ((Get-Content "$env:TEMP\bt_run_update_$c.txt") -join ' ') + ")" }
    Write-Output $line
    if ($line -notlike 'PASS*') { $failed++ }
}
exit $failed
