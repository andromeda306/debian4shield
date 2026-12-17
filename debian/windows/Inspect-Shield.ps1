# Read-only Fastboot queries. Does not reboot, unlock, erase or flash.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[A-Za-z0-9]+$')]
    [string]$Serial,
    [string]$Fastboot = 'fastboot.exe'
)
$ErrorActionPreference = 'Stop'
$deviceLines = & $Fastboot devices
if ($LASTEXITCODE -ne 0) { throw 'Fastboot device enumeration failed.' }
$escaped = [regex]::Escape($Serial)
if (-not ($deviceLines | Where-Object { $_ -match "^$escaped\s+fastboot\s*$" })) {
    throw 'The requested device is not visible in Windows Fastboot.'
}
function Invoke-ReadOnlyFastboot {
    param([string[]]$Arguments)
    # Windows PowerShell 5 turns native stderr into ErrorRecords even when
    # fastboot succeeded. Fastboot writes normal getvar replies there.
    $savedPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $response = & $Fastboot -s $Serial @Arguments 2>&1
    $code = $LASTEXITCODE
    $ErrorActionPreference = $savedPreference
    foreach ($line in $response) { Write-Output $line.ToString() }
    if ($code -ne 0) { Write-Warning "Query unsupported or failed: $($Arguments -join ' ')" }
}
foreach ($name in @('product', 'unlocked', 'secure', 'version-bootloader',
                     'max-download-size', 'partition-size:boot', 'partition-size:recovery')) {
    Invoke-ReadOnlyFastboot -Arguments @('getvar', $name)
}
Invoke-ReadOnlyFastboot -Arguments @('oem', 'dtbname')
Write-Output 'Read-only inspection finished. No recovery compatibility is implied.'
