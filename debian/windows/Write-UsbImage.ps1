# Whole USB image replacement. Destructive only with explicit -Apply.
# Writes no internal Shield partitions and never invokes Fastboot.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateRange(0,255)][int]$DiskNumber,
    [Parameter(Mandatory=$true)][string]$ImagePath,
    [Parameter(Mandatory=$true)][string]$PlanDirectory,
    [switch]$Apply
)
$ErrorActionPreference='Stop'
$plan=Get-Content -Raw -LiteralPath (Join-Path $PlanDirectory 'write.json') | ConvertFrom-Json
$disk=Get-Disk -Number $DiskNumber
if ($disk.BusType -ne 'USB' -or $disk.IsBoot -or $disk.IsSystem -or $disk.IsReadOnly -or $disk.IsOffline -or
    $disk.LogicalSectorSize -ne 512 -or $disk.Size -ne $plan.disk_bytes -or $disk.FriendlyName -ne $plan.disk_name) {throw 'Not the inspected writable, online, non-system USB disk.'}
$image=Get-Item -LiteralPath $ImagePath
if ($image.PSIsContainer -or $image.Extension -ne '.img' -or $image.Length -ne $plan.image_bytes -or $image.Length -ge $disk.Size) {throw 'Wrong source image size/type.'}
if ($plan.schema -ne 1 -or $plan.patches.Count -ne 3) {throw 'Unsupported write plan.'}
[long]$last=([long]$disk.Size/512)-1
$allowed=@(@{name='backup-entries.bin';offset=[long](($last-32)*512);bytes=16384},@{name='backup-header.bin';offset=[long]($last*512);bytes=512},@{name='primary-prefix.bin';offset=[long]0;bytes=1024})
function Hash-Bytes {
    param([byte[]]$Bytes)
    $sha=[System.Security.Cryptography.SHA256]::Create()
    try {return ([BitConverter]::ToString($sha.ComputeHash($Bytes))).Replace('-','').ToLowerInvariant()} finally {$sha.Dispose()}
}
function Read-At {
    param([System.IO.FileStream]$Stream,[long]$Offset,[int]$Length)
    [void]$Stream.Seek($Offset,[System.IO.SeekOrigin]::Begin);$data=New-Object byte[] $Length;$done=0
    while ($done -lt $Length) {$n=$Stream.Read($data,$done,$Length-$done);if ($n -le 0) {throw 'Short disk read.'};$done+=$n}
    return ,$data
}
$patches=@()
for ($i=0;$i -lt 3;$i++) {
    $entry=$plan.patches[$i];$limit=$allowed[$i]
    if ($entry.file -ne $limit.name -or $entry.offset -ne $limit.offset -or $entry.bytes -ne $limit.bytes) {throw 'Unexpected metadata write range.'}
    [byte[]]$patch=[System.IO.File]::ReadAllBytes((Join-Path $PlanDirectory $entry.file))
    if ($patch.Length -ne $entry.bytes -or (Hash-Bytes $patch) -ne $entry.sha256) {throw 'Metadata patch hash mismatch.'}
    $patches+=,$patch
}
$source=$null;$target=$null;$metadataReader=$null
$devicePath=('\\.\PhysicalDrive'+$DiskNumber)
try {
    $source=[System.IO.FileStream]::new($image.FullName,[System.IO.FileMode]::Open,[System.IO.FileAccess]::Read,[System.IO.FileShare]::Read,4194304)
    $sha=[System.Security.Cryptography.SHA256]::Create()
    try {$imageHash=([BitConverter]::ToString($sha.ComputeHash($source))).Replace('-','').ToLowerInvariant()} finally {$sha.Dispose()}
    if ($imageHash -ne $plan.image_sha256) {throw 'Image checksum mismatch. No disk write attempted.'}
    $access=[System.IO.FileAccess]::Read
    if ($Apply) {$access=[System.IO.FileAccess]::ReadWrite}
    $target=[System.IO.FileStream]::new($devicePath,[System.IO.FileMode]::Open,$access,[System.IO.FileShare]::ReadWrite,4194304)
    $prefixHash=Hash-Bytes (Read-At $target 0 65536)
    if ($prefixHash -ne $plan.expected_current_prefix_sha256 -and $prefixHash -ne $plan.expected_written_prefix_sha256) {throw 'USB identity/prefix changed; collect fresh inspection before writing.'}
    Write-Output ('Checked Disk '+$DiskNumber+' '+$disk.FriendlyName+'; source SHA256 verified.')
    if (-not $Apply) {Write-Output 'Dry-run PASS. No USB writes. -Apply replaces the USB contents with the verified image and matching physical-end GPT.';return}
    Write-Output 'Replacing USB image. Do not disconnect until verification finishes.'
    # Data first, then backup GPT, then MBR/primary header last. No sparse skipping:
    # every source byte from offset1024 is copied, including filesystem free space.
    [void]$source.Seek(1024,[System.IO.SeekOrigin]::Begin);[void]$target.Seek(1024,[System.IO.SeekOrigin]::Begin)
    $buffer=New-Object byte[] 4194304;[long]$done=1024
    while ($done -lt $image.Length) {
        $want=[int][Math]::Min([long]$buffer.Length,[long]($image.Length-$done));$n=$source.Read($buffer,0,$want)
        if ($n -le 0) {throw 'Short image read; USB write incomplete.'}
        $target.Write($buffer,0,$n);$done+=$n
        Write-Progress -Activity 'Write complete USB image' -PercentComplete ([int](100*$done/[long]$image.Length))
    }
    $target.Flush($true);Write-Progress -Activity 'Write complete USB image' -Completed
    for ($i=0;$i -lt 3;$i++) {
        $entry=$plan.patches[$i];[byte[]]$patch=$patches[$i]
        [void]$target.Seek([long]$entry.offset,[System.IO.SeekOrigin]::Begin);$target.Write($patch,0,$patch.Length);$target.Flush($true)
    }
    Write-Output 'Verifying the complete written image by reading it back.'
    [void]$target.Seek(0,[System.IO.SeekOrigin]::Begin);[long]$remaining=$image.Length;$sha=[System.Security.Cryptography.SHA256]::Create()
    try {
        while ($remaining -gt 0) {
            $want=[int][Math]::Min([long]$buffer.Length,$remaining);$n=$target.Read($buffer,0,$want)
            if ($n -le 0) {throw 'Short readback.'}
            [void]$sha.TransformBlock($buffer,0,$n,$buffer,0);$remaining-=$n
            Write-Progress -Activity 'Verify complete USB image' -PercentComplete ([int](100*([long]$image.Length-$remaining)/[long]$image.Length))
        }
        [void]$sha.TransformFinalBlock((New-Object byte[] 0),0,0);$writtenHash=([BitConverter]::ToString($sha.Hash)).Replace('-','').ToLowerInvariant()
    } finally {$sha.Dispose()}
    Write-Progress -Activity 'Verify complete USB image' -Completed
    if ($writtenHash -ne $plan.expected_written_image_sha256) {throw 'USB readback differs. Do not boot; preserve the error and inspect the USB.'}
    # Reopen for independent small, sector-sized reads. Do not reuse the large
    # sequential read buffer for tiny reads at the physical end of a USB device.
    $target.Dispose();$target=$null
    $metadataReader=[System.IO.FileStream]::new($devicePath,[System.IO.FileMode]::Open,[System.IO.FileAccess]::Read,[System.IO.FileShare]::ReadWrite,512)
    foreach ($entry in $plan.patches) {
        $actualHash=Hash-Bytes (Read-At $metadataReader $entry.offset $entry.bytes)
        if ($actualHash -ne $entry.sha256) {throw ('GPT readback changed: '+$entry.file+' at byte '+$entry.offset+'; expected '+$entry.sha256+'; actual '+$actualHash+'. Do not boot.')}
    }
    Write-Output 'PASS: complete image readback and both GPT copies verified. Root bytes exactly match the source image.'
    Write-Output 'Safely eject, reconnect to Windows and run Inspect-UsbImage.ps1 BEFORE returning the USB to the Shield.'
} finally {if ($metadataReader) {$metadataReader.Dispose()};if ($target) {$target.Dispose()};if ($source) {$source.Dispose()}}
