<#
.SYNOPSIS
  Reproducible local setup for TrustSetu360 x JANVISHWAS (Windows PowerShell 5.1).
.DESCRIPTION
  Checks prerequisites (Python, Node.js, Docker), creates .env from .env.example ONLY if missing
  (never overwrites existing .env), ensures backend/ML virtualenvs and frontend node_modules exist,
  and prints next steps. Never installs system-wide software or resets databases.
#>
[CmdletBinding()]
param(
  [switch]$SkipMl,
  [switch]$InstallDeps
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ApiDir = Join-Path $RepoRoot 'services\api'
$WebDir = Join-Path $RepoRoot 'apps\web'
$MlDir = Join-Path $RepoRoot 'ml'

Write-Host "=== TrustSetu360 x JANVISHWAS Local Setup ===" -ForegroundColor Cyan

foreach ($cmd in @('python', 'node', 'npm', 'docker')) {
  if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
    throw "Required tool '$cmd' not found in PATH. Install it manually before continuing."
  }
  Write-Host "  [OK] Found $cmd" -ForegroundColor Green
}

$EnvFile = Join-Path $RepoRoot '.env'
$EnvExample = Join-Path $RepoRoot '.env.example'
if (-not (Test-Path $EnvFile)) {
  if (Test-Path $EnvExample) {
    Copy-Item -Path $EnvExample -Destination $EnvFile
    Write-Host "  [INFO] Created .env from .env.example — replace placeholder secrets before starting." -ForegroundColor Yellow
  } else {
    throw ".env.example not found at $EnvExample"
  }
} else {
  Write-Host "  [OK] Existing .env preserved untouched." -ForegroundColor Green
}

$ApiVenv = Join-Path $ApiDir '.venv\Scripts\python.exe'
if (-not (Test-Path $ApiVenv)) {
  Write-Host "  [INFO] Creating backend virtualenv..." -ForegroundColor Cyan
  Push-Location $ApiDir
  try {
    python -m venv .venv
    if ($InstallDeps) {
      & $ApiVenv -m pip install -e ".[dev]"
    }
  } finally { Pop-Location }
} elseif ($InstallDeps) {
  Push-Location $ApiDir
  try { & $ApiVenv -m pip install -e ".[dev]" } finally { Pop-Location }
}
Write-Host "  [OK] Backend virtualenv present: $ApiVenv" -ForegroundColor Green

if (-not $SkipMl) {
  $MlVenv = Join-Path $MlDir '.venv\Scripts\python.exe'
  if (-not (Test-Path $MlVenv)) {
    Write-Host "  [INFO] Creating ML virtualenv..." -ForegroundColor Cyan
    Push-Location $MlDir
    try {
      python -m venv .venv
      if ($InstallDeps) {
        & $MlVenv -m pip install -e ".[dev]"
      }
    } finally { Pop-Location }
  } elseif ($InstallDeps) {
    Push-Location $MlDir
    try { & $MlVenv -m pip install -e ".[dev]" } finally { Pop-Location }
  }
  Write-Host "  [OK] ML virtualenv present: $MlVenv" -ForegroundColor Green
}

$WebModules = Join-Path $WebDir 'node_modules'
if (-not (Test-Path $WebModules) -or $InstallDeps) {
  Write-Host "  [INFO] Installing frontend dependencies via npm ci..." -ForegroundColor Cyan
  Push-Location $WebDir
  try {
    npm ci
    if ($LASTEXITCODE -ne 0) { throw "npm ci failed." }
  } finally { Pop-Location }
}
Write-Host "  [OK] Frontend node_modules present." -ForegroundColor Green

Write-Host ""
Write-Host "Setup complete. Next steps:" -ForegroundColor Green
Write-Host "  1. Start stack  : .\scripts\start-local.ps1"
Write-Host "  2. Verify stack : .\scripts\verify-installation.ps1"
