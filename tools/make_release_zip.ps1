# Builds the download zip for a GitHub Release, with the folder inside already named
# "<Name>.extension", so users can unzip it straight into pyRevit's Extensions folder.
#
# Run:  powershell -ExecutionPolicy Bypass -File tools\make_release_zip.ps1
# Then: GitHub > Releases > Draft a new release > drag the zip in > Publish release.
# Link: https://github.com/<you>/<Name>/releases/latest/download/<Name>.extension.zip
#
# Only what's committed on the chosen branch goes in (git archive), never stray local files.
param([string]$Branch = 'main')
$ErrorActionPreference = 'Stop'

$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$folder = 'BADTools.extension'   # fixed, not the local folder's name: the installer replaces this exact folder
$git = (Get-Command git -ErrorAction SilentlyContinue).Source
if (-not $git) {   # use the git that comes with GitHub Desktop
    $git = Get-ChildItem "$env:LOCALAPPDATA\GitHubDesktop" -Recurse -Filter git.exe -ErrorAction SilentlyContinue |
        Where-Object FullName -match '\\cmd\\git\.exe$' | Sort-Object FullName -Descending |
        Select-Object -First 1 -ExpandProperty FullName
}
if (-not $git) { throw "git not found. Install GitHub Desktop." }

$outDir = Join-Path (Split-Path -Parent $repo) 'Releases'
New-Item -ItemType Directory -Force $outDir | Out-Null
$zip = Join-Path $outDir ($folder + '.zip')
& $git -C $repo archive --format=zip --prefix="$folder/" -o $zip $Branch
if ($LASTEXITCODE -ne 0) { throw "git archive failed" }
$commit = & $git -C $repo log -1 --format='%h %s' $Branch
Write-Output "Built $zip"
Write-Output "From $Branch : $commit"
