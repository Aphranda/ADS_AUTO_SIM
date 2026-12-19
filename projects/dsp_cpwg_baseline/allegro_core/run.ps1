param([ValidateSet("rect","conformal")][string]$Mode="rect", [string]$RunId)
$ErrorActionPreference = "Stop"
$base = Join-Path $PSScriptRoot "workflows"
$source = $null
foreach ($folder in (Get-ChildItem $base -Directory | Sort-Object Name -Descending)) {
    if ($RunId -and $folder.Name -ne $RunId) { continue }
    $model = Join-Path $folder.FullName $Mode
    $report = Join-Path $model "audit.json"
    if ((Test-Path $report) -and ((Get-Content $report -Raw | ConvertFrom-Json).status -in "PASS","REVIEW")) {
        $source = Join-Path $model "model.brd"
        break
    }
}
if (!$source) { throw "Run the GND workflow for $Mode first" }
Write-Output "Input: $source"
$run = Join-Path $PSScriptRoot ("run_" + (Get-Date -Format "yyyyMMdd_HHmmss_fff"))
New-Item -ItemType Directory -Path $run | Out-Null
foreach ($name in "edit.il","settings.il","run.scr") {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $run
}
Copy-Item -LiteralPath $source -Destination (Join-Path $run "model.brd")
$process = Start-Process -FilePath "allegro.exe" -ArgumentList "-nograph -s run.scr model.brd" -WorkingDirectory $run -WindowStyle Hidden -PassThru -Wait
$log = Join-Path $run "edit.log"
if ($process.ExitCode -ne 0 -or !(Test-Path $log) -or (Get-Content $log -Tail 1) -ne "OK") {
    throw "Check edit.log and allegro.jrl in $run"
}
Write-Output "Readback: $log"
if (Test-Path (Join-Path $run "variant.brd")) { Write-Output "New board: $run\variant.brd" }
