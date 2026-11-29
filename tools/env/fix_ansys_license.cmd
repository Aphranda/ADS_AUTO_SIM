@echo off
rem ---------------------------------------------------------------------------
rem One-click repair of the Ansys licence port conflict.
rem
rem Whatever process holds TCP 1055 (NI's mxssvr / niLXIDiscovery today, some
rem other NI component tomorrow) is stopped by port, the Ansys lmgrd is started
rem on 1055, and a SYSTEM boot task keeps it that way (and restarts the licence
rem server whenever it is not running).
rem
rem Double-click this file.  Optional arguments are forwarded, for example:
rem   fix_ansys_license.cmd -DryRun
rem   fix_ansys_license.cmd -OwnerStartup Manual
rem   fix_ansys_license.cmd -Restore
rem ---------------------------------------------------------------------------
setlocal
set "PS1=%~dp0fix_ansys_license_oneclick.ps1"
if not exist "%PS1%" (
    echo [ERROR] missing "%PS1%"
    pause
    exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%" %*
set "RC=%ERRORLEVEL%"
echo.
echo [done] exit code %RC%
if not "%RC%"=="0" pause
exit /b %RC%
