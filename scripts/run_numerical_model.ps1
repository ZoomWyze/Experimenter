param(
    [string]$Config = ".secrets/numeric-model.env",
    [string]$Output = "",
    [string]$Python = ""
)
$ErrorActionPreference = "Stop"
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location $projectRoot
if (-not $Python) {
    $bundled = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
    $Python = if (Test-Path $bundled) { $bundled } else { 'python' }
}
if (-not $Output) { $Output = 'runs/paired-numeric-model-' + (Get-Date -Format 'yyyyMMdd-HHmmss') }
$env:PYTHONPATH = "$projectRoot/src;$projectRoot/.runtime/architecture-review-usd"
& $Python tools/evaluation/run_numerical_model.py --config $Config --output $Output --seed 1000 --difficulty L1
exit $LASTEXITCODE
