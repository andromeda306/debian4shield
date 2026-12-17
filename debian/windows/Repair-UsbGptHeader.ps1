# Specific, evidence-bound external USB repair; dry-run unless -Apply is given.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidateRange(0, 255)][int]$DiskNumber,
    [Parameter(Mandatory = $true)][string]$RepairDirectory,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
$disk = Get-Disk -Number $DiskNumber
$receipt = Get-Content -Raw -LiteralPath (Join-Path $RepairDirectory 'repair.json') | ConvertFrom-Json
$patch = [System.IO.File]::ReadAllBytes((Join-Path $RepairDirectory 'primary-header.bin'))
if ($disk.BusType -ne 'USB' -or $disk.IsBoot -or $disk.IsSystem -or
    $disk.LogicalSectorSize -ne 512 -or $disk.Size -ne $receipt.disk_bytes -or $disk.IsReadOnly -or $disk.IsOffline) {
    throw 'Target is not the expected online, writable, non-system USB disk with 512-byte sectors.'
}
if ($receipt.write_offset -ne 512 -or $receipt.write_bytes -ne 512 -or $patch.Length -ne 512) {
    throw 'Only the approved 512-byte primary header repair is permitted.'
}
function Get-Hash {
    param([byte[]]$Bytes)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash($Bytes))).Replace('-', '').ToLowerInvariant() }
    finally { $sha.Dispose() }
}
function Read-At {
    param([System.IO.FileStream]$Stream, [long]$Offset, [int]$Length)
    [void]$Stream.Seek($Offset, [System.IO.SeekOrigin]::Begin)
    $bytes = New-Object byte[] $Length
    $done = 0
    while ($done -lt $Length) {
        $count = $Stream.Read($bytes, $done, $Length - $done)
        if ($count -eq 0) { throw 'Short disk read; no repair should be attempted.' }
        $done += $count
    }
    return ,$bytes
}
if ((Get-Hash -Bytes $patch) -ne $receipt.repaired_header_sha256) { throw 'Repair file hash mismatch.' }
$access = [System.IO.FileAccess]::Read
if ($Apply) { $access = [System.IO.FileAccess]::ReadWrite }
$stream = $null
try {
    $stream = [System.IO.FileStream]::new(('\\.\PhysicalDrive' + $DiskNumber),
        [System.IO.FileMode]::Open, $access, [System.IO.FileShare]::ReadWrite, 512)
    $current = Read-At -Stream $stream -Offset 512 -Length 512
    $currentHash = Get-Hash -Bytes $current
    if ($currentHash -eq $receipt.repaired_header_sha256) {
        Write-Output 'Approved repaired header is already present; no write performed.'
        return
    }
    if ($currentHash -ne $receipt.expected_current_header_sha256) {
        throw 'Current USB header changed since inspection; refusing repair. Collect a new inspection.'
    }
    $entries = Read-At -Stream $stream -Offset 1024 -Length 16384
    if ((Get-Hash -Bytes $entries) -ne $receipt.expected_lba2_entries_sha256) {
        throw 'Partition entries at sector 2 differ from the verified evidence; refusing repair.'
    }
    # Save the exact pre-write header to the host, never onto the target USB.
    $backup = Join-Path $RepairDirectory ('before-repair-' + (Get-Date -Format 'yyyyMMddTHHmmssfff') + '.bin')
    [System.IO.File]::WriteAllBytes($backup, $current)
    Write-Output ('Checked USB Disk ' + $DiskNumber + ', size ' + $disk.Size + ' bytes.')
    Write-Output ('Original header saved to ' + $backup)
    if (-not $Apply) {
        Write-Output 'Dry-run PASS. No USB writes. Approved action: replace sector 1 only (512 bytes).'
        return
    }
    # Recheck immediately before the single write in case another tool changed GPT.
    if ((Get-Hash -Bytes (Read-At -Stream $stream -Offset 512 -Length 512)) -ne $receipt.expected_current_header_sha256) {
        throw 'Header changed during checks; refusing repair.'
    }
    [void]$stream.Seek(512, [System.IO.SeekOrigin]::Begin)
    $stream.Write($patch, 0, 512)
    $stream.Flush($true)
    $after = Read-At -Stream $stream -Offset 512 -Length 512
    if ((Get-Hash -Bytes $after) -ne $receipt.repaired_header_sha256) {
        throw 'Header readback mismatch after write; stop and preserve the evidence.'
    }
    Write-Output 'PASS: wrote and read back exactly 512 bytes at offset 512. Primary GPT now points to the intact entries at sector 2.'
    Write-Output 'Safely eject/reconnect the USB, then rerun Inspect-UsbImage.ps1 before booting.'
}
finally {
    if ($stream) { $stream.Dispose() }
}
