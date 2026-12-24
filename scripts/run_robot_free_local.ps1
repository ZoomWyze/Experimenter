param(
    [Parameter(Mandatory=$true)][string]$Task,
    [Parameter(Mandatory=$true)][string]$Candidate,
    [ValidateSet("L1", "L2", "L3", "L4")][string]$Difficulty = "L1",
    [int]$Seed = 0,
    [string]$Distribution = "Ubuntu-22.04",
    [string]$Output
)
$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$candidatePath = (Resolve-Path -LiteralPath $Candidate).Path
$linuxCandidate = & wsl.exe -d $Distribution --exec wslpath -a $candidatePath.Replace('\', '/')
if ($LASTEXITCODE -ne 0) { throw "Cannot translate candidate path to WSL." }
$runArgs = @("--task", $Task, "--candidate", $linuxCandidate.Trim(), "--difficulty", $Difficulty, "--seed", "$Seed")
if ($Output) {
    $outputPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
    $linuxOutput = & wsl.exe -d $Distribution --exec wslpath -a $outputPath.Replace('\', '/')
    if ($LASTEXITCODE -ne 0) { throw "Cannot translate output path to WSL." }
    $runArgs += @("--output", $linuxOutput.Trim())
}
& wsl.exe -d $Distribution --cd $projectRoot --exec bash scripts/run_robot_free_local.sh @runArgs
exit $LASTEXITCODE
