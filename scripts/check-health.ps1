<#
.SYNOPSIS
  Read-only health probe for TrustSetu360 x JANVISHWAS local stack (Windows PowerShell 5.1).
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Continue'
$exitCode = 0

function Check-Url([string]$Label, [string]$Url) {
  try {
    $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 4
    Write-Host "  [OK]   $Label ($Url) -> HTTP $($resp.StatusCode)" -ForegroundColor Green
    return $true
  } catch {
    Write-Host "  [FAIL] $Label ($Url) -> $($_.Exception.Message)" -ForegroundColor Red
    return $false
  }
}

Write-Host "=== TrustSetu360 Health Check ===" -ForegroundColor Cyan

# Docker containers
foreach ($c in @('trustsetu360-db-1', 'trustsetu360-minio-1')) {
  $st = (docker inspect --format '{{.State.Health.Status}}' $c 2>$null)
  if ($st -eq 'healthy') {
    Write-Host "  [OK]   Container $c -> healthy" -ForegroundColor Green
  } else {
    Write-Host "  [FAIL] Container $c -> $st" -ForegroundColor Red
    $exitCode = 1
  }
}

# Alembic revision
$rev = (docker exec trustsetu360-db-1 psql -U trustsetu -d trustsetu -t -A -c "SELECT version_num FROM alembic_version LIMIT 1;" 2>$null)
if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($rev)) {
  Write-Host "  [OK]   PostgreSQL Alembic revision -> $($rev.Trim())" -ForegroundColor Green
} else {
  Write-Host "  [FAIL] Unable to query Alembic revision" -ForegroundColor Red
  $exitCode = 1
}

# HTTP services
if (-not (Check-Url 'Backend /health' 'http://127.0.0.1:8000/health')) { $exitCode = 1 }
if (-not (Check-Url 'Backend /ready' 'http://127.0.0.1:8000/ready')) { $exitCode = 1 }
if (-not (Check-Url 'OpenAPI JSON' 'http://127.0.0.1:8000/api/v1/openapi.json')) { $exitCode = 1 }
if (-not (Check-Url 'Frontend Portal' 'http://localhost:5173/')) { $exitCode = 1 }

# Optional loopback Ollama runtime probe
try {
  $ollamaResp = Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/tags' -UseBasicParsing -TimeoutSec 2
  Write-Host "  [INFO] Optional local Ollama reachable -> HTTP $($ollamaResp.StatusCode)" -ForegroundColor Cyan
} catch {
  Write-Host "  [INFO] Optional local Ollama -> not installed / offline (expected; AI_PROVIDER=disabled)" -ForegroundColor DarkGray
}

exit $exitCode
