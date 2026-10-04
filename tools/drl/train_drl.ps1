<#
Train the Tsinghua DRL planner on one window (R1). Run from the repo root.
    powershell -ExecutionPolicy Bypass -File tools\drl\train_drl.ps1 -Smoke            # 2-5 min test
    powershell -ExecutionPolicy Bypass -File tools\drl\train_drl.ps1                   # full Epworth run
    powershell -ExecutionPolicy Bypass -File tools\drl\train_drl.ps1 -Resume           # continue after a restart
Results: train_data\<Slum>\rl-ngnn\<Cfg>\<Seed>\ (models\, log\, tb\, plan\)
#>
param(
    [string]$Slum = "Epworth_Demo",
    [string]$Cfg = "demo",
    [int]$Seed = 0,
    [int]$Threads = 1,     # >1 uses multiprocessing; untested on Windows (see docs/TRAINING_LAPTOP.md)
    [switch]$Smoke,
    [switch]$Resume,
    [switch]$Cpu
)

$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)   # tools\drl -> repo root
$Repo = Join-Path $Root "road-planning-for-slums"
$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py) -or -not (Test-Path $Repo)) {
    Write-Host "Run tools\drl\setup_drl.ps1 first." -ForegroundColor Red; exit 1
}

$OutRoot = Join-Path $Root "train_data"
if ($Smoke) { $Cfg = "smoke"; $OutRoot = Join-Path $Root "train_data_smoke" }
$RunDir = Join-Path $OutRoot "$Slum\rl-ngnn\$Cfg\$Seed"

$iteration = "0"
if ($Resume) {
    $last = Get-ChildItem (Join-Path $RunDir "models") -Filter "iteration_*.p" -ErrorAction SilentlyContinue |
            Sort-Object Name | Select-Object -Last 1
    if ($null -eq $last) { Write-Host "No checkpoint in $RunDir\models - starting from 0." }
    else { $iteration = [string][int]($last.BaseName -replace "iteration_", ""); Write-Host "Resuming from $($last.Name)" }
}

$env:OMP_NUM_THREADS = "1"
$env:UPDATE_THREADS = [string][Environment]::ProcessorCount   # PPO update uses all cores (patch fix 5)
$argsList = @("-m", "road_planning.train", "--slum_name", $Slum, "--cfg", $Cfg,
              "--global_seed", $Seed, "--num_threads", $Threads,
              "--root_dir", $OutRoot, "--iteration", $iteration)
if ($Cpu) { $argsList += "--nouse_nvidia_gpu" }

New-Item -ItemType Directory -Force $RunDir | Out-Null
$console = Join-Path $RunDir ("console_{0}.txt" -f (Get-Date -Format "yyyyMMdd_HHmmss"))
Write-Host "Training $Slum cfg=$Cfg seed=$Seed threads=$Threads from iteration $iteration"
Write-Host "Console copy: $console"

Push-Location $Repo   # the Tsinghua code reads data\ and road_planning\cfg\ relative to cwd
try {
    $start = Get-Date
    & $Py @argsList 2>&1 | ForEach-Object { $line = "$_"; $line; Add-Content -Path $console -Value $line -Encoding UTF8 }
    $code = $LASTEXITCODE
} finally { Pop-Location }

$mins = [math]::Round(((Get-Date) - $start).TotalMinutes, 1)
if ($code -ne 0) { Write-Host "`nExited with code $code after $mins min. Send $console to the team." -ForegroundColor Red; exit $code }

# Export the trained plan (built roads + NR/AD/SC metrics) for R1 scoring
$PlanOut = Join-Path $Root "plans\${Slum}_${Cfg}_seed${Seed}_ckpt-best"
Push-Location $Repo
try {
    & $Py (Join-Path $Root "tools\drl\drl_export_plan.py") --slum $Slum --cfg $Cfg --seed $Seed `
        --root_dir $OutRoot --checkpoint best --out $PlanOut 2>&1 |
        ForEach-Object { $line = "$_"; $line; Add-Content -Path $console -Value $line -Encoding UTF8 }
    $ecode = $LASTEXITCODE
} finally { Pop-Location }
if ($ecode -ne 0) { Write-Host "`nTraining OK but plan export failed. Send $console to the team." -ForegroundColor Red; exit $ecode }
Write-Host "`nDone in $mins min. Checkpoints: $RunDir\models   Plan: $PlanOut" -ForegroundColor Green
