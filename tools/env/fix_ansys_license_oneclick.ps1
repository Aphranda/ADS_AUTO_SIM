<#
.SYNOPSIS
    Repair the Ansys/HFSS licence port conflict - port-first, no name guessing.

.DESCRIPTION
    1055 is hard-coded in ansyslmd.lic ("SERVER localhost ... 1055"), but any
    process that binds 0.0.0.0:1055 first wins the port.  NI software does that
    at boot (today mxssvr / "NI Configuration Manager", yesterday
    niLXIDiscovery, tomorrow something else), and when NI holds 1055 the Ansys
    client silently talks to NI instead of lmgrd: AEDT starts, HFSS cannot
    insert or solve, and ANSYS_License_Manager dies with SCM 7000/7009.

    Because the squatter changes, this script never matches process or service
    names.  It goes by the port:

      1. lists every process listening on TCP 1055;
      2. maps each one to its Windows service, stops the service (or kills the
         process when it is not a service) and sets the service start type to
         -OwnerStartup (default: Disabled, so it cannot take the port back at
         the next boot); the original start type is saved to evicted.json so
         -Restore can undo it;
      3. waits until 1055 is really bindable, starts Ansys lmgrd directly (the
         ANSYS_License_Manager wrapper never reports SERVICE_RUNNING, so it is
         not a reliable launcher) and verifies the listener is lmgrd with a
         live ansyslmd child;
      4. points ANSYSLMD_LICENSE_FILE at 1055@localhost (User + Machine) and
         removes the old 10570 fallback.

    The repair also installs (by default) a SYSTEM scheduled task that runs
    guard_ansys_license.ps1 at every boot.  The guard applies the same
    port-only rule every 30 s AND starts the licence server whenever 1055 is
    not being served, so a reboot can never leave HFSS without a licence.
    -NoGuard skips the task, -RemoveGuard uninstalls it.

.PARAMETER OwnerStartup
    Start type applied to the service that is squatting on the port:
    Disabled (default, strongest), Manual, or Keep (leave start type alone).

.PARAMETER Restore
    Put every service recorded in evicted.json back to its original start
    type and exit.  Use this before you need NI MAX again.

.PARAMETER InstallGuard
    Register (or refresh) the boot-time guard task.

.PARAMETER RemoveGuard
    Unregister the guard task.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\env\fix_ansys_license_oneclick.ps1 -DryRun

.EXAMPLE
    tools\env\fix_ansys_license.cmd -InstallGuard
#>
[CmdletBinding()]
param(
    [int]$Port = 1055,
    [string]$LicenseFile = 'D:\Hardware\ANSYS\Ansys PLE Licensing 2026 R1\license_files\ansyslmd.lic',
    [string]$ServiceName = 'ANSYS_License_Manager',
    [ValidateSet('Manual', 'Disabled', 'Keep')]
    [string]$OwnerStartup = 'Disabled',
    [switch]$KeepUserWorkaround,
    [switch]$Restore,
    [switch]$InstallGuard,
    [switch]$NoGuard,
    [switch]$RemoveGuard,
    [switch]$KeepNiAutomatic,
    [switch]$DryRun,
    [switch]$NoElevate,
    [switch]$Pause
)

$ErrorActionPreference = 'Stop'
$script:WorkDir = 'D:\Work\SIM\ADS_AUTO_SIM\.simads\license'
$script:LogPath = Join-Path $script:WorkDir 'fix_oneclick.log'
$script:StatePath = Join-Path $script:WorkDir 'evicted_services.json'
$script:TaskName = 'AnsysLicensePortGuard'
$script:Failures = @()
$script:Evicted = @{}

if ($KeepNiAutomatic) { $OwnerStartup = 'Keep' }

function Write-Log {
    param([string]$Message, [string]$Level = 'INFO')
    $line = '{0} [{1}] {2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Level, $Message
    Write-Host $line
    try {
        if (-not (Test-Path $script:WorkDir)) { New-Item -ItemType Directory -Force -Path $script:WorkDir | Out-Null }
        Add-Content -LiteralPath $script:LogPath -Value $line -Encoding utf8
    } catch { }
}

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = [Security.Principal.WindowsPrincipal]::new($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Test-PortFree {
    param([int]$p)
    $listener = $null
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Any, $p)
        $listener.Start()
        $listener.Stop()
        return $true
    } catch {
        if ($listener) { try { $listener.Stop() } catch { } }
        return $false
    }
}

function Get-PortOwners {
    param([int]$p)
    $owners = @()
    foreach ($conn in (Get-NetTCPConnection -LocalPort $p -ErrorAction SilentlyContinue)) {
        if ($conn.OwningProcess -and $conn.OwningProcess -gt 4) { $owners += [int]$conn.OwningProcess }
    }
    return ($owners | Sort-Object -Unique)
}

function Test-AnsysServer {
    # "is this process the HFSS/Ansys licence server?" - decided by where the
    # binary lives / what licence it serves, never by the image name alone:
    # CST, EEsof (ADS) and SolidWorks all run lmgrd.exe on this machine.
    param([int]$procId)
    $p = Get-CimInstance Win32_Process -Filter ("ProcessId={0}" -f $procId) -ErrorAction SilentlyContinue
    if (-not $p) { return $false }
    $root = Split-Path -Parent (Split-Path -Parent $LicenseFile)
    if ($p.Name -eq 'ansyslmd.exe') { return $true }   # only the Ansys vendor daemon uses this name
    if ($p.ExecutablePath -and $p.ExecutablePath.StartsWith($root, 'OrdinalIgnoreCase')) { return $true }
    if ($p.CommandLine -and $p.CommandLine -like '*ansyslmd*') { return $true }
    # non-elevated callers cannot read ExecutablePath of a SYSTEM process, but
    # the service record still tells us where the binary lives
    $svcOf = Get-CimInstance Win32_Service -ErrorAction SilentlyContinue |
        Where-Object { $_.ProcessId -eq $procId } | Select-Object -First 1
    if ($svcOf -and $svcOf.PathName -and $svcOf.PathName.Trim('"').StartsWith($root, 'OrdinalIgnoreCase')) { return $true }
    return $false
}

function Test-Vendor {
    param([int]$lmgrdPid)
    $child = Get-CimInstance Win32_Process -Filter ("ParentProcessId={0}" -f $lmgrdPid) -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -eq 'ansyslmd.exe' }
    return [bool]$child
}

function Load-Evicted {
    if (-not (Test-Path -LiteralPath $script:StatePath)) { return }
    try {
        $json = Get-Content -LiteralPath $script:StatePath -Raw | ConvertFrom-Json
        if ($json.services) {
            foreach ($p in $json.services.PSObject.Properties) { $script:Evicted[$p.Name] = [string]$p.Value }
        }
    } catch { }
}

function Save-Evicted {
    if ($script:Evicted.Count -eq 0) { return }
    $obj = [pscustomobject]@{ services = $script:Evicted }
    $obj | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $script:StatePath -Encoding utf8
}

function Get-LicenseForPort {
    # The shipped .lic says 1055.  If another port is requested, write a copy
    # with the SERVER line patched instead of editing the vendor file.
    param([string]$path, [int]$p)
    $line = Select-String -LiteralPath $path -Pattern '^SERVER\s+\S+\s+\S+\s+(\d+)\s*$' -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $line) { throw "no SERVER line in $path" }
    if ([int]$line.Matches[0].Groups[1].Value -eq $p) { return $path }
    $patched = Join-Path $script:WorkDir ('ansyslmd_{0}.lic' -f $p)
    $text = Get-Content -LiteralPath $path | ForEach-Object {
        if ($_ -match '^SERVER\s+\S+\s+\S+\s+\d+\s*$') { $_ -replace '\s+\d+\s*$', (' ' + $p) } else { $_ }
    }
    Set-Content -LiteralPath $patched -Value $text -Encoding ascii
    Write-Log ('patched licence written: {0} (port {1})' -f $patched, $p)
    return $patched
}

function Start-AnsysServer {
    param([int]$p)
    $root = Split-Path -Parent (Split-Path -Parent $LicenseFile)
    $lmgrd = Join-Path $root 'winx64\lmgrd.exe'
    if (-not (Test-Path -LiteralPath $lmgrd)) { throw "lmgrd not found: $lmgrd" }
    if (-not (Test-Path -LiteralPath $LicenseFile)) { throw "licence file not found: $LicenseFile" }

    # stale Ansys lmgrds (never by name alone: CST / EEsof / SolidWorks also run
    # lmgrd.exe on this box, so match the install path or the licence argument)
    foreach ($proc in (Get-CimInstance Win32_Process -Filter "Name='lmgrd.exe'" -ErrorAction SilentlyContinue)) {
        $isOurs = ($proc.ExecutablePath -and $proc.ExecutablePath.StartsWith($root, 'OrdinalIgnoreCase')) -or
                  ($proc.CommandLine -and $proc.CommandLine -like '*ansyslmd*')
        if (-not $isOurs) { continue }
        $listening = Get-NetTCPConnection -OwningProcess $proc.ProcessId -State Listen -ErrorAction SilentlyContinue
        if ($listening) { continue }
        Write-Log ('removing stale Ansys lmgrd pid {0} (holds no port)' -f $proc.ProcessId)
        if (-not $DryRun) { Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue }
    }

    $useLicense = Get-LicenseForPort -path $LicenseFile -p $p
    # Start-Process joins -ArgumentList with spaces and does NOT quote: the
    # licence path contains spaces, so quote it explicitly or lmgrd silently
    # falls back to C:\flexlm\license.dat.
    $lmgrdLog = Join-Path $script:WorkDir 'lmgrd.log'
    Start-Process -FilePath $lmgrd -ArgumentList '-z', '-c', ('"{0}"' -f $useLicense), '-l', ('"{0}"' -f $lmgrdLog) `
        -WorkingDirectory (Join-Path $root 'winx64') -WindowStyle Hidden
    Write-Log ('launched lmgrd with {0}' -f $useLicense)

    $deadline = (Get-Date).AddSeconds(40)
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 500
        $conn = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $conn) { continue }
        $owner = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
        if ($owner -and $owner.ProcessName -eq 'lmgrd') {
            $vendor = Get-CimInstance Win32_Process -Filter ("ParentProcessId={0}" -f $conn.OwningProcess) -ErrorAction SilentlyContinue |
                Where-Object { $_.Name -eq 'ansyslmd.exe' }
            if ($vendor) {
                Write-Log ('TCP {0} served by lmgrd pid {1} with ansyslmd' -f $p, $conn.OwningProcess)
                return $true
            }
        }
    }
    return $false
}

# ---------------------------------------------------------------------------
# elevation
# ---------------------------------------------------------------------------
if (-not (Test-Admin) -and -not $DryRun) {
    if ($NoElevate) {
        Write-Log 'not elevated and -NoElevate given; cannot stop services' 'FAIL'
        exit 5
    }
    Write-Log 'not elevated -> relaunching with UAC prompt'
    $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $PSCommandPath), '-Port', $Port)
    if ($OwnerStartup -ne 'Disabled') { $argList += @('-OwnerStartup', $OwnerStartup) }
    if ($KeepUserWorkaround) { $argList += '-KeepUserWorkaround' }
    if ($Restore) { $argList += '-Restore' }
    if ($InstallGuard) { $argList += '-InstallGuard' }
    if ($NoGuard) { $argList += '-NoGuard' }
    if ($RemoveGuard) { $argList += '-RemoveGuard' }
    $argList += '-Pause'
    try {
        Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $argList | Out-Null
        exit 0
    } catch {
        Write-Log ('UAC cancelled or failed: {0}' -f $_.Exception.Message) 'FAIL'
        exit 5
    }
}

Write-Log '=== Ansys licence port repair (port-first) ==='
Write-Log ('port={0} ownerStartup={1} dryrun={2}' -f $Port, $OwnerStartup, $DryRun)
Load-Evicted

# ---------------------------------------------------------------------------
# restore / guard management (no port work)
# ---------------------------------------------------------------------------
if ($RemoveGuard) {
    $task = Get-ScheduledTask -TaskName $script:TaskName -ErrorAction SilentlyContinue
    if ($task) {
        if ($DryRun) { Write-Log ('dry-run: would unregister task {0}' -f $script:TaskName) }
        else { Unregister-ScheduledTask -TaskName $script:TaskName -Confirm:$false; Write-Log ('unregistered task {0}' -f $script:TaskName) }
    } else {
        Write-Log ('task {0} not present' -f $script:TaskName)
    }
}

if ($Restore) {
    # restore means "hand 1055 back to NI": drop the guard first (it would just
    # disable the services again) and stop our daemon so NI can bind.
    if (Get-ScheduledTask -TaskName $script:TaskName -ErrorAction SilentlyContinue) {
        if ($DryRun) { Write-Log ('dry-run: would unregister task {0}' -f $script:TaskName) }
        else { Unregister-ScheduledTask -TaskName $script:TaskName -Confirm:$false; Write-Log ('unregistered guard task {0}' -f $script:TaskName) }
    }
    $ansysRoot = Split-Path -Parent (Split-Path -Parent $LicenseFile)
    foreach ($proc in (Get-CimInstance Win32_Process -Filter "Name='lmgrd.exe'" -ErrorAction SilentlyContinue)) {
        $isOurs = ($proc.ExecutablePath -and $proc.ExecutablePath.StartsWith($ansysRoot, 'OrdinalIgnoreCase')) -or
                  ($proc.CommandLine -and $proc.CommandLine -like '*ansyslmd*')
        if (-not $isOurs) { continue }
        if ($DryRun) { Write-Log ('dry-run: would stop Ansys lmgrd pid {0}' -f $proc.ProcessId) }
        else { Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue; Write-Log ('stopped Ansys lmgrd pid {0}' -f $proc.ProcessId) }
    }
    if ($script:Evicted.Count -eq 0) {
        Write-Log 'nothing recorded in evicted_services.json'
    } else {
        foreach ($name in @($script:Evicted.Keys)) {
            $target = $script:Evicted[$name]
            if ($DryRun) { Write-Log ('dry-run: would set {0} start type -> {1}' -f $name, $target); continue }
            try {
                Set-Service -Name $name -StartupType $target
                Write-Log ('restored {0} start type -> {1}' -f $name, $target)
            } catch {
                Write-Log ('could not restore {0}: {1}' -f $name, $_.Exception.Message) 'WARN'
            }
        }
        if (-not $DryRun) {
            Remove-Item -LiteralPath $script:StatePath -Force -ErrorAction SilentlyContinue
            Write-Log 'evicted_services.json removed'
        }
    }
    if ($Pause) { Read-Host 'Press Enter to close' | Out-Null }
    exit 0
}

# ---------------------------------------------------------------------------
# 1. free the port - by port, not by name
# ---------------------------------------------------------------------------
$owners = Get-PortOwners -p $Port
if ($owners.Count -eq 0) {
    Write-Log ('TCP {0} is already free' -f $Port)
} else {
    Write-Log ('TCP {0} owners: {1}' -f $Port, ($owners -join ', '))
}

foreach ($procId in $owners) {
    $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if (-not $proc) { continue }
    if (Test-AnsysServer $procId) {
        Write-Log ('PID {0} ({1}) is the Ansys licence server itself; leaving it alone' -f $procId, $proc.ProcessName)
        continue
    }
    $svc = Get-CimInstance Win32_Service -ErrorAction SilentlyContinue |
        Where-Object { $_.ProcessId -eq $procId } | Select-Object -First 1
    if ($svc -and $svc.Name -eq $ServiceName) {
        Write-Log ('PID {0} is {1}; left alone' -f $procId, $ServiceName)
        continue
    }
    if ($DryRun) {
        if ($svc) { Write-Log ('dry-run: would Stop-Service {0} and set start type {1}' -f $svc.Name, $OwnerStartup) }
        else { Write-Log ('dry-run: would kill PID {0} ({1})' -f $procId, $proc.ProcessName) }
        continue
    }
    try {
        if ($svc) {
            Write-Log ('PID {0} ({1}) belongs to service "{2}" [{3}]' -f $procId, $proc.ProcessName, $svc.Name, $svc.State)
            if ($svc.State -eq 'Running') { Stop-Service -Name $svc.Name -Force }
            if ($OwnerStartup -ne 'Keep' -and $svc.StartMode -ne $OwnerStartup) {
                if (-not $script:Evicted.ContainsKey($svc.Name)) { $script:Evicted[$svc.Name] = $svc.StartMode }
                Set-Service -Name $svc.Name -StartupType $OwnerStartup
                Write-Log ('service {0} start type {1} -> {2} (undo: -Restore)' -f $svc.Name, $svc.StartMode, $OwnerStartup)
            }
            Write-Log ('stopped service {0}' -f $svc.Name)
        } else {
            Write-Log ('PID {0} ({1}) is not a service; killing it' -f $procId, $proc.ProcessName)
            Stop-Process -Id $procId -Force
        }
    } catch {
        Write-Log ('failed to evict PID {0}: {1}' -f $procId, $_.Exception.Message) 'WARN'
        $script:Failures += "evict $procId"
    }
}

if ($DryRun) {
    Write-Log 'dry-run: stopping before making changes'
    if ($Pause) { Read-Host 'Press Enter to close' | Out-Null }
    exit 0
}

Save-Evicted

# if 1055 is already served by our own daemon, keep it instead of fighting it
$alreadyServed = $false
$listen = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listen -and (Test-AnsysServer $listen.OwningProcess)) {
    $alreadyServed = $true
    Write-Log ('TCP {0} is already served by the Ansys licence server (pid {1}); not starting another' -f $Port, $listen.OwningProcess)
} else {
    $deadline = (Get-Date).AddSeconds(20)
    while ((Get-Date) -lt $deadline) {
        if (Test-PortFree -p $Port) { break }
        Start-Sleep -Milliseconds 500
    }
    if (-not (Test-PortFree -p $Port)) {
        Write-Log ('TCP {0} is still occupied after eviction' -f $Port) 'FAIL'
        Write-Log 'check Get-NetTCPConnection -LocalPort 1055 and the owning service; the guard task cannot win either'
        exit 2
    }
    Write-Log ('TCP {0} is free' -f $Port)
}

# ---------------------------------------------------------------------------
# 2. start the licence server on the freed port
# ---------------------------------------------------------------------------
if (-not $alreadyServed) {
    if (Get-Service -Name $ServiceName -ErrorAction SilentlyContinue) {
        # the wrapper never reports SERVICE_RUNNING -> only SCM 7009 at every boot
        try {
            $svcNow = Get-CimInstance Win32_Service -Filter ("Name='{0}'" -f $ServiceName)
            if ($svcNow.StartMode -eq 'Auto') {
                Set-Service -Name $ServiceName -StartupType Manual
                Write-Log ('service {0} start type Auto -> Manual (its wrapper cannot report status)' -f $ServiceName)
            }
        } catch { }
    }

    try {
        $ok = Start-AnsysServer -p $Port
    } catch {
        Write-Log ('could not start the licence server: {0}' -f $_.Exception.Message) 'FAIL'
        exit 3
    }
    if (-not $ok) {
        Write-Log ('TCP {0} did not come up as lmgrd+ansyslmd within 40 s' -f $Port) 'FAIL'
        exit 4
    }
}

# final assertion: 1055 really belongs to the Ansys server, not to a squatter
$final = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $final -or -not (Test-AnsysServer $final.OwningProcess) -or -not (Test-Vendor $final.OwningProcess)) {
    Write-Log ('TCP {0} is not served by lmgrd+ansyslmd after the repair' -f $Port) 'FAIL'
    exit 6
}

# ---------------------------------------------------------------------------
# 3. client environment + remove the 10570 workaround
# ---------------------------------------------------------------------------
$target = '{0}@localhost' -f $Port
foreach ($scope in 'User', 'Machine') {
    try {
        [Environment]::SetEnvironmentVariable('ANSYSLMD_LICENSE_FILE', $target, $scope)
        Write-Log ('ANSYSLMD_LICENSE_FILE ({0}) = {1}' -f $scope, $target)
    } catch {
        Write-Log ('could not set {0} env: {1}' -f $scope, $_.Exception.Message) 'WARN'
    }
}

if (-not $KeepUserWorkaround) {
    Remove-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name 'AnsysLicenseDaemon10570' -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath (Join-Path ([Environment]::GetFolderPath('Startup')) 'Ansys License Daemon (port 10570).lnk') -ErrorAction SilentlyContinue
    Get-CimInstance Win32_Process -Filter "Name='lmgrd.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like '*ansyslmd_10570.lic*' } |
        ForEach-Object {
            try { Stop-Process -Id $_.ProcessId -Force; Write-Log ('stopped old 10570 daemon pid {0}' -f $_.ProcessId) } catch { }
        }
    Write-Log 'removed the user-level 10570 workaround'
}

# ---------------------------------------------------------------------------
# 4. boot guard (same port-only rule): evicts squatters AND (re)starts the
#    licence server whenever 1055 is not served, so a reboot never leaves HFSS
#    without a licence.
# ---------------------------------------------------------------------------
if (-not $NoGuard -and -not $RemoveGuard) {
    $guard = Join-Path $PSScriptRoot 'guard_ansys_license.ps1'
    if (-not (Test-Path -LiteralPath $guard)) {
        Write-Log ('guard script not found: {0}' -f $guard) 'FAIL'
    } else {
        $guardArgs = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -Port {1} -LicenseFile "{2}"' -f $guard, $Port, $LicenseFile
        $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $guardArgs
        $trigger = New-ScheduledTaskTrigger -AtStartup
        $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
            -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
        $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
        Register-ScheduledTask -TaskName $script:TaskName -Action $action -Trigger $trigger `
            -Settings $settings -Principal $principal -Force `
            -Description 'Keeps TCP 1055 served by the Ansys lmgrd; evicts whatever else binds it.' | Out-Null
        Write-Log ('registered scheduled task {0} (at startup, SYSTEM)' -f $script:TaskName)
        Start-ScheduledTask -TaskName $script:TaskName -ErrorAction SilentlyContinue
        Write-Log ('started task {0}' -f $script:TaskName)
    }
}

# ---------------------------------------------------------------------------
# summary
# ---------------------------------------------------------------------------
if ($script:Failures.Count -gt 0) {
    Write-Log ('finished with warnings: {0}' -f ($script:Failures -join '; ')) 'WARN'
} else {
    Write-Log 'finished: 1055 is served by the Ansys licence server'
}
Write-Log 'note: already-open applications keep the old environment; restart AEDT (or sign out/in) before testing.'
Write-Log ('log: {0}' -f $script:LogPath)
if ($Pause) { Read-Host 'Press Enter to close' | Out-Null }
exit 0
