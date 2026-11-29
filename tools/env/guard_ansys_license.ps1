<#
.SYNOPSIS
    Keep TCP 1055 served by the Ansys lmgrd - whichever process tries to take it.

.DESCRIPTION
    The squatter changes: NI Configuration Manager (mxssvr) today, NI-VISA's
    LXI Discovery (niLXIDiscovery) yesterday, some other NI component tomorrow.
    Names are therefore useless here; the rule is purely positional:

        who is listening on 1055?
          - nobody                  -> start lmgrd
          - lmgrd + ansyslmd alive  -> fine, do nothing
          - anything else           -> stop it (its service, or kill the process),
                                       then start lmgrd

    Services that get evicted are set to Disabled and their original start type
    is recorded in evicted_services.json, so `fix_ansys_license_oneclick.ps1
    -Restore` can hand them back (needed before using NI MAX again).
    Use -LeaveStartMode to stop the squatter without touching its start type.

    Run it from the SYSTEM scheduled task installed by
    `fix_ansys_license_oneclick.ps1 -InstallGuard` (at startup, loops forever).
    It can also be run by hand: -Once does a single round.

.PARAMETER IntervalSeconds
    Delay between rounds when running as a loop (default 30).

.PARAMETER Once
    Run exactly one round and exit (for manual checks and tests).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\env\guard_ansys_license.ps1 -Once -WhatIf:$false
#>
[CmdletBinding()]
param(
    [int]$Port = 1055,
    [string]$LicenseFile = 'D:\Hardware\ANSYS\Ansys PLE Licensing 2026 R1\license_files\ansyslmd.lic',
    [string]$WorkDir = 'D:\Work\SIM\ADS_AUTO_SIM\.simads\license',
    [int]$IntervalSeconds = 30,
    [switch]$Once,
    [switch]$LeaveStartMode
)

$ErrorActionPreference = 'Continue'
$log = Join-Path $WorkDir 'guard.log'
$statePath = Join-Path $WorkDir 'evicted_services.json'
$mutexName = 'Global\AnsysLicensePortGuard'

if (-not (Test-Path -LiteralPath $WorkDir)) { New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null }

function Write-Log {
    param([string]$Message, [string]$Level = 'INFO')
    $line = '{0} [{1}] {2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Level, $Message
    try {
        if ((Test-Path -LiteralPath $log) -and (Get-Item -LiteralPath $log).Length -gt 1MB) {
            Move-Item -LiteralPath $log -Destination ($log + '.1') -Force
        }
        Add-Content -LiteralPath $log -Value $line -Encoding utf8
    } catch { }
}

function Get-Owner {
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $conn) { return $null }
    return [pscustomobject]@{ Pid = [int]$conn.OwningProcess; Process = (Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue) }
}

function Test-Vendor {
    param([int]$lmgrdPid)
    $child = Get-CimInstance Win32_Process -Filter ("ParentProcessId={0}" -f $lmgrdPid) -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -eq 'ansyslmd.exe' }
    return [bool]$child
}

function Test-AnsysServer {
    # Keep the HFSS/Ansys licence process, stop everything else.  Identity comes
    # from the install path or the licence argument, not from the image name -
    # CST, EEsof (ADS) and SolidWorks also run lmgrd.exe here.
    param([int]$procId)
    $p = Get-CimInstance Win32_Process -Filter ("ProcessId={0}" -f $procId) -ErrorAction SilentlyContinue
    if (-not $p) { return $false }
    $root = Split-Path -Parent (Split-Path -Parent $LicenseFile)
    if ($p.Name -eq 'ansyslmd.exe') { return $true }
    if ($p.ExecutablePath -and $p.ExecutablePath.StartsWith($root, 'OrdinalIgnoreCase')) { return $true }
    if ($p.CommandLine -and $p.CommandLine -like '*ansyslmd*') { return $true }
    $svcOf = Get-CimInstance Win32_Service -ErrorAction SilentlyContinue |
        Where-Object { $_.ProcessId -eq $procId } | Select-Object -First 1
    if ($svcOf -and $svcOf.PathName -and $svcOf.PathName.Trim('"').StartsWith($root, 'OrdinalIgnoreCase')) { return $true }
    return $false
}

function Get-LicenseForPort {
    param([string]$path, [int]$p)
    $line = Select-String -LiteralPath $path -Pattern '^SERVER\s+\S+\s+\S+\s+(\d+)\s*$' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $line) { throw "no SERVER line in $path" }
    if ([int]$line.Matches[0].Groups[1].Value -eq $p) { return $path }
    $patched = Join-Path $WorkDir ('ansyslmd_{0}.lic' -f $p)
    $text = Get-Content -LiteralPath $path | ForEach-Object {
        if ($_ -match '^SERVER\s+\S+\s+\S+\s+\d+\s*$') { $_ -replace '\s+\d+\s*$', (' ' + $p) } else { $_ }
    }
    Set-Content -LiteralPath $patched -Value $text -Encoding ascii
    return $patched
}

function Start-Server {
    $root = Split-Path -Parent (Split-Path -Parent $LicenseFile)
    $lmgrd = Join-Path $root 'winx64\lmgrd.exe'
    if (-not (Test-Path -LiteralPath $lmgrd)) { throw "lmgrd not found: $lmgrd" }

    # drop stale Ansys lmgrds only; CST / EEsof / SolidWorks lmgrd.exe must live
    foreach ($proc in (Get-CimInstance Win32_Process -Filter "Name='lmgrd.exe'" -ErrorAction SilentlyContinue)) {
        $isOurs = ($proc.ExecutablePath -and $proc.ExecutablePath.StartsWith($root, 'OrdinalIgnoreCase')) -or
                  ($proc.CommandLine -and $proc.CommandLine -like '*ansyslmd*')
        if (-not $isOurs) { continue }
        if (Get-NetTCPConnection -OwningProcess $proc.ProcessId -State Listen -ErrorAction SilentlyContinue) { continue }
        Write-Log ('removing stale Ansys lmgrd pid {0}' -f $proc.ProcessId)
        Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
    }

    $use = Get-LicenseForPort -path $LicenseFile -p $Port
    # -ArgumentList is space-joined without quoting; the licence path has spaces
    $lmgrdLog = Join-Path $WorkDir 'lmgrd.log'
    Start-Process -FilePath $lmgrd -ArgumentList '-z', '-c', ('"{0}"' -f $use), '-l', ('"{0}"' -f $lmgrdLog) `
        -WorkingDirectory (Join-Path $root 'winx64') -WindowStyle Hidden
    Write-Log ('launched lmgrd ({0})' -f $use)

    $deadline = (Get-Date).AddSeconds(45)
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 500
        $o = Get-Owner
        if ($o -and $o.Process -and $o.Process.ProcessName -eq 'lmgrd' -and (Test-Vendor $o.Pid)) {
            Write-Log ('{0} ready: lmgrd pid {1} + ansyslmd' -f $Port, $o.Pid)
            return $true
        }
    }
    Write-Log 'lmgrd did not come up on 1055 within 45 s' 'WARN'
    return $false
}

function Remove-Squatter {
    param($owner)
    $procId = $owner.Pid
    $procName = if ($owner.Process) { $owner.Process.ProcessName } else { '?' }
    $svc = Get-CimInstance Win32_Service -ErrorAction SilentlyContinue |
        Where-Object { $_.ProcessId -eq $procId } | Select-Object -First 1

    if (-not $svc) {
        Write-Log ('1055 held by non-service {0} (pid {1}); killing' -f $procName, $procId)
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        return
    }

    Write-Log ('1055 held by service {0} ({1}, pid {2})' -f $svc.Name, $procName, $procId)
    try { Stop-Service -Name $svc.Name -Force -ErrorAction SilentlyContinue } catch { }

    if (-not $LeaveStartMode -and $svc.StartMode -ne 'Disabled') {
        try {
            $map = @{}
            if (Test-Path -LiteralPath $statePath) {
                $json = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
                if ($json.services) { foreach ($p in $json.services.PSObject.Properties) { $map[$p.Name] = [string]$p.Value } }
            }
            if (-not $map.ContainsKey($svc.Name)) { $map[$svc.Name] = $svc.StartMode }
            ([pscustomobject]@{ services = $map }) | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $statePath -Encoding utf8
            Set-Service -Name $svc.Name -StartupType Disabled
            Write-Log ('service {0} start type {1} -> Disabled (undo with fix_ansys_license_oneclick.ps1 -Restore)' -f $svc.Name, $svc.StartMode)
        } catch {
            Write-Log ('could not disable {0}: {1}' -f $svc.Name, $_.Exception.Message) 'WARN'
        }
    }
}

$mutex = $null
if (-not $Once) {
    $mutex = New-Object System.Threading.Mutex($false, $mutexName)
    if (-not $mutex.WaitOne(0)) { exit 0 }   # another guard instance owns the port
}

try {
    while ($true) {
        try {
            # every socket on the port, whatever its state: a squatter may hold
            # 0.0.0.0:1055 as "Bound" without ever calling listen(), and that
            # still blocks lmgrd.
            $conns = @(Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue)
            $pids = @($conns | Where-Object { $_.OwningProcess -gt 4 } |
                Select-Object -ExpandProperty OwningProcess -Unique)

            $goodLmgrd = $null
            $badLmgrd = @()
            $squatters = @()
            foreach ($procId in $pids) {
                $p = Get-Process -Id $procId -ErrorAction SilentlyContinue
                if (-not $p) { continue }
                if (Test-AnsysServer $procId) {
                    if ($p.ProcessName -eq 'ansyslmd') { continue }   # vendor daemon on the base port: leave it
                    $listening = $conns | Where-Object { $_.OwningProcess -eq $procId -and $_.State -eq 'Listen' }
                    if ($listening -and (Test-Vendor $procId)) { $goodLmgrd = $procId } else { $badLmgrd += $procId }
                } else {
                    $squatters += [pscustomobject]@{ Pid = $procId; Process = $p }
                }
            }

            if ($goodLmgrd) {
                # healthy: stay quiet so the log only records real events
            } else {
                if ($conns.Count -eq 0) { Write-Log ('{0} is free; starting the licence server' -f $Port) }
                foreach ($s in $squatters) { Remove-Squatter $s }
                foreach ($procId in $badLmgrd) {
                    Write-Log ('lmgrd pid {0} listens without ansyslmd; restarting it' -f $procId)
                    Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
                }
                if ($squatters.Count -gt 0 -or $badLmgrd.Count -gt 0) { Start-Sleep -Seconds 2 }
                Start-Server | Out-Null
            }
        } catch {
            Write-Log ('round failed: {0}' -f $_.Exception.Message) 'WARN'
        }

        if ($Once) { break }
        Start-Sleep -Seconds $IntervalSeconds
    }
} finally {
    if ($mutex) { try { $mutex.ReleaseMutex() } catch { }; $mutex.Dispose() }
}
