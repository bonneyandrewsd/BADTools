# U-Value's calc on pyRevit's IronPython 2.7 engine (Revit 2024's): same U as CPython.
# Catches integer division (102/1000 is 0 on 2.7 without `from __future__ import division`).
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File tests\test_uvalue_ipy.ps1
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$eng = Join-Path $env:APPDATA "pyRevit-Master\bin\netfx\engines\IPY2712PR"
[AppDomain]::CurrentDomain.add_AssemblyResolve({ param($o, $e)
    $n = (New-Object Reflection.AssemblyName $e.Name).Name
    [AppDomain]::CurrentDomain.GetAssemblies() | Where-Object { $_.GetName().Name -eq $n } | Select-Object -First 1 })
Get-ChildItem $eng -Filter *.dll | ForEach-Object { try { [void][Reflection.Assembly]::LoadFrom($_.FullName) } catch {} }
$py = [IronPython.Hosting.Python]::CreateEngine()
$libs = $py.GetSearchPaths(); $libs.Add("$root\lib"); $py.SetSearchPaths($libs)
# The conditions are written out here: the bare engine has no json module (pyRevit keeps the stdlib in its DLLs).
$code = @"
import sys, imp
_f = imp.new_module('__future__')  # the compiler handles the directive; the import just needs a module
_f.division = None
sys.modules['__future__'] = _f
from uvalue import calc
cond = {'surfaces': {'rse': 0.04, 'rsi': {'wall': 0.13, 'roof': 0.10, 'floor': 0.17}},
        'air_layers': {'unventilated': 0.18, 'slight_factor': 0.5, 'lining_15mm': 0.17, 'lining_22mm': 0.18},
        'timber': {'lambda': 0.13, 'wall_fraction': 0.15, 'batten_600': 0.118, 'dabs_fraction': 0.20, 'dabs_lambda': 0.43},
        'corrections': {'air_gap_level_0': 0.0, 'air_gap_level_1': 0.01, 'air_gap_level_2': 0.04, 'ignore_below': 0.03},
        'roof_space': {'r': 0.2}}
def L(kind, mm, lam, bridge=None):
    return {'name': kind, 'kind': kind, 'mm': mm, 'lambda': lam, 'bridge': bridge}
wall = [L('solid', 102.5, 0.77), L('air_unvent', 50, None), L('insulation', 90, 0.022),
        L('solid', 100, 0.11), L('solid', 12.5, 0.21)]
frame = [L('solid', 102.5, 0.77), L('air_slight', 50, None), L('solid', 9, 0.13),
         L('between_timber', 140, 0.032, {'fraction': 0.15, 'lambda': 0.13}), L('solid', 12.5, 0.21)]
frame[3]['air_gap_level'] = 0
u1 = calc.u_value(wall, 'wall', cond)['u']
u2 = calc.u_value(frame, 'wall', cond)['u']
ok = abs(u1 - 0.1859) < 0.0005 and abs(u2 - 0.2755) < 0.0005
result = ('PASS' if ok else 'FAIL') + ' uvalue calc on IronPython 2.7 (U %.4f, %.4f)' % (u1, u2)
"@
try {
    $scope = $py.CreateScope(); [void]$py.Execute($code, $scope); $line = $scope.GetVariable('result')
} catch { $line = "FAIL uvalue calc on IronPython 2.7: $($_.Exception.Message)" }
Write-Output $line
if ($line -notlike 'PASS*') { exit 1 }
