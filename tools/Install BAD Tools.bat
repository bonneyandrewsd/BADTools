@echo off
rem ===================================================================
rem  BAD Tools for Revit - installer and updater
rem  Double-click to install. Run it again any time to update.
rem  Needs: Revit 2024+ and an internet connection. No admin rights.
rem ===================================================================

rem The BAD Tools repo on GitHub. Works once the repo is public.
set "REPO=https://github.com/bonneyandrewsd/BADTools"

echo Setting up BAD Tools for Revit...
set "PS1=%TEMP%\install_bad_tools.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "[Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest '%REPO%/raw/main/tools/install_bad_tools.ps1' -OutFile '%PS1%' -UseBasicParsing"
if errorlevel 1 (
  echo.
  echo Couldn't download the installer. Check your internet connection, or that this opens in a browser:
  echo %REPO%
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -Repo "%REPO%"
pause
