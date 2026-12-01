# The installer must refuse to add a second BAD Tools on a PC that already loads a development copy.
# Tests the installer's Find-DevCopy function, pulled out of the script by the PowerShell parser (the script
# itself is never run). Run: powershell -NoProfile -ExecutionPolicy Bypass -File tests\test_installer.ps1
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$ast = [System.Management.Automation.Language.Parser]::ParseFile("$root\tools\install_bad_tools.ps1", [ref]$null, [ref]$null)
$fn = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Find-DevCopy' }, $true) | Select-Object -First 1
if (-not $fn) { Write-Output 'FAIL Find-DevCopy is not defined in the installer'; exit 1 }
Invoke-Expression $fn.Extent.Text

$tmp = Join-Path $env:TEMP ("bt_inst_" + [guid]::NewGuid().ToString('N'))
$dev = Join-Path $tmp 'plugin'; New-Item -ItemType Directory -Force (Join-Path $dev 'BADTools.extension') | Out-Null
$empty = Join-Path $tmp 'other'; New-Item -ItemType Directory -Force $empty | Out-Null
$failed = 0
function Check($name, $cond) { if ($cond) { "PASS $name" } else { "FAIL $name"; $script:failed++ } }

$cfg = Join-Path $tmp 'with.ini'
# pyRevit writes the folders as a JSON list, with each backslash doubled.
Set-Content $cfg ("[core]`r`nuserextensions = " + (ConvertTo-Json -Compress @($empty, $dev)))
Check 'finds the dev copy' ((Find-DevCopy $cfg) -eq (Join-Path $dev 'BADTools.extension'))

$cfg2 = Join-Path $tmp 'without.ini'
Set-Content $cfg2 ("[core]`r`nuserextensions = " + (ConvertTo-Json -Compress @($empty)))
Check 'none when no dev copy' ($null -eq (Find-DevCopy $cfg2))
Check 'none when no config file' ($null -eq (Find-DevCopy (Join-Path $tmp 'missing.ini')))

Remove-Item $tmp -Recurse -Force
exit $failed
