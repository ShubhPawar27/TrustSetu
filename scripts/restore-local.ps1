<#
.SYNOPSIS
  Safe isolated restore wrapper invoking scripts/restore_platform.py (Windows PowerShell 5.1).
  Refuses to restore over protected primary database 'trustsetu'.
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)]
  [string]$BackupDir,
  [string]$TargetDb = "trustsetu_restore_verify"
)

$ErrorActionPreference = 'Stop'
if ($TargetDb -in @('trustsetu', 'postgres', 'template0', 'template1')) {
  throw "REFUSED: Cannot restore into protected database '$TargetDb'. Use an isolated database name."
}

$RepoRoot = Split-Path -Parent $PSScriptRoot
$ApiPy = Join-Path $RepoRoot 'services\api\.venv\Scripts\python.exe'
$RestoreScript = Join-Path $PSScriptRoot 'restore_platform.py'
& $ApiPy $RestoreScript --backup-dir $BackupDir --target-db $TargetDb
exit $LASTEXITCODE
