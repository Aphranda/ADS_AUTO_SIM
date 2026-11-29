# Register the boot guard task and report the outcome to a file.
# Runs elevated (launched via UAC); writes task_install_result.txt next to the other logs.
$out = 'D:\Work\SIM\ADS_AUTO_SIM\.simads\license\task_install_result.txt'
$guard = 'D:\Work\SIM\ADS_AUTO_SIM\tools\env\guard_ansys_license.ps1'
$lic = 'D:\Hardware\ANSYS\Ansys PLE Licensing 2026 R1\license_files\ansyslmd.lic'
$name = 'AnsysLicensePortGuard'

try {
    "started: ps=$($PSVersionTable.PSVersion) user=$([Security.Principal.WindowsIdentity]::GetCurrent().Name)" | Set-Content -LiteralPath $out
    $arg = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -Port 1055 -LicenseFile "{1}"' -f $guard, $lic
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arg
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest

    Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger `
        -Settings $settings -Principal $principal -Force -ErrorAction Stop | Out-Null

    $t = Get-ScheduledTask -TaskName $name -ErrorAction Stop
    "OK registered: state=$($t.State) user=$($t.Principal.UserId) logon=$($t.Principal.LogonType)" | Add-Content -LiteralPath $out
    $ti = Get-ScheduledTaskInfo -TaskName $name
    "info: lastRun=$($ti.LastRunTime) lastResult=$($ti.LastTaskResult)" | Add-Content -LiteralPath $out
    Start-ScheduledTask -TaskName $name -ErrorAction Stop
    "OK started" | Add-Content -LiteralPath $out
} catch {
    "FAIL $($_.Exception.GetType().Name): $($_.Exception.Message)" | Add-Content -LiteralPath $out
}
