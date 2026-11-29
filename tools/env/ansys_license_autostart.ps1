# Register / inspect the user-level autostart for the Ansys license daemon.
#
# The machine has no admin rights available, so the license cannot be moved back
# to the stock service (ANSYS_License_Manager) while NI's niLxiDiscovery keeps
# TCP 1055.  Instead the daemon is started in the user session on 10570:
#   * a Startup-folder shortcut (runs at logon)
#   * an HKCU Run entry (backup trigger, same logon moment)
# Both call tools\env\start_ansys_license.ps1, which is idempotent.

param(
    [ValidateSet('install', 'remove', 'status')]
    [string]$Action = 'status'
)

$ErrorActionPreference = 'Stop'
$script = 'D:\Work\SIM\ADS_AUTO_SIM\tools\env\start_ansys_license.ps1'
$runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$runName = 'AnsysLicenseDaemon10570'
$startup = [Environment]::GetFolderPath('Startup')
$lnk = Join-Path $startup 'Ansys License Daemon (port 10570).lnk'

function Write-Status {
    Write-Host "== autostart entries =="
    $folder = Test-Path -LiteralPath $lnk
    Write-Host ("startup folder : {0}  {1}" -f $folder, $lnk)
    $runValue = (Get-ItemProperty -Path $runKey -Name $runName -ErrorAction SilentlyContinue).$runName
    Write-Host ("HKCU Run       : {0}" -f ($(if ($runValue) { $runValue } else { '(missing)' })))

    Write-Host "== license endpoint =="
    foreach ($port in 1055, 10570) {
        $listen = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object LocalPort -eq $port
        if ($listen) {
            Write-Host ("port {0} : listening (pid {1})" -f $port, ($listen | Select-Object -First 1).OwningProcess)
        } else {
            Write-Host ("port {0} : closed" -f $port)
        }
    }
    Write-Host ("user env  ANSYSLMD_LICENSE_FILE = {0}" -f [Environment]::GetEnvironmentVariable('ANSYSLMD_LICENSE_FILE', 'User'))
    Write-Host ("machine env ANSYSLMD_LICENSE_FILE = {0}" -f [Environment]::GetEnvironmentVariable('ANSYSLMD_LICENSE_FILE', 'Machine'))

    Write-Host "== daemon process =="
    $procs = Get-CimInstance Win32_Process -Filter "Name='lmgrd.exe'" |
        Where-Object { $_.CommandLine -like '*ansyslmd_10570.lic*' }
    if ($procs) { $procs | Select-Object ProcessId, CreationDate | Format-Table -AutoSize | Out-String | Write-Host }
    else { Write-Host "(no lmgrd on the 10570 license)" }

    $logPath = 'D:\Work\SIM\ADS_AUTO_SIM\.simads\license\lmgrd_autostart.log'
    if (Test-Path $logPath) {
        Write-Host "== last log lines =="
        Get-Content $logPath | Select-Object -Last 3 | ForEach-Object { Write-Host "  $_" }
    }
}

switch ($Action) {
    'install' {
        if (-not (Test-Path -LiteralPath $script)) { throw "missing $script" }
        # 1. HKCU Run entry (no admin required)
        Set-ItemProperty -Path $runKey -Name $runName -Value (
            'powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}"' -f $script
        )
        # 2. Startup folder shortcut (kept as a second trigger)
        $ws = New-Object -ComObject WScript.Shell
        $s = $ws.CreateShortcut($lnk)
        $s.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
        $s.Arguments = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}"' -f $script
        $s.WorkingDirectory = 'D:\Work\SIM\ADS_AUTO_SIM'
        $s.WindowStyle = 7
        $s.Description = 'Start Ansys license daemon on port 10570'
        $s.Save()
        Write-Host "installed: HKCU Run + Startup shortcut"
        Write-Status
    }
    'remove' {
        Remove-ItemProperty -Path $runKey -Name $runName -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $lnk -ErrorAction SilentlyContinue
        Write-Host "removed autostart entries"
        Write-Status
    }
    default { Write-Status }
}
