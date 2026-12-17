# Local file verification only. Never invokes Fastboot or accesses a disk device.
[CmdletBinding()]
param([Parameter(Mandatory = $true)][string]$RepositoryPath)
$ErrorActionPreference = 'Stop'
$base = (Resolve-Path -LiteralPath $RepositoryPath).Path
$report = Get-Content -Raw -LiteralPath (Join-Path $base 'build/debian/artifact-report.json') | ConvertFrom-Json
$missing = @()
foreach ($artifact in $report.artifacts) {
    if ($artifact.path -notmatch '^build/[A-Za-z0-9_./-]+$' -or $artifact.path -match '\.\.') {
        throw 'Invalid artifact path.'
    }
    if (-not $artifact.present) { $missing += $artifact.path; continue }
    $path = Join-Path $base $artifact.path
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
    if ($hash -ne $artifact.sha256 -or (Get-Item -LiteralPath $path).Length -ne $artifact.bytes) {
        throw "Artifact verification failed: $($artifact.path)"
    }
    Write-Output "Verified: $($artifact.path)"
}
if ($missing.Count) { throw "Preparation incomplete; missing: $($missing -join ', ')" }
Write-Output 'File hashes match. Hardware compatibility and restoration are not verified.'
