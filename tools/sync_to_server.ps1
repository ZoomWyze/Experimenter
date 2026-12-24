param(
    [Parameter(Mandatory=$true)][string]$Server,
    [Parameter(Mandatory=$true)][string]$Key,
    [Parameter(Mandatory=$true)][string]$RemoteRoot,
    [string]$Python = "python",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if ($Server -notmatch '^[A-Za-z0-9_.@:-]+$' -or $RemoteRoot -notmatch '^/[A-Za-z0-9_./-]+$' -or $RemoteRoot -match '(^|/)\.\.(/|$)') {
    throw "Unsupported server or remote path"
}
if ($DryRun) {
    Write-Host "Prepare a complete release under $RemoteRoot/releases/<release-id>; verify all hashes."
    Write-Host "Active source, secrets and services are not changed."
    exit 0
}
$local = Join-Path $root ("runs/release-staging/" + [guid]::NewGuid().ToString("N"))
& $Python (Join-Path $root "tools/repository/prepare_release.py") create --root $root --output $local
if ($LASTEXITCODE -ne 0) { throw "release preparation failed" }
$manifest = Get-Content -LiteralPath (Join-Path $local "manifest.json") -Raw | ConvertFrom-Json
$releaseId = $manifest.release_id
if ($releaseId -notmatch '^[a-f0-9]{64}$') { throw "invalid release id" }
$destination = "$RemoteRoot/releases/$releaseId"
$sshArgs = @("-i", $Key, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", $Server)
& ssh @sshArgs "mkdir -p '$RemoteRoot/releases' && mkdir '$destination'"
if ($LASTEXITCODE -ne 0) { throw "release destination exists or could not be created; no files overwritten" }
foreach ($name in @("manifest.json", "snapshot.tar.gz")) {
    & scp -i $Key -o IdentitiesOnly=yes -o BatchMode=yes -- (Join-Path $local $name) "${Server}:$destination/$name"
    if ($LASTEXITCODE -ne 0) { throw "release upload failed: $name" }
}
& scp -i $Key -o IdentitiesOnly=yes -o BatchMode=yes -- (Join-Path $local "snapshot/tools/repository/prepare_release.py") "${Server}:$destination/prepare_release.py"
if ($LASTEXITCODE -ne 0) { throw "release verifier upload failed" }
& ssh @sshArgs "python3 '$destination/prepare_release.py' unpack --archive '$destination/snapshot.tar.gz' --manifest '$destination/manifest.json' --output '$destination/source'"
if ($LASTEXITCODE -ne 0) { throw "remote release verification failed; active source is unchanged" }
Write-Host "Verified independent release: $destination/source"
Write-Host "Active source and services are unchanged. Validate this release before switching services."
