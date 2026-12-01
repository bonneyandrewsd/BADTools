# Compiles every .py under lib\, the tab and dev\ on one pyRevit IronPython engine. Called by run_tests.ps1.
param([string]$EngineDir, [string]$Root)
Add-Type -AssemblyName PresentationFramework
# Engine DLLs ask for versions that differ slightly from the ones shipped: hand back what's already loaded.
[AppDomain]::CurrentDomain.add_AssemblyResolve({ param($o, $e)
    $n = (New-Object Reflection.AssemblyName $e.Name).Name
    [AppDomain]::CurrentDomain.GetAssemblies() | Where-Object { $_.GetName().Name -eq $n } | Select-Object -First 1 })
Get-ChildItem $EngineDir -Filter *.dll | ForEach-Object { try { [void][Reflection.Assembly]::LoadFrom($_.FullName) } catch {} }
$py = [IronPython.Hosting.Python]::CreateEngine()
$files = @(Get-ChildItem "$Root\lib", "$Root\BAD Tools.tab", "$Root\dev" -Recurse -Filter *.py -ErrorAction SilentlyContinue)
foreach ($f in $files) {
    try { [void]$py.CreateScriptSourceFromFile($f.FullName).Compile() }
    catch { "FAIL $($f.FullName.Substring($Root.Length + 1)): $($_.Exception.InnerException.Message)" }
}
"compiled $($files.Count) files"
