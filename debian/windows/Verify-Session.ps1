# Reads local bundle files only. No ADB, Fastboot or physical disk access.
[CmdletBinding()]
param([string]$Directory)
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($Directory)) {
    $Directory = $PSScriptRoot
    if ([string]::IsNullOrWhiteSpace($Directory)) {
        $scriptPath = $MyInvocation.MyCommand.Path
        if ([string]::IsNullOrWhiteSpace($scriptPath)) {
            throw 'Cannot determine the script directory. Supply -Directory explicitly.'
        }
        $Directory = Split-Path -Parent $scriptPath
    }
}
$base = (Resolve-Path -LiteralPath $Directory).Path
$manifest = Get-Content -Raw -LiteralPath (Join-Path $base 'manifest.json') | ConvertFrom-Json
if (-not $manifest.artifacts -or $manifest.artifacts.Count -lt 4) {
    throw 'Missing bundle artifact list.'
}
foreach ($entry in $manifest.artifacts) {
    if ($entry.name -notmatch '^[A-Za-z0-9][A-Za-z0-9_.-]*$' -or $entry.name -match '\.\.') {
        throw 'Unsafe artifact filename.'
    }
    $path = Join-Path $base $entry.name
    if ((Get-Item -LiteralPath $path).Length -ne $entry.bytes) {
        throw "Wrong size: $($entry.name)"
    }
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
    if ($hash -ne $entry.sha256) { throw "Wrong hash: $($entry.name)" }
    Write-Output "Verified: $($entry.name)"
}
Write-Output 'File integrity verified. Hardware behavior is untested; unlock/flash is not authorized by this check.'
