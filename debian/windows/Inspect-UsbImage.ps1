# Read-only raw USB inspection. Writes evidence files only to OutputDirectory.
# Does not format, initialize, offline, repair or write the physical disk.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidateRange(0, 255)][int]$DiskNumber,
    [Parameter(Mandatory = $true)][string]$ImagePath,
    [Parameter(Mandatory = $true)][string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
if (-not ('ShieldGptCrc32' -as [type])) {
    Add-Type -TypeDefinition @'
public static class ShieldGptCrc32 {
    public static uint Calculate(byte[] bytes, int count) {
        uint crc = 0xffffffffU;
        for (int i = 0; i < count; i++) {
            crc ^= bytes[i];
            for (int bit = 0; bit < 8; bit++)
                crc = (crc & 1U) != 0 ? (crc >> 1) ^ 0xedb88320U : crc >> 1;
        }
        return crc ^ 0xffffffffU;
    }
}
'@
}
function Test-GptHeaderCrc {
    param([byte[]]$Bytes)
    if ($Bytes.Length -ne 512 -or [System.Text.Encoding]::ASCII.GetString($Bytes, 0, 8) -ne 'EFI PART') { return $false }
    $length = [BitConverter]::ToUInt32($Bytes, 12)
    if ($length -lt 92 -or $length -gt 512) { return $false }
    [byte[]]$copy = $Bytes.Clone()
    $stored = [BitConverter]::ToUInt32($copy, 16)
    [Array]::Clear($copy, 16, 4)
    return ([ShieldGptCrc32]::Calculate($copy, $length) -eq $stored)
}
$disk = Get-Disk -Number $DiskNumber
if ($disk.BusType -ne 'USB' -or $disk.IsBoot -or $disk.IsSystem) {
    throw 'Refusing inspection: select a USB disk that is neither boot nor system.'
}
if ($disk.LogicalSectorSize -ne 512) {
    throw 'This image inspection expects 512-byte logical sectors.'
}
$image = Get-Item -LiteralPath $ImagePath
if ($image.PSIsContainer -or $image.Extension -ne '.img' -or $image.Length -gt $disk.Size -or $image.Length -lt 65536) {
    throw 'Select the uncompressed whole-disk .img, smaller than the target USB.'
}
$destination = New-Item -ItemType Directory -Force -Path $OutputDirectory
$stamp = Get-Date -Format 'yyyyMMddTHHmmssfff'
$prefix = Join-Path $destination.FullName ('usb-inspection-' + $stamp)
function Read-Block {
    param([System.IO.FileStream]$Stream, [long]$Offset, [int]$Length)
    [void]$Stream.Seek($Offset, [System.IO.SeekOrigin]::Begin)
    $buffer = New-Object byte[] $Length
    $done = 0
    while ($done -lt $Length) {
        $count = $Stream.Read($buffer, $done, $Length - $done)
        if ($count -eq 0) { throw 'Unexpected end of disk/image.' }
        $done += $count
    }
    return ,$buffer
}
function Get-BytesHash {
    param([byte[]]$Bytes)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash($Bytes))).Replace('-', '').ToLowerInvariant() }
    finally { $sha.Dispose() }
}
$source = $null
$physical = $null
try {
    $source = [System.IO.File]::Open($image.FullName, [System.IO.FileMode]::Open,
        [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
    $expected = Read-Block -Stream $source -Offset 0 -Length 65536
    if ([System.Text.Encoding]::ASCII.GetString($expected, 512, 8) -ne 'EFI PART') {
        throw 'Source is not a GPT whole-disk image. Do not use rootfs.img.'
    }
    # Open with FileAccess.Read only, including on the administrator path.
    $physical = [System.IO.FileStream]::new(('\\.\PhysicalDrive' + $DiskNumber),
        [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read,
        [System.IO.FileShare]::ReadWrite, 512)
    $actual = Read-Block -Stream $physical -Offset 0 -Length 65536
    $imageBackupLba = [BitConverter]::ToUInt64($expected, 544)
    if ($imageBackupLba -ge ([long]($image.Length / 512))) { throw 'Source backup GPT pointer outside image.' }
    $imageEndHeader = Read-Block -Stream $physical -Offset ([long]$imageBackupLba * 512) -Length 512
    $physicalEndHeader = Read-Block -Stream $physical -Offset ([long]$disk.Size - 512) -Length 512
    $sourceBackup = Read-Block -Stream $source -Offset ([long]$imageBackupLba * 512) -Length 512
    $backupEntriesLba = [BitConverter]::ToUInt64($sourceBackup, 72)
    if ($backupEntriesLba -gt $imageBackupLba -or $backupEntriesLba -lt 1) { throw 'Invalid source backup entry location.' }
    $sourceBackupEntries = Read-Block -Stream $source -Offset ([long]$backupEntriesLba * 512) -Length 16384
    $usbBackupEntries = Read-Block -Stream $physical -Offset ([long]$backupEntriesLba * 512) -Length 16384
    $entriesOffset = [long][BitConverter]::ToUInt64($expected, 584) * 512
    if ($entriesOffset -lt 1024 -or $entriesOffset + 128 -gt $expected.Length) { throw 'Source first partition entry outside prefix.' }
    $usbEntriesLba = [BitConverter]::ToUInt64($actual, 584)
    if ($usbEntriesLba -lt 2 -or $usbEntriesLba * 512 + 16384 -gt $disk.Size -or
        [BitConverter]::ToUInt32($actual, 592) -ne 128 -or [BitConverter]::ToUInt32($actual, 596) -ne 128) {
        throw 'USB primary entry location/size is outside the supported inspection layout.'
    }
    $sourcePrimaryEntries = Read-Block -Stream $source -Offset $entriesOffset -Length 16384
    $usbPrimaryEntries = Read-Block -Stream $physical -Offset ([long]$usbEntriesLba * 512) -Length 16384
    [System.IO.File]::WriteAllBytes(($prefix + '-current-primary-entries.bin'), $usbPrimaryEntries)
    if ([System.Text.Encoding]::ASCII.GetString($physicalEndHeader, 0, 8) -eq 'EFI PART') {
        $endEntriesLba = [BitConverter]::ToUInt64($physicalEndHeader, 72)
        if ($endEntriesLba -ge 2 -and $endEntriesLba * 512 + 16384 -le $disk.Size -and
            [BitConverter]::ToUInt32($physicalEndHeader, 80) -eq 128 -and [BitConverter]::ToUInt32($physicalEndHeader, 84) -eq 128) {
            $endEntries = Read-Block -Stream $physical -Offset ([long]$endEntriesLba * 512) -Length 16384
            [System.IO.File]::WriteAllBytes(($prefix + '-physical-backup-entries.bin'), $endEntries)
        }
    }
    $rootStart = [BitConverter]::ToUInt64($expected, ([int]$entriesOffset + 32))
    if ($rootStart -lt 34 -or $rootStart * 512 + 65536 -gt $image.Length) { throw 'Invalid source root partition offset.' }
    $rootPrefix = Read-Block -Stream $physical -Offset ([long]$rootStart * 512) -Length 65536
    [System.IO.File]::WriteAllBytes(($prefix + '-first64k.bin'), $actual)
    [System.IO.File]::WriteAllBytes(($prefix + '-image-backup-header.bin'), $imageEndHeader)
    [System.IO.File]::WriteAllBytes(($prefix + '-physical-last-sector.bin'), $physicalEndHeader)
    [System.IO.File]::WriteAllBytes(($prefix + '-original-backup-entries.bin'), $usbBackupEntries)
    [System.IO.File]::WriteAllBytes(($prefix + '-root-first64k.bin'), $rootPrefix)
    $expectedHash = Get-BytesHash -Bytes $expected
    $actualHash = Get-BytesHash -Bytes $actual
    [byte[]]$primaryHeader = $actual[512..1023]
    $primaryHeaderValid = Test-GptHeaderCrc -Bytes $primaryHeader
    $primaryEntriesValid = ([ShieldGptCrc32]::Calculate($usbPrimaryEntries, 16384) -eq [BitConverter]::ToUInt32($primaryHeader, 88))
    $result = [ordered]@{
        disk_number = $DiskNumber
        disk_name = $disk.FriendlyName
        disk_bytes = [long]$disk.Size
        partition_style = [string]$disk.PartitionStyle
        image_name = $image.Name
        image_bytes = $image.Length
        image_first64k_sha256 = $expectedHash
        usb_first64k_sha256 = $actualHash
        first64k_matches_image = ($expectedHash -eq $actualHash)
        usb_gpt_signature = [System.Text.Encoding]::ASCII.GetString($actual, 512, 8)
        image_backup_lba = $imageBackupLba
        original_backup_entries_match_image = ((Get-BytesHash -Bytes $sourceBackupEntries) -eq (Get-BytesHash -Bytes $usbBackupEntries))
        current_primary_entries_lba = $usbEntriesLba
        current_primary_entries_match_image = ((Get-BytesHash -Bytes $sourcePrimaryEntries) -eq (Get-BytesHash -Bytes $usbPrimaryEntries))
        primary_header_crc_valid = $primaryHeaderValid
        primary_entries_crc_valid = $primaryEntriesValid
        primary_gpt_valid = ($primaryHeaderValid -and $primaryEntriesValid)
        first_partition_name = [System.Text.Encoding]::Unicode.GetString($usbPrimaryEntries, 56, 72).TrimEnd([char]0)
        physical_backup_header_crc_valid = (Test-GptHeaderCrc -Bytes $physicalEndHeader)
        root_start_lba_from_image = $rootStart
        ext4_magic_at_expected_root = ([BitConverter]::ToUInt16($rootPrefix, 1080) -eq 0xEF53)
        physical_disk_open_mode = 'Read only'
        note = 'Prefix match is not full-image verification; no disk writes performed.'
    }
    $json = $result | ConvertTo-Json
    [System.IO.File]::WriteAllText(($prefix + '.json'), $json)
    Write-Output $json
    Write-Output ('Evidence saved: ' + $prefix + '*')
}
finally {
    if ($physical) { $physical.Dispose() }
    if ($source) { $source.Dispose() }
}
