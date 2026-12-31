<#
.SYNOPSIS
  Verify local AI/ML artifact SHA-256 checksums and execute real CPU smoke inference
  (ProofExtract, AskJANVISHWAS ONNX multilingual, ExplainMyAlert, AnomalyLab exp_15_5_001).
  Windows PowerShell 5.1 compatible. Never modifies artifacts or promotes models.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$MlDir = Join-Path $RepoRoot 'ml'
$MlPy = Join-Path $MlDir '.venv\Scripts\python.exe'
$VerifyScript = Join-Path $PSScriptRoot 'verify_models.py'
$ApiSrc = Join-Path $RepoRoot 'services\api\src'
$MlSrc = Join-Path $MlDir 'src'

if (-not (Test-Path $MlPy)) {
  throw "ML virtual environment not found at $MlPy"
}

$env:PYTHONPATH = "$MlSrc;$ApiSrc"
$env:PYTHONIOENCODING = 'utf-8'
& $MlPy $VerifyScript
exit $LASTEXITCODE
