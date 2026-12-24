param(
    [string]$BaseUrl = "http://127.0.0.1:8098",
    [string]$Token = $env:PHYBENCH_STUDIO_ACCESS_TOKEN,
    [string]$Model = "",
    [string[]]$Task,
    [ValidateSet("L1", "L2", "L3", "L4")]
    [string]$Difficulty = "L1",
    [int]$Seed = 1000,
    [string]$Output = "runs/formal-l1",
    [switch]$Development,
    [switch]$Resume,
    [int]$MaxAttempts = 3,
    [double]$RetryDelay = 15,
    [string]$ProcessBaseline,
    [switch]$AnchorProbe
)

$ErrorActionPreference = "Stop"
if (-not $Token) { throw "Set PHYBENCH_STUDIO_ACCESS_TOKEN or pass -Token." }
$scriptPath = Join-Path $PSScriptRoot "run_studio_benchmark.py"
if (-not (Test-Path -LiteralPath $scriptPath -PathType Leaf)) {
    throw "Missing benchmark runner: $scriptPath"
}
$args = @(
    $scriptPath,
    "--base-url", $BaseUrl,
    "--token", $Token,
    "--difficulty", $Difficulty,
    "--seed", "$Seed",
    "--output", $Output,
    "--max-attempts", "$MaxAttempts",
    "--retry-delay", "$RetryDelay"
)
if ($Resume) { $args += "--resume" }
if ($Development) { $args += "--development" }
if ($ProcessBaseline) { $args += @("--process-baseline", $ProcessBaseline) }
if ($AnchorProbe) { $args += "--anchor-probe" }
if ($Model) { $args += @("--model", $Model) }
foreach ($taskId in $Task) { $args += @("--task", $taskId) }
& python @args
exit $LASTEXITCODE
