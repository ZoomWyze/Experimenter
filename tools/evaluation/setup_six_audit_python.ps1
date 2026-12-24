$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$runtime = Join-Path $repo '.runtime/audit-remediation312'
if (-not (Test-Path -LiteralPath (Join-Path $runtime 'python.exe'))) {
    New-Item -ItemType Directory -Path $runtime -Force | Out-Null
    $archive = Join-Path $runtime 'python-3.12.10-embed-amd64.zip'
    Invoke-WebRequest 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip' -OutFile $archive
    Expand-Archive -LiteralPath $archive -DestinationPath $runtime -Force
}
# Embedded Python uses an explicit, relocatable search path.
@('python312.zip', '.', 'site-packages', '../../src', '../../', '../../tools/evaluation', 'import site') |
    Set-Content -LiteralPath (Join-Path $runtime 'python312._pth') -Encoding ascii
$getPip = Join-Path $runtime 'get-pip.py'
if (-not (Test-Path -LiteralPath $getPip)) {
    Invoke-WebRequest 'https://bootstrap.pypa.io/get-pip.py' -OutFile $getPip
}
& (Join-Path $runtime 'python.exe') $getPip --no-warn-script-location
if ($LASTEXITCODE -ne 0) { throw 'pip bootstrap failed' }
& (Join-Path $runtime 'python.exe') -m pip install --no-warn-script-location --target (Join-Path $runtime 'site-packages') 'numpy==2.2.6' 'scipy==1.15.3' 'Pillow==12.0.0' 'usd-core==26.8'
if ($LASTEXITCODE -ne 0) { throw 'audit dependency installation failed' }
& (Join-Path $runtime 'python.exe') -c 'import sys,numpy,scipy,PIL; from pxr import Usd; print(sys.executable, sys.version, numpy.__version__, scipy.__version__, PIL.__version__, Usd.GetVersion())'
if ($LASTEXITCODE -ne 0) { throw 'audit runtime smoke check failed' }
