<#
.SYNOPSIS
  One-command local startup for TrustSetu360 x JANVISHWAS (Windows PowerShell 5.1 compatible).
.DESCRIPTION
  Verifies dependencies and Docker health, starts PostgreSQL & MinIO containers if needed,
  checks Alembic migration status (non-destructive; never resets or seeds real-world data),
  starts FastAPI backend (selector_loop_factory) on 127.0.0.1:8000 and Vite frontend on
  localhost:5173, verifies health endpoints, and prints local URLs.
#>
[CmdletBinding()]
param(
  [switch]$EnableProofExtractDev,
  [switch]$SkipFrontend
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ApiDir = Join-Path $RepoRoot 'services\api'
$WebDir = Join-Path $RepoRoot 'apps\web'
$MlDir = Join-Path $RepoRoot 'ml'
$RuntimeDir = Join-Path $RepoRoot '.local-runtime'
$ApiPython = Join-Path $ApiDir '.venv\Scripts\python.exe'
$MlPython = Join-Path $MlDir '.venv\Scripts\python.exe'
$ApiPort = 8000
$WebPort = 5173

function Write-Step([string]$msg) {
  Write-Host "[TrustSetu] $msg" -ForegroundColor Cyan
}

function Test-PortOpen([string]$HostName, [int]$Port) {
  try {
    $client = New-Object System.Net.Sockets.TcpClient
    $async = $client.BeginConnect($HostName, $Port, $null, $null)
    $ok = $async.AsyncWaitHandle.WaitOne(500, $false)
    if ($ok -and $client.Connected) {
      $client.EndConnect($async)
      $client.Close()
      return $true
    }
    $client.Close()
    return $false
  } catch {
    return $false
  }
}

function Wait-HttpOk([string]$Url, [int]$TimeoutSeconds = 45) {
  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while ((Get-Date) -lt $deadline) {
    try {
      $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
      if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400) {
        return $true
      }
    } catch {
      Start-Sleep -Milliseconds 600
    }
  }
  return $false
}

New-Item -ItemType Directory -Path $RuntimeDir -Force | Out-Null

Write-Step "1/8 Verifying local dependencies..."
if (-not (Test-Path $ApiPython)) { throw "Backend virtualenv missing at $ApiPython" }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Docker CLI not found in PATH." }
if (-not $SkipFrontend) {
  if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw "Node.js not found in PATH." }
  if (-not (Test-Path (Join-Path $WebDir 'node_modules'))) { throw "Frontend node_modules missing in $WebDir" }
}
if (Test-Path $MlPython) {
  Write-Host "  ML runtime available: $MlPython" -ForegroundColor DarkGray
} else {
  Write-Host "  WARNING: ML virtualenv not found at $MlPython (optional ML checks skipped)." -ForegroundColor Yellow
}

Write-Step "2/8 Checking Docker engine availability..."
docker info | Out-Null
if ($LASTEXITCODE -ne 0) {
  throw "Docker engine is not running. Start Docker Desktop and wait until Linux Engine is ready."
}

Write-Step "3/8 Ensuring PostgreSQL and MinIO containers are running..."
Push-Location $RepoRoot
try {
  docker compose up -d db minio
  if ($LASTEXITCODE -ne 0) { throw "docker compose up -d db minio failed." }
} finally {
  Pop-Location
}

Write-Step "4/8 Waiting for healthy PostgreSQL and MinIO services..."
$deadline = (Get-Date).AddSeconds(60)
$healthy = $false
while ((Get-Date) -lt $deadline) {
  $dbStatus = (docker inspect --format '{{.State.Health.Status}}' trustsetu360-db-1 2>$null)
  $minioStatus = (docker inspect --format '{{.State.Health.Status}}' trustsetu360-minio-1 2>$null)
  if ($dbStatus -eq 'healthy' -and $minioStatus -eq 'healthy') {
    $healthy = $true
    break
  }
  Start-Sleep -Seconds 2
}
if (-not $healthy) { throw "Timed out waiting for db/minio container health." }
Write-Host "  db=healthy, minio=healthy" -ForegroundColor Green

Write-Step "5/8 Checking database Alembic migration status (non-destructive)..."
$rev = (docker exec trustsetu360-db-1 psql -U trustsetu -d trustsetu -t -A -c "SELECT version_num FROM alembic_version LIMIT 1;" 2>$null)
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($rev)) {
  Write-Host "  WARNING: Could not read alembic_version from trustsetu database." -ForegroundColor Yellow
} else {
  Write-Host "  Active Alembic revision: $($rev.Trim()) (no auto-reset or auto-seed executed)." -ForegroundColor Green
}

Write-Step "6/8 Starting FastAPI backend on http://127.0.0.1:$ApiPort..."
if (Test-PortOpen '127.0.0.1' $ApiPort) {
  Write-Host "  Port $ApiPort already listening; leaving existing process untouched." -ForegroundColor Yellow
} else {
  $apiOut = Join-Path $RuntimeDir 'api.stdout.log'
  $apiErr = Join-Path $RuntimeDir 'api.stderr.log'
  $envBackupAI = $env:AI_PROVIDER
  $envBackupPE = $env:PROOFEXTRACT_ENABLED
  $envBackupPP = $env:PYTHONPATH
  $env:AI_PROVIDER = 'disabled'
  if ($EnableProofExtractDev) {
    $env:PROOFEXTRACT_ENABLED = 'true'
  }
  $env:PYTHONPATH = Join-Path $ApiDir 'src'
  try {
    $apiProc = Start-Process -FilePath $ApiPython `
      -ArgumentList @('-m', 'uvicorn', 'trustsetu.main:app', '--host', '127.0.0.1', '--port', "$ApiPort", '--loop', 'trustsetu.main:selector_loop_factory') `
      -WorkingDirectory $ApiDir `
      -RedirectStandardOutput $apiOut `
      -RedirectStandardError $apiErr `
      -WindowStyle Hidden `
      -PassThru
    $apiProc.Id | Set-Content -Path (Join-Path $RuntimeDir 'api.pid') -Encoding ASCII
  } finally {
    if ($null -eq $envBackupAI) { Remove-Item Env:\AI_PROVIDER -ErrorAction SilentlyContinue } else { $env:AI_PROVIDER = $envBackupAI }
    if ($null -eq $envBackupPE) { Remove-Item Env:\PROOFEXTRACT_ENABLED -ErrorAction SilentlyContinue } else { $env:PROOFEXTRACT_ENABLED = $envBackupPE }
    if ($null -eq $envBackupPP) { Remove-Item Env:\PYTHONPATH -ErrorAction SilentlyContinue } else { $env:PYTHONPATH = $envBackupPP }
  }
  if (-not (Wait-HttpOk "http://127.0.0.1:$ApiPort/health" 45)) {
    throw "FastAPI backend failed to respond on /health. Inspect $apiErr"
  }
}

Write-Step "7/8 Starting Vite frontend on http://localhost:$WebPort..."
if (-not $SkipFrontend) {
  if (Test-PortOpen '127.0.0.1' $WebPort) {
    Write-Host "  Port $WebPort already listening; leaving existing process untouched." -ForegroundColor Yellow
  } else {
    $webOut = Join-Path $RuntimeDir 'web.stdout.log'
    $webErr = Join-Path $RuntimeDir 'web.stderr.log'
    $npxPath = (Get-Command cmd.exe).Source
    $webProc = Start-Process -FilePath $npxPath `
      -ArgumentList @('/c', 'npx', 'vite', '--host', 'localhost', '--port', "$WebPort", '--strictPort') `
      -WorkingDirectory $WebDir `
      -RedirectStandardOutput $webOut `
      -RedirectStandardError $webErr `
      -WindowStyle Hidden `
      -PassThru
    $webProc.Id | Set-Content -Path (Join-Path $RuntimeDir 'web.pid') -Encoding ASCII
    if (-not (Wait-HttpOk "http://localhost:$WebPort/" 45)) {
      throw "Vite frontend failed to respond on port $WebPort. Inspect $webErr"
    }
  }
}

Write-Step "8/8 Verifying application health..."
$readyOk = Wait-HttpOk "http://127.0.0.1:$ApiPort/ready" 20
Write-Host ""
Write-Host "=== TrustSetu360 x JANVISHWAS Local Stack ===" -ForegroundColor Green
Write-Host "  Frontend Portal : http://localhost:$WebPort"
Write-Host "  Public NGOs     : http://localhost:$WebPort/ngos"
Write-Host "  AskJANVISHWAS   : http://localhost:$WebPort/ask"
Write-Host "  Backend API     : http://127.0.0.1:$ApiPort"
Write-Host "  API Health      : http://127.0.0.1:$ApiPort/health"
Write-Host "  API Ready       : http://127.0.0.1:$ApiPort/ready (ready=$readyOk)"
Write-Host "  OpenAPI Spec    : http://127.0.0.1:$ApiPort/api/v1/openapi.json"
Write-Host "  MinIO Console   : http://127.0.0.1:9001"
Write-Host "  Safety Posture  : AI_PROVIDER=disabled | auto_retrain=false | auto_promote=false"
Write-Host "  PID files       : $RuntimeDir"
Write-Host "  Stop command    : .\scripts\stop-local.ps1"
Write-Host "=============================================" -ForegroundColor Green
