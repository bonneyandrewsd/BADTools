# Installs or updates BAD Tools for one user. No admin rights, no shared folder needed.
# Users don't run this directly: they download and double-click "Install BAD Tools.bat",
# which fetches this script from GitHub and runs it.
#
# It:
#   1. Installs pyRevit 6.4 for this user if it's missing (per-user installer, from GitHub). Pinned: see $PyRevitTag.
#   2. Makes sure pyRevit is attached to Revit 2024 or later.
#   3. Removes an old separate Handover or Param install, so nobody gets duplicate tabs.
#   4. Installs BAD Tools from its GitHub repo (or updates it if it's already there).
#   5. Turns on pyRevit's update check at Revit startup, so new releases arrive by themselves.
param(
    # The BAD Tools GitHub repo, e.g. https://github.com/bonneyandrewsd/BADTools
    [Parameter(Mandatory = $true)][string]$Repo,
    # The branch users follow. "main" = released versions only.
    [string]$Branch = "main",
    # The pyRevit release installed when pyRevit is missing ("+" written as %2B for the web address).
    [string]$PyRevitTag = "v6.4.0.26100%2B0515"
)
$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Fail($msg) { Write-Host "`n$msg`n" -ForegroundColor Red; exit 1 }
function Step($msg) { Write-Host "-> $msg" -ForegroundColor Cyan }
function Find-PyRevit {
    $cmd = Get-Command pyrevit -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $candidate = Join-Path $env:APPDATA "pyRevit-Master\bin\pyrevit.exe"
    if (Test-Path $candidate) { return $candidate }
    return $null
}
function Get-Attached {
    Get-ChildItem "$env:APPDATA\Autodesk\Revit\Addins\*\pyRevit.addin", "$env:ProgramData\Autodesk\Revit\Addins\*\pyRevit.addin" -ErrorAction SilentlyContinue |
        ForEach-Object { [int]$_.Directory.Name } | Where-Object { $_ -ge 2024 } | Sort-Object -Unique
}
# A development copy (a GitHub Desktop clone in pyRevit's Custom Extension Directories) already loaded on this PC?
# Returns its path, or $null. Installing next to it would load BAD Tools twice.
function Find-DevCopy($configPath) {
    if (-not (Test-Path $configPath)) { return $null }
    $line = Select-String -Path $configPath -Pattern '^\s*userextensions\s*=\s*(\[.*\])' | Select-Object -First 1
    if (-not $line) { return $null }
    foreach ($dir in ($line.Matches[0].Groups[1].Value | ConvertFrom-Json)) {
        $copy = Join-Path $dir "BADTools.extension"
        if (Test-Path $copy) { return $copy }
    }
    return $null
}

# 0. Not on a PC that already runs a development copy
$devCopy = Find-DevCopy (Join-Path $env:APPDATA "pyRevit\pyRevit_config.ini")
if ($devCopy) {
    Fail ("This PC already loads a development copy of BAD Tools:`n  $devCopy`n" +
          "Update that copy with GitHub Desktop instead. To use the installed copy, first remove its folder " +
          "from pyRevit > Settings > Custom Extension Directories, then run this again.")
}

# 1. pyRevit
$pyrevit = Find-PyRevit
if (-not $pyrevit) {
    Step "Downloading pyRevit (per-user installer)..."
    # Pinned to the pyRevit BAD Tools is tested on. Move up on purpose, after testing (6.4.0 tested 2026-12-01).
    $release = Invoke-RestMethod "https://api.github.com/repos/pyrevitlabs/pyRevit/releases/tags/$PyRevitTag" -Headers @{ "User-Agent" = "BADTools-installer" }
    $asset = $release.assets | Where-Object { $_.name -match '^pyRevit_.*_signed\.exe$' -and $_.name -notmatch 'admin' } | Select-Object -First 1
    if (-not $asset) { Fail "Couldn't find the pyRevit installer on GitHub. Install pyRevit manually from github.com/pyrevitlabs/pyRevit/releases, then run this again." }
    $exe = Join-Path $env:TEMP $asset.name
    Invoke-WebRequest $asset.browser_download_url -OutFile $exe -UseBasicParsing
    Step "Installing pyRevit $($release.tag_name) (about a minute)..."
    $p = Start-Process $exe -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -Wait -PassThru
    if ($p.ExitCode -ne 0) { Fail "The pyRevit installer stopped with code $($p.ExitCode)." }
    $pyrevit = Find-PyRevit
    if (-not $pyrevit) { Fail "pyRevit installed, but its command-line tool wasn't found. Restart the PC and run this again." }
}

# 2. Attached to Revit 2024+?
$attached = Get-Attached
if (-not $attached) {
    Step "Attaching pyRevit to your Revit versions..."
    & $pyrevit attach master default --installed | Out-Null
    $attached = Get-Attached
    if (-not $attached) { Fail "Couldn't attach pyRevit to Revit 2024 or later. Is Revit 2024+ installed on this PC?" }
}

# 3. Old separate installs (Handover and Param were two extensions before BAD Tools)
foreach ($old in "Handover", "Param") {
    $oldPath = Join-Path $env:APPDATA "pyRevit\Extensions\$old.extension"
    if (Test-Path $oldPath) {
        try { & $pyrevit extensions delete $old | Out-Null } catch {}
        if (Test-Path $oldPath) { Remove-Item $oldPath -Recurse -Force -ErrorAction SilentlyContinue }
        if (Test-Path $oldPath) { Fail "Couldn't remove the old $old extension. Close Revit and run this again." }
        Step "Removed the old $old extension."
    }
}

# 4. BAD Tools itself
$installed = Join-Path $env:APPDATA "pyRevit\Extensions\BADTools.extension"
# A trial copy unzipped by hand has no git history, so pyRevit can't update it: replace it.
if ((Test-Path $installed) -and -not (Test-Path (Join-Path $installed ".git"))) {
    Remove-Item $installed -Recurse -Force -ErrorAction SilentlyContinue
    if (Test-Path $installed) { Fail "Couldn't replace the trial copy of BAD Tools. Close Revit and run this again." }
    Step "Replaced the trial copy of BAD Tools."
}
if (Test-Path $installed) {
    Step "Updating BAD Tools..."
    & $pyrevit extensions update BADTools
} else {
    Step "Installing BAD Tools from $Repo ..."
    & $pyrevit extend ui BADTools "$Repo.git" --branch=$Branch
}
if (-not (Test-Path $installed)) { Fail "BAD Tools didn't install. Check you can open $Repo in a browser." }

# 5. Updates at Revit startup (best effort: older pyRevit versions may not have these options)
try { & $pyrevit configs checkupdates enable | Out-Null } catch {}
try { & $pyrevit configs autoupdate enable | Out-Null } catch {}

Write-Host "`nBAD Tools is installed for Revit $($attached -join ', ')." -ForegroundColor Green
Write-Host "Close and reopen Revit, then look for the BAD Tools tab.`n"
