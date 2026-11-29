# Repair the Ansys license startup conflict (requires an elevated shell).
#
# Root cause
# ----------
# NI-VISA's "NI LXI Discovery Service" (niLXIDiscovery, StartMode=Auto) binds
# TCP 0.0.0.0:1055 at boot and keeps it.  The Ansys license file
# (ansyslmd.lic) says "SERVER localhost ... 1055", so lmgrd can never bind,
# exits, and the ANSYS_License_Manager service records SCM events 7000/7009
# (45 s timeout) on every boot.  AEDT then starts but cannot insert any design.
#
# What this script does
# ---------------------
# 1. Stops niLXIDiscovery and sets it to Manual (it can still be started on
#    demand if an LXI instrument needs it, but it no longer grabs 1055 first).
# 2. Starts the Ansys license service.
# 3. Verifies that TCP 1055 is listening.
# 4. Optionally points ANSYSLMD_LICENSE_FILE back to 1055@localhost.
#
# Run from an elevated PowerShell:
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\env\fix_ansys_license_port.ps1

param(
    [switch]$KeepNiServiceAuto,
    [switch]$RestoreLicenseEnvTo1055
)

$ErrorActionPreference = 'Stop'

function Assert-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($id)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw "This script must run from an elevated (Run as administrator) PowerShell."
    }
}

function Show-Port([int]$p) {
    $listen = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalPort -eq $p }
    if ($listen) {
        "TCP {0} is listening (pid {1})" -f $p, ($listen | Select-Object -First 1).OwningProcess
        return $true
    }
    "TCP {0} is NOT listening" -f $p
    return $false
}

Assert-Admin

Write-Host "== 1. NI LXI Discovery service =="
$ni = Get-Service -Name 'niLXIDiscovery' -ErrorAction SilentlyContinue
if ($null -eq $ni) {
    Write-Host "niLXIDiscovery not installed; nothing to do."
} else {
    if ($ni.Status -eq 'Running') {
        Stop-Service -Name 'niLXIDiscovery' -Force
        Write-Host "stopped niLXIDiscovery"
    }
    if (-not $KeepNiServiceAuto) {
        Set-Service -Name 'niLXIDiscovery' -StartupType Manual
        Write-Host "niLXIDiscovery start type -> Manual"
    }
}

Write-Host "== 2. Ansys license service =="
$svc = Get-Service -Name 'ANSYS_License_Manager' -ErrorAction SilentlyContinue
if ($null -eq $svc) {
    Write-Host "ANSYS_License_Manager not found; start lmgrd manually instead."
} else {
    if ($svc.Status -ne 'Running') {
        Start-Service -Name 'ANSYS_License_Manager'
    }
    (Get-Service -Name 'ANSYS_License_Manager').Status
}

Write-Host "== 3. Port check =="
Start-Sleep -Seconds 2
$ok = Show-Port 1055
if (-not $ok) {
    Write-Host "Port 1055 still closed. Check the lmgrd log under the Ansys licensing install (logs/)."
    exit 2
}

Write-Host "== 4. Client environment =="
if ($RestoreLicenseEnvTo1055) {
    [Environment]::SetEnvironmentVariable('ANSYSLMD_LICENSE_FILE', '1055@localhost', 'User')
    Write-Host "user ANSYSLMD_LICENSE_FILE -> 1055@localhost (re-open the shell for it to apply)"
}

Write-Host "OK: Ansys license server is on 1055; NI no longer competes for the port."
