# Start the Ansys license daemon for this user session, idempotently.
#
# Why this exists
# ---------------
# NI-VISA's niLxiDiscovery.exe (service niLXIDiscovery, Automatic) binds
# TCP 0.0.0.0:1055 and keeps it, while ansyslmd.lic says "SERVER ... 1055".
# lmgrd therefore never binds, ANSYS_License_Manager dies with SCM 7000/7009,
# and AEDT cannot insert or solve a design.
#
# This script (no admin needed) starts lmgrd on a *copy* of the license with a
# free port and points the user environment at whichever port is actually
# serving.  It is safe to call from several logon triggers at once and safe to
# call when a server is already up.
#
# Behaviour
#   1. if the standard port (1055) is already served -> nothing to do, env=1055
#   2. else if our fallback port is served and healthy -> nothing to do
#   3. else (re)start lmgrd on the fallback port and wait for port + vendor
#   4. write the user env ANSYSLMD_LICENSE_FILE to the serving port
#
# Exit codes: 0 ok/no-op, 2 license file missing, 3 lmgrd start failed, 1 error.

param(
    [int]$Port = 10570,
    [int]$StandardPort = 1055,
    [string]$LicenseSource = 'D:\Hardware\ANSYS\Ansys PLE Licensing 2026 R1\license_files\ansyslmd.lic',
    [string]$WorkDir = 'D:\Work\SIM\ADS_AUTO_SIM\.simads\license',
    [int]$WaitSeconds = 40,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
$log = Join-Path $WorkDir 'lmgrd_autostart.log'
$lockPath = Join-Path $WorkDir 'lmgrd_autostart.lock'

function Write-Log([string]$message) {
    $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $message
    Add-Content -LiteralPath $log -Value $line -Encoding utf8
}

function Limit-Log {
    if ((Test-Path $log) -and (Get-Item $log).Length -gt 512KB) {
        Move-Item -LiteralPath $log -Destination ($log + '.1') -Force
    }
}

function Test-Listen([int]$p) {
    return [bool](Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalPort -eq $p })
}

function Get-LmgrdPid([int]$p) {
    $conn = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalPort -eq $p } | Select-Object -First 1
    if (-not $conn) { return $null }
    $proc = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
    if ($proc -and $proc.ProcessName -eq 'lmgrd') { return $proc.Id }
    return $null
}

function Test-Vendor([int]$lmgrdPid) {
    $child = Get-CimInstance Win32_Process -Filter "ParentProcessId=$lmgrdPid" -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -eq 'ansyslmd.exe' }
    return [bool]$child
}

function Set-ClientPort([int]$p) {
    $target = "$p@localhost"
    $current = [Environment]::GetEnvironmentVariable('ANSYSLMD_LICENSE_FILE', 'User')
    if ($current -ne $target) {
        [Environment]::SetEnvironmentVariable('ANSYSLMD_LICENSE_FILE', $target, 'User')
        Write-Log "user ANSYSLMD_LICENSE_FILE -> $target"
    }
}

function Get-VendorRoot([string]$path) {
    return (Split-Path -Parent (Split-Path -Parent $path))
}

# ---------------------------------------------------------------------------
Limit-Log

# concurrent logon triggers: only one may start lmgrd
$lock = $null
try {
    $lock = [System.IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
} catch {
    Write-Log 'another launcher owns the lock; exiting'
    exit 0
}

try {
    # --- 1. standard port already served (e.g. after the admin one-click fix)
    if (-not $Force -and (Test-Listen $StandardPort)) {
        $ownerPid = (Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
            Where-Object { $_.LocalPort -eq $StandardPort } | Select-Object -First 1).OwningProcess
        $ownerName = (Get-Process -Id $ownerPid -ErrorAction SilentlyContinue).ProcessName
        if ($ownerName -eq 'lmgrd') {
            Write-Log "standard port $StandardPort already served by lmgrd (pid $ownerPid); nothing to do"
            Set-ClientPort $StandardPort
            exit 0
        }
        Write-Log "port $StandardPort is held by '$ownerName' (not lmgrd); will not fight for it"
    }

    # --- 2. fallback port already served and healthy
    if (-not $Force -and (Test-Listen $Port)) {
        $lmgrdPid = Get-LmgrdPid $Port
        if ($lmgrdPid -and (Test-Vendor $lmgrdPid)) {
            Write-Log "port $Port already served by lmgrd (pid $lmgrdPid) with vendor daemon; nothing to do"
            Set-ClientPort $Port
            exit 0
        }
        Write-Log "port $Port is listening but not healthy (lmgrd=$lmgrdPid); restarting the daemon"
        if ($lmgrdPid) { Stop-Process -Id $lmgrdPid -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 2 }
    }

    # --- 3. start it (standard port first, fallback port only if 1055 is taken)
    if (-not (Test-Path -LiteralPath $LicenseSource)) {
        Write-Log "ERROR license file not found: $LicenseSource"
        exit 2
    }
    $root = Get-VendorRoot $LicenseSource
    $lmgrd = Join-Path $root 'winx64\lmgrd.exe'
    if (-not (Test-Path -LiteralPath $lmgrd)) {
        Write-Log "ERROR lmgrd not found: $lmgrd"
        exit 2
    }

    if (-not $Force -and -not (Test-Listen $StandardPort)) {
        $usePort = $StandardPort
        $useLicense = $LicenseSource
        Write-Log "standard port $usePort is free; starting the license as-is (no patching)"
    } else {
        $usePort = $Port
        $useLicense = $null
        Write-Log "standard port $StandardPort unavailable; using fallback port $usePort"
    }

    $patched = Join-Path $WorkDir ("ansyslmd_{0}.lic" -f $Port)
    $lines = Get-Content -LiteralPath $LicenseSource
    $patchedLines = $lines | ForEach-Object {
        if ($_ -match '^SERVER\s+\S+\s+\S+\s+\d+\s*$') { ($_ -replace '\s+\d+\s*$', " $Port") } else { $_ }
    }
    if ($null -eq $useLicense) {
        $needsWrite = $true
        if (Test-Path -LiteralPath $patched) {
            $existing = Get-Content -LiteralPath $patched
            $needsWrite = ($existing -join "`n") -ne ($patchedLines -join "`n")
        }
        if ($needsWrite) {
            Set-Content -LiteralPath $patched -Value $patchedLines -Encoding ascii
            Write-Log "patched license written: $patched (port $usePort)"
        }
        $useLicense = $patched
    }

    Start-Process -FilePath $lmgrd -ArgumentList '-z', '-c', $useLicense `
        -WorkingDirectory (Join-Path $root 'winx64') -WindowStyle Hidden
    Write-Log "started lmgrd on port $usePort"

    $deadline = (Get-Date).AddSeconds($WaitSeconds)
    $ready = $false
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 500
        if (Test-Listen $usePort) {
            $lmgrdPid = Get-LmgrdPid $usePort
            if ($lmgrdPid -and (Test-Vendor $lmgrdPid)) { $ready = $true; break }
        }
    }
    if (-not $ready) {
        Write-Log "ERROR port $usePort / vendor daemon not ready within $WaitSeconds s"
        exit 3
    }

    Write-Log "port $usePort ready (lmgrd pid $lmgrdPid, vendor daemon alive)"
    Set-ClientPort $usePort
    exit 0
}
catch {
    Write-Log ("ERROR {0}" -f $_.Exception.Message)
    exit 1
}
finally {
    if ($lock) { $lock.Dispose() }
}
