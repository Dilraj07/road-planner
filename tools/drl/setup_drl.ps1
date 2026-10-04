<#
One-time setup of the Tsinghua DRL baseline on a Windows laptop (R1).
Run from the repo root:
    powershell -ExecutionPolicy Bypass -File tools\drl\setup_drl.ps1
Optional:  -Cuda cpu   (no NVIDIA GPU / old driver)      -Cuda cu126  (older driver)
Safe to re-run: every step skips itself if already done.
#>
param(
    [string]$Cuda = "cu128"
)

$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)   # tools\drl -> repo root
$Repo = Join-Path $Root "road-planning-for-slums"
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$Commit = "a3d86fb"

function Step($msg) { Write-Host "`n=== $msg" -ForegroundColor Cyan }
function Check($what) {
    if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $what" -ForegroundColor Red; exit 1 }
}

Set-Location $Root

Step "1/6 Python virtual environment (.venv)"
if (-not (Test-Path $Py)) {
    $made = $false
    foreach ($v in @("3.11", "3.12")) {
        & py "-$v" -m venv .venv 2>$null
        if ($LASTEXITCODE -eq 0 -and (Test-Path $Py)) { $made = $true; Write-Host "created with Python $v"; break }
    }
    if (-not $made) {
        Write-Host "Need Python 3.11 or 3.12 from python.org (tick 'Add to PATH' and the 'py launcher')." -ForegroundColor Red
        exit 1
    }
} else { Write-Host "exists" }
& $Py -m pip install -q --upgrade pip; Check "pip upgrade"

Step "2/6 Clone Tsinghua repo at commit $Commit"
if (-not (Test-Path (Join-Path $Repo ".git"))) {
    git clone -q https://github.com/tsinghua-fib-lab/road-planning-for-slums.git $Repo; Check "git clone"
} else { Write-Host "exists" }
# -f resets any earlier edits (e.g. an older version of our patch) so the current patch applies cleanly
git -C $Repo checkout -q -f $Commit; Check "git checkout $Commit"

Step "3/6 Apply our patch (patches/tsinghua_fixes.patch)"
$Patch = Join-Path $Root "patches\tsinghua_fixes.patch"
git -C $Repo apply $Patch; Check "git apply patch"; Write-Host "applied"
Copy-Item (Join-Path $Root "tools\drl\smoke.yaml") (Join-Path $Repo "road_planning\cfg\smoke.yaml") -Force

Step "4/6 PyTorch ($Cuda)"
& $Py -c "import torch" 2>$null
if ($LASTEXITCODE -ne 0) {
    & $Py -m pip install torch --index-url "https://download.pytorch.org/whl/$Cuda"; Check "torch install"
} else { Write-Host "already installed" }

Step "5/6 Remaining packages (ours + Tsinghua's)"
& $Py -m pip install -q -r (Join-Path $Root "requirements.txt"); Check "our requirements"
& $Py -m pip install -q -r (Join-Path $Repo "requirements.txt"); Check "Tsinghua requirements"

Step "6/6 Checks"
& $Py -c "import torch;print('torch', torch.__version__, '| CUDA GPU:', torch.cuda.is_available(), '|', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'none (CPU training still works)')"; Check "torch import"
& $Py -m pytest -q (Join-Path $Root "tests"); Check "our tests"
& $Py (Join-Path $Root "tools\drl\env_probe.py") $Repo; Check "env probe"

Write-Host "`nSetup OK. Next: powershell -ExecutionPolicy Bypass -File tools\drl\train_drl.ps1 -Smoke" -ForegroundColor Green
