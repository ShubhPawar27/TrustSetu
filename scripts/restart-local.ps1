<#
.SYNOPSIS
  Safely restart tracked local TrustSetu360 services (Windows PowerShell 5.1).
#>
[CmdletBinding()]
param(
  [switch]$EnableProofExtractDev
)

$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'stop-local.ps1')
Start-Sleep -Seconds 2
if ($EnableProofExtractDev) {
  & (Join-Path $PSScriptRoot 'start-local.ps1') -EnableProofExtractDev
} else {
  & (Join-Path $PSScriptRoot 'start-local.ps1')
}
