<#
.SYNOPSIS
  Execute TrustSetu360 x JANVISHWAS regression suites (Windows PowerShell 5.1).
.PARAMETER Suite
  One of: all, backend, ml, frontend, security, lint
#>
[CmdletBinding()]
param(
  [ValidateSet('all', 'backend', 'ml', 'frontend', 'security', 'lint')]
  [string]$Suite = 'all'
)

$ErrorActionPreference = 'Continue'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ApiDir = Join-Path $RepoRoot 'services\api'
$WebDir = Join-Path $RepoRoot 'apps\web'
$MlDir = Join-Path $RepoRoot 'ml'
$ApiPy = Join-Path $ApiDir '.venv\Scripts\python.exe'
$MlPy = Join-Path $MlDir '.venv\Scripts\python.exe'
$results = @()

function Record-Step([string]$Name, [int]$Code) {
  $status = if ($Code -eq 0) { 'PASS' } else { 'FAIL' }
  $color = if ($Code -eq 0) { 'Green' } else { 'Red' }
  Write-Host "[$status] $Name (exit=$Code)" -ForegroundColor $color
  $script:results += [PSCustomObject]@{ Check = $Name; ExitCode = $Code; Status = $status }
}

if ($Suite -in @('all', 'backend')) {
  Write-Host "`n--- Backend pytest (COVERAGE_CORE=sysmon) ---" -ForegroundColor Cyan
  Push-Location $ApiDir
  $prevCore = $env:COVERAGE_CORE
  $env:COVERAGE_CORE = 'sysmon'
  try {
    & $ApiPy -m pytest --cov=trustsetu --cov-report=term-missing -q
    Record-Step 'Backend pytest' $LASTEXITCODE
  } finally {
    if ($null -eq $prevCore) { Remove-Item Env:\COVERAGE_CORE -ErrorAction SilentlyContinue } else { $env:COVERAGE_CORE = $prevCore }
    Pop-Location
  }
}

if ($Suite -in @('all', 'lint')) {
  Write-Host "`n--- Backend mypy & Ruff statistics ---" -ForegroundColor Cyan
  Push-Location $ApiDir
  try {
    & $ApiPy -m mypy src
    Record-Step 'Backend mypy' $LASTEXITCODE
    & $ApiPy -m ruff check src tests --statistics
    Record-Step 'Backend ruff' $LASTEXITCODE
  } finally {
    Pop-Location
  }
}

if ($Suite -in @('all', 'ml')) {
  Write-Host "`n--- ML pytest ---" -ForegroundColor Cyan
  Push-Location $MlDir
  try {
    & $MlPy -m pytest -q
    Record-Step 'ML pytest' $LASTEXITCODE
  } finally {
    Pop-Location
  }
}

if ($Suite -in @('all', 'frontend')) {
  Write-Host "`n--- Frontend tsc, eslint, vitest, vite build ---" -ForegroundColor Cyan
  Push-Location $WebDir
  try {
    & npx tsc --noEmit
    Record-Step 'Frontend tsc' $LASTEXITCODE
    & npx eslint src
    Record-Step 'Frontend eslint' $LASTEXITCODE
    & npx vitest run
    Record-Step 'Frontend vitest' $LASTEXITCODE
    & npx vite build
    Record-Step 'Frontend build' $LASTEXITCODE
  } finally {
    Pop-Location
  }
}

if ($Suite -in @('all', 'security')) {
  Write-Host "`n--- Security scan ---" -ForegroundColor Cyan
  Push-Location $RepoRoot
  try {
    & $ApiPy scripts/security_check.py
    Record-Step 'Security check' $LASTEXITCODE
  } finally {
    Pop-Location
  }
}

Write-Host "`n=== Test Summary ===" -ForegroundColor Cyan
$results | Format-Table -AutoSize
$failed = ($results | Where-Object { $_.ExitCode -ne 0 }).Count
if ($failed -gt 0) { exit 1 } else { exit 0 }
