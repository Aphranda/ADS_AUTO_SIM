param([string]$Aedt = "$env:ANSYSEM_ROOT261\ansysedt.exe")
$ErrorActionPreference = "Stop"
if (!(Test-Path -LiteralPath $Aedt -PathType Leaf)) { throw "Provide -Aedt with the full path to ansysedt.exe" }
$run = Join-Path $PSScriptRoot ("Run_" + (Get-Date -Format yyyyMMdd_HHmmss))
New-Item -ItemType Directory -Path $run | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'RX1_Slim.aedt') -Destination $run
$scriptPath = Join-Path $run 'solve.py'
$template = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'solve_template.py') -Raw -Encoding UTF8
[IO.File]::WriteAllText($scriptPath,$template.Replace('__RUN_DIR__',$run.Replace("\","/")),[Text.UTF8Encoding]::new($false))
Write-Output "Working in $run"
$proc = Start-Process -FilePath $Aedt -ArgumentList ('-ng -runscriptandexit "' + $scriptPath + '"') -WindowStyle Hidden -PassThru -Wait
$log = Join-Path $run 'status.txt'
if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log }
$out = Join-Path $run 'RX1_Slim.s4p'
if ($proc.ExitCode -ne 0 -or !(Test-Path -LiteralPath $out) -or !(Select-String -LiteralPath $log -Pattern 'exported' -Quiet)) { throw "Check status.txt and solve.log in $run" }
Write-Output "Exported $out. Check convergence separately."
