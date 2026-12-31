<#
.SYNOPSIS
  Safely stop only processes launched by scripts/start-local.ps1 (Windows PowerShell 5.1).
.DESCRIPTION
  Reads PID files from .local-runtime\ and stops only those tracked PID trees.
  Never terminates unrelated user processes. Optionally stops db/minio containers with -StopDocker.
#>
[CmdletBinding()]
param(
  [switch]$StopDocker
)

$ErrorActionPreference = 'Continue'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$RuntimeDir = Join-Path $RepoRoot '.local-runtime'

function Stop-TrackedPidFile([string]$Name) {
  $pidFile = Join-Path $RuntimeDir "$Name.pid"
  if (-not (Test-Path $pidFile)) {
    Write-Host "[TrustSetu] No tracked PID file for $Name." -ForegroundColor DarkGray
    return
  }
  $raw = (Get-Content -Path $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
  if ($raw -and $raw.Trim() -match '^\d+$') {
    $procId = [int]$raw.Trim()
    $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if ($proc) {
      Write-Host "[TrustSetu] Stopping tracked $Name process tree (PID $procId)..." -ForegroundColor Cyan
      & taskkill.exe /F /T /PID $procId 2>$null | Out-Null
    } else {
      Write-Host "[TrustSetu] Tracked $Name PID $procId already exited." -ForegroundColor DarkGray
    }
  }
  Remove-Item -Path $pidFile -Force -ErrorAction SilentlyContinue
}

Stop-TrackedPidFile 'web'
Stop-TrackedPidFile 'api'

if ($StopDocker) {
  Write-Host "[TrustSetu] Stopping Docker db and minio containers (preserving volumes)..." -ForegroundColor Cyan
  Push-Location $RepoRoot
  try {
    docker compose stop db minio
  } finally {
    Pop-Location
  }
} else {
  Write-Host "[TrustSetu] Docker containers left running (use -StopDocker to stop without deleting volumes)." -ForegroundColor DarkGray
}
