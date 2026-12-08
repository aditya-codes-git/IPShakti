# Serve the built UI and backend together, using only the isolated staging config.
param([int]$Port = 8000, [switch]$Build)
$ErrorActionPreference = 'Stop'
$repoPath = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repoPath
$env:IPShakti_ENV_FILE = Join-Path $repoPath '.env.staging'
$env:APP_ENV = 'staging'
$env:STAGING_LOCAL_HTTP = 'true'
$pythonPath = Join-Path $repoPath '.venv\Scripts\python.exe'
if ($Build) {
    npm run build --prefix frontend
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
}
if (-not (Test-Path -LiteralPath (Join-Path $repoPath 'frontend\dist\index.html'))) {
    throw 'Run this script with -Build first.'
}
# Settings validation remains enabled. Bind loopback only when HTTP is allowed.
& $pythonPath -m uvicorn backend.main:app --host 127.0.0.1 --port $Port
exit $LASTEXITCODE
