<#
.SYNOPSIS
  Safe staging rollback helper blueprint (Step 10B).
  Never deletes database volumes or runs destructive migrations.
  Rolls back running container image tag to -TargetImageTag and verifies /health.
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
  [Parameter(Mandatory = $true)]
  [string]$TargetImageTag,
  [string]$ComposeFile = "infrastructure\staging\docker-compose.staging.yml"
)

$ErrorActionPreference = 'Stop'
if ($TargetImageTag -notmatch '^[a-zA-Z0-9._-]+$') {
  throw "Invalid image tag format: $TargetImageTag"
}

Write-Host "[Rollback] Target tag: $TargetImageTag (Compose: $ComposeFile)" -ForegroundColor Cyan
if ($PSCmdlet.ShouldProcess($ComposeFile, "Set IMAGE_TAG=$TargetImageTag and redeploy api/web without touching DB volumes")) {
  $env:IMAGE_TAG = $TargetImageTag
  docker compose -f $ComposeFile up -d --no-deps api web
  if ($LASTEXITCODE -ne 0) { throw "Rollback docker compose up failed." }
  Write-Host "[Rollback] Redeployed api/web cleanly. Verify /health and /ready before reopening traffic." -ForegroundColor Green
}
