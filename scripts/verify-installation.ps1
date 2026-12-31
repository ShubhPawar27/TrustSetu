<#
.SYNOPSIS
  Comprehensive non-destructive installation verifier (Windows PowerShell 5.1).
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Continue'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ApiPy = Join-Path $RepoRoot 'services\api\.venv\Scripts\python.exe'
$exitCode = 0

Write-Host "=== TrustSetu360 Installation Verification ===" -ForegroundColor Cyan

& (Join-Path $PSScriptRoot 'check-health.ps1')
if ($LASTEXITCODE -ne 0) { $exitCode = 1 }

Write-Host "`n--- Database Parity & RLS (dev) ---" -ForegroundColor Cyan
& $ApiPy (Join-Path $PSScriptRoot 'verify_database.py') dev
if ($LASTEXITCODE -ne 0) { $exitCode = 1 }

Write-Host "`n--- Security & Secret Hygiene ---" -ForegroundColor Cyan
& $ApiPy (Join-Path $PSScriptRoot 'security_check.py')
if ($LASTEXITCODE -ne 0) { $exitCode = 1 }

Write-Host "`n--- AI/ML Artifacts & Live Smoke Inference ---" -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'verify-models.ps1')
if ($LASTEXITCODE -ne 0) { $exitCode = 1 }

if ($exitCode -eq 0) {
  Write-Host "`n[PASS] Installation verification succeeded." -ForegroundColor Green
} else {
  Write-Host "`n[FAIL] One or more installation checks failed." -ForegroundColor Red
}
exit $exitCode
