# Reads the identified USB partition only; writes a private host image and receipt.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateRange(0,255)][int]$DiskNumber,
    [Parameter(Mandatory=$true)][string]$InspectionJson,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [string]$GeometryImage
)
$ErrorActionPreference = 'Stop'
# WSL UNC shares can accept all bytes but cancel Flush(true). Use a native
# Windows destination so a completed backup has an explicit durable receipt.
if ($OutputDirectory.StartsWith('\\')) {
    throw 'Use a native Windows output directory (for example C:\Users\you\Downloads\shield-usb-backup), not a WSL/UNC share. A prior partial copy is not a verified backup.'
}
$evidence = Get-Content -Raw -LiteralPath $InspectionJson | ConvertFrom-Json
$disk = Get-Disk -Number $DiskNumber
if ($disk.BusType -ne 'USB' -or $disk.IsBoot -or $disk.IsSystem -or
    $disk.Size -ne $evidence.disk_bytes -or $disk.LogicalSectorSize -ne 512 -or
    -not $evidence.primary_gpt_valid -or -not $evidence.ext4_magic_at_expected_root) {
    throw 'Disk/evidence does not identify the inspected external Linux USB.'
}
function Read-Exact {
    param([System.IO.FileStream]$Stream,[long]$Offset,[int]$Length)
    [void]$Stream.Seek($Offset,[System.IO.SeekOrigin]::Begin)
    $data = New-Object byte[] $Length
    $position = 0
    while ($position -lt $Length) {
        $count = $Stream.Read($data,$position,$Length-$position)
        if ($count -le 0) { throw 'Short source read.' }
        $position += $count
    }
    return ,$data
}
function Get-BytesHash {
    param([byte[]]$Bytes)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash($Bytes))).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}
$source=$null; $destination=$null; $sha=$null
try {
    $source=[System.IO.FileStream]::new(('\\.\PhysicalDrive'+$DiskNumber),
        [System.IO.FileMode]::Open,[System.IO.FileAccess]::Read,[System.IO.FileShare]::ReadWrite)
    $prefix=Read-Exact $source 0 65536
    if ((Get-BytesHash $prefix) -ne $evidence.usb_first64k_sha256) {
        throw 'USB changed since inspection; collect fresh evidence before backup.'
    }
    $entriesLba=[BitConverter]::ToUInt64($prefix,584)
    if ($entriesLba -ne 2) { throw 'Backup expects the validated canonical GPT.' }
    $entries=Read-Exact $source 1024 16384
    $geometrySource='usb-gpt'
    $label=[System.Text.Encoding]::Unicode.GetString($entries,56,72).TrimEnd([char]0)
    $start=[BitConverter]::ToUInt64($entries,32)
    $last=[BitConverter]::ToUInt64($entries,40)
    if ($label -ne 'darcy-root' -and -not [string]::IsNullOrWhiteSpace($GeometryImage)) {
        # Only an entirely empty captured table can use image-derived bounds.
        foreach ($value in $entries) {if ($value -ne 0) {throw 'Nonempty unexpected table; image geometry fallback refused.'}}
        $image=Get-Item -LiteralPath $GeometryImage
        if ($image.PSIsContainer -or $image.Length -ne $evidence.image_bytes -or $image.Length -gt $disk.Size) {throw 'Geometry image size differs from inspection.'}
        $imageStream=[System.IO.File]::OpenRead($image.FullName)
        try {$imagePrefix=Read-Exact $imageStream 0 65536} finally {$imageStream.Dispose()}
        if ((Get-BytesHash $imagePrefix) -ne $evidence.image_first64k_sha256 -or
            [System.Text.Encoding]::ASCII.GetString($imagePrefix,512,8) -ne 'EFI PART' -or
            [BitConverter]::ToUInt64($imagePrefix,584) -ne 2) {throw 'Geometry image prefix differs from inspected image.'}
        $label=[System.Text.Encoding]::Unicode.GetString($imagePrefix,1080,72).TrimEnd([char]0)
        $start=[BitConverter]::ToUInt64($imagePrefix,1056)
        $last=[BitConverter]::ToUInt64($imagePrefix,1064)
        if (([long]$last+1)*512 -gt $image.Length) {throw 'Root bounds outside geometry image.'}
        $geometrySource='verified-image-prefix-empty-gpt'
    }
    if ($label -ne 'darcy-root' -or $start -ne $evidence.root_start_lba_from_image -or
        $last -le $start -or $last -ge ([long]($disk.Size/512))) { throw 'Unexpected root partition geometry.' }
    $offset=[long]$start*512; $length=([long]$last-[long]$start+1)*512
    $rootPrefix=Read-Exact $source $offset 65536
    if ([BitConverter]::ToUInt16($rootPrefix,1080) -ne 0xEF53) { throw 'Missing ext4 superblock.' }
    $directory=New-Item -ItemType Directory -Force -Path $OutputDirectory
    $path=Join-Path $directory.FullName ((Get-Date -Format 'yyyyMMddTHHmmssfff')+'-rootfs.img')
    $destination=[System.IO.FileStream]::new($path,[System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::Write,[System.IO.FileShare]::None)
    $sha=[System.Security.Cryptography.SHA256]::Create()
    [void]$source.Seek($offset,[System.IO.SeekOrigin]::Begin)
    $buffer=New-Object byte[] (4*1024*1024); [long]$done=0
    while ($done -lt $length) {
        $want=[int][Math]::Min([long]$buffer.Length,[long]($length-$done))
        $read=$source.Read($buffer,0,$want)
        if ($read -le 0) { throw 'Short USB read; backup incomplete.' }
        $destination.Write($buffer,0,$read)
        [void]$sha.TransformBlock($buffer,0,$read,$buffer,0)
        $done+=$read
        Write-Progress -Activity 'Read-only Shield root backup' -PercentComplete ([int](100*$done/$length))
    }
    [void]$sha.TransformFinalBlock((New-Object byte[] 0),0,0)
    $destination.Flush($true); $destination.Dispose(); $destination=$null
    $copiedHash=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
    $sourceHash=([BitConverter]::ToString($sha.Hash)).Replace('-','').ToLowerInvariant()
    if ($copiedHash -ne $sourceHash) { throw 'Destination readback checksum mismatch; backup is not verified.' }
    Write-Progress -Activity 'Read-only Shield root backup' -Completed
    $receipt=[ordered]@{disk_number=$DiskNumber;disk_bytes=[long]$disk.Size;
        source_offset=$offset;bytes=$length;image_path=$path;geometry_source=$geometrySource;
        sha256=([BitConverter]::ToString($sha.Hash)).Replace('-','').ToLowerInvariant();
        destination_readback_verified=$true;usb_writes_performed=$false;note='Raw partition backup, not a filesystem health verdict.'}
    if ((Get-BytesHash (Read-Exact $source 0 65536)) -ne $evidence.usb_first64k_sha256 -or
        (Get-BytesHash (Read-Exact $source $offset 65536)) -ne (Get-BytesHash $rootPrefix)) {throw 'USB metadata/root prefix changed during backup; preserve output but do not treat it as a stable backup.'}
    $json=$receipt|ConvertTo-Json
    [System.IO.File]::WriteAllText(($path+'.json'),$json)
    Write-Output $json
}
finally {
    if ($source) {$source.Dispose()}
    if ($destination) {$destination.Dispose()}
    if ($sha) {$sha.Dispose()}
}
