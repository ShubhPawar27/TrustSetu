<#
.SYNOPSIS
  Non-destructive local backup wrapper invoking scripts/backup_platform.py (Windows PowerShell 5.1).
#>
[CmdletBinding()]
param(
  [string]$OutputDir = ""
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ApiPy = Join-Path $RepoRoot 'services\api\.venv\Scripts\python.exe'
if (-not (Test-Path $ApiPy)) { throw "Backend Python venv not found at $ApiPy" }

$BackupScript = Join-Path $PSScriptRoot 'backup_platform.py'
if ($OutputDir) {
  & $ApiPy $BackupScript --output-dir $OutputDir
} else {
  & $ApiPy $BackupScript
}
exit $LASTEXITCODE
