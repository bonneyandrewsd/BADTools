# Runs every check that works without Revit. From the extension folder:
#   powershell -NoProfile -STA -ExecutionPolicy Bypass -File tests\run_tests.ps1
# 1. The plain-Python tests (tests\test_*.py) with CPython (py -3).
# 2. Compiles every .py under lib\, the tab and dev\ on pyRevit's IronPython 2.7 (Revit 2024 here) and 3.4 engines.
# Prints FAIL lines and exits 1 if anything fails.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$failed = 0

foreach ($t in Get-ChildItem "$root\tests" -Filter 'test_*.py') {
    & py -3 $t.FullName
    if ($LASTEXITCODE -ne 0) { Write-Output "FAIL $($t.Name)"; $failed++ }
}

# The installer's development-copy check.
foreach ($line in @(powershell -NoProfile -ExecutionPolicy Bypass -File "$root\tests\test_installer.ps1")) { Write-Output $line }
if ($LASTEXITCODE -ne 0) { Write-Output 'FAIL test_installer.ps1'; $failed++ }

# About's update runner, on IronPython 2.7 with real processes (stderr flood, timeout).
foreach ($line in @(powershell -NoProfile -ExecutionPolicy Bypass -File "$root\tests\test_run_update.ps1")) { Write-Output $line }
if ($LASTEXITCODE -ne 0) { Write-Output 'FAIL test_run_update.ps1'; $failed++ }

# U-Value's maths on IronPython 2.7 (integer division would silently change U).
foreach ($line in @(powershell -NoProfile -ExecutionPolicy Bypass -File "$root\tests\test_uvalue_ipy.ps1")) { Write-Output $line }
if ($LASTEXITCODE -ne 0) { Write-Output 'FAIL test_uvalue_ipy.ps1'; $failed++ }

# Each engine runs in its own PowerShell, since two IronPython versions can't share one process.
foreach ($engine in 'IPY2712PR', 'IPY342') {
    $dir = Join-Path $env:APPDATA "pyRevit-Master\bin\netfx\engines\$engine"
    $out = @(powershell -NoProfile -STA -ExecutionPolicy Bypass -File "$root\tests\compile_check.ps1" -EngineDir $dir -Root $root 2>&1)
    foreach ($line in $out) {
        Write-Output "[$engine] $line"
        if ("$line" -like 'FAIL*') { $failed++ }
    }
    # A crash prints no summary line: that is a failure too, never a silent pass.
    if (-not ($out | Where-Object { "$_" -like 'compiled * files' })) { Write-Output "FAIL [$engine] compile step did not finish"; $failed++ }
}

if ($failed) { Write-Output "$failed check(s) FAILED"; exit 1 }
Write-Output 'All checks passed'
