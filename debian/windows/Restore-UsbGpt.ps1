# Evidence-bound EMPTY-GPT restoration. Read-only unless -Apply is explicitly given.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateRange(0,255)][int]$DiskNumber,
    [Parameter(Mandatory=$true)][string]$RepairDirectory,
    [Parameter(Mandatory=$true)][string]$BackupDirectory,
    [switch]$Apply
)
$ErrorActionPreference='Stop'
if ($BackupDirectory.StartsWith('\\')) { throw 'Use a native Windows backup directory, not a WSL/UNC share.' }
$disk=Get-Disk -Number $DiskNumber
$plan=Get-Content -Raw -LiteralPath (Join-Path $RepairDirectory 'repair.json') | ConvertFrom-Json
if ($disk.BusType -ne 'USB' -or $disk.IsBoot -or $disk.IsSystem -or $disk.IsReadOnly -or $disk.IsOffline -or
    $disk.LogicalSectorSize -ne 512 -or $disk.Size -ne $plan.disk_bytes -or $disk.FriendlyName -ne $plan.disk_name) {
    throw 'Target is not the inspected online, writable, non-system USB disk.'
}
[long]$last=([long]$disk.Size/512)-1
[long]$rootEnd=[long]$plan.root_offset+[long]$plan.root_bytes
if ($plan.schema -ne 1 -or $plan.total_write_bytes -ne 33792 -or $plan.root_offset -ne 1048576 -or
    $plan.root_bytes -le 0 -or $rootEnd -ge (($last-33)*512) -or $plan.writes.Count -ne 4) { throw 'Unsupported repair geometry.' }
# These are the ONLY permitted write ranges; sector 0 and all root bytes stay untouched.
$allowed=@(
    @{name='backup-entries.bin';offset=[long](($last-32)*512);bytes=16384},
    @{name='backup-header.bin';offset=[long]($last*512);bytes=512},
    @{name='primary-entries.bin';offset=[long]1024;bytes=16384},
    @{name='primary-header.bin';offset=[long]512;bytes=512}
)
function Hash-Bytes {
    param([byte[]]$Bytes)
    $sha=[System.Security.Cryptography.SHA256]::Create()
    try {return ([BitConverter]::ToString($sha.ComputeHash($Bytes))).Replace('-','').ToLowerInvariant()}
    finally {$sha.Dispose()}
}
function Read-At {
    param([System.IO.FileStream]$Stream,[long]$Offset,[int]$Length)
    [void]$Stream.Seek($Offset,[System.IO.SeekOrigin]::Begin)
    $bytes=New-Object byte[] $Length; $done=0
    while ($done -lt $Length) {
        $n=$Stream.Read($bytes,$done,$Length-$done)
        if ($n -le 0) {throw 'Short disk read; stop.'}; $done+=$n
    }
    return ,$bytes
}
$patches=@()
for ($i=0;$i -lt 4;$i++) {
    $entry=$plan.writes[$i];$limit=$allowed[$i]
    if ($entry.file -ne $limit.name -or $entry.offset -ne $limit.offset -or $entry.bytes -ne $limit.bytes) {throw 'Write range differs from fixed GPT allowlist.'}
    [byte[]]$patch=[System.IO.File]::ReadAllBytes((Join-Path $RepairDirectory $entry.file))
    if ($patch.Length -ne $entry.bytes -or (Hash-Bytes $patch) -ne $entry.after_sha256) {throw 'Patch hash/size changed.'}
    $patches+=,$patch
}
$entries=$patches[2]
if ([BitConverter]::ToUInt64($entries,32)*512 -ne $plan.root_offset -or
    (([BitConverter]::ToUInt64($entries,40)-[BitConverter]::ToUInt64($entries,32)+1)*512) -ne $plan.root_bytes -or
    [System.Text.Encoding]::Unicode.GetString($entries,56,72).TrimEnd([char]0) -ne 'darcy-root') {throw 'Patch does not describe the checked root filesystem.'}
$stream=$null
try {
    $access=[System.IO.FileAccess]::Read
    if ($Apply) {$access=[System.IO.FileAccess]::ReadWrite}
    $stream=[System.IO.FileStream]::new(('\\.\PhysicalDrive'+$DiskNumber),[System.IO.FileMode]::Open,$access,[System.IO.FileShare]::ReadWrite,4096)
    [byte[]]$prefix=Read-At $stream 0 65536
    [byte[]]$outside=@($prefix[0..511]) + @($prefix[17408..65535])
    if ((Hash-Bytes $outside) -ne $plan.expected_outside_prefix_sha256) {throw 'USB bytes outside GPT changed since inspection.'}
    $before=@();$initialHashes=@();$allRestored=$true
    for ($i=0;$i -lt 4;$i++) {
        $bytes=Read-At $stream $plan.writes[$i].offset $plan.writes[$i].bytes
        $currentHash=Hash-Bytes $bytes
        if ($currentHash -ne $plan.writes[$i].before_sha256 -and $currentHash -ne $plan.writes[$i].after_sha256) {throw 'USB GPT differs from both captured and planned bytes; stop.'}
        if ($currentHash -ne $plan.writes[$i].after_sha256) {$allRestored=$false}
        $initialHashes+=,$currentHash
        $before+=,$bytes
    }
    if ($allRestored) {Write-Output 'GPT already matches this repair; no writes performed. Reinspect before booting.';return}
    # Full root match means the original verified image is also a byte-for-byte
    # backup of the current root. If different, preserve a separate raw backup.
    Write-Output 'Checking the entire root partition against the verified image; this may take several minutes.'
    [void]$stream.Seek([long]$plan.root_offset,[System.IO.SeekOrigin]::Begin)
    $sha=[System.Security.Cryptography.SHA256]::Create()
    try {
        $buffer=New-Object byte[] (4*1024*1024);[long]$remaining=$plan.root_bytes
        while ($remaining -gt 0) {
            $want=[int][Math]::Min([long]$buffer.Length,$remaining)
            $n=$stream.Read($buffer,0,$want)
            if ($n -le 0) {throw 'Short root read.'}
            [void]$sha.TransformBlock($buffer,0,$n,$buffer,0);$remaining-=$n
            Write-Progress -Activity 'Read-only complete root integrity check' -PercentComplete ([int](100*([long]$plan.root_bytes-$remaining)/[long]$plan.root_bytes))
        }
        [void]$sha.TransformFinalBlock((New-Object byte[] 0),0,0)
        $hash=([BitConverter]::ToString($sha.Hash)).Replace('-','').ToLowerInvariant()
    } finally {$sha.Dispose()}
    Write-Progress -Activity 'Read-only complete root integrity check' -Completed
    if ($hash -ne $plan.root_sha256) {throw 'Root differs from the verified image. NO GPT repair: collect a raw backup and investigate first.'}
    if ((Hash-Bytes (Read-At $stream $plan.root_offset 65536)) -ne $plan.root_prefix_sha256) {throw 'Root prefix changed.'}
    [void](New-Item -ItemType Directory -Force -Path $BackupDirectory)
    $backup=Join-Path $BackupDirectory (Get-Date -Format 'yyyyMMddTHHmmssfff')
    [void](New-Item -ItemType Directory -Path $backup)
    for ($i=0;$i -lt 4;$i++) {[System.IO.File]::WriteAllBytes((Join-Path $backup $plan.writes[$i].file),$before[$i])}
    Copy-Item -LiteralPath (Join-Path $RepairDirectory 'repair.json') -Destination (Join-Path $backup 'repair.json')
    Write-Output ('Checked Disk '+$DiskNumber+'; complete root SHA256 matches. Original GPT saved: '+$backup)
    if (-not $Apply) {Write-Output 'Dry-run PASS. No USB writes. Proposed action: restore exactly 33792 GPT bytes; root and MBR unchanged.';return}
    # Recheck all original ranges before ANY write. Backup table is committed first.
    for ($i=0;$i -lt 4;$i++) {
        if ((Hash-Bytes (Read-At $stream $plan.writes[$i].offset $plan.writes[$i].bytes)) -ne $initialHashes[$i]) {throw 'GPT changed during verification; refusing repair.'}
    }
    [long]$written=0
    for ($i=0;$i -lt 4;$i++) {
        $entry=$plan.writes[$i];[byte[]]$patch=$patches[$i]
        if ($initialHashes[$i] -eq $entry.after_sha256) {continue}
        [void]$stream.Seek([long]$entry.offset,[System.IO.SeekOrigin]::Begin);$stream.Write($patch,0,$patch.Length);$stream.Flush($true);$written+=$patch.Length
        if ((Hash-Bytes (Read-At $stream $entry.offset $entry.bytes)) -ne $entry.after_sha256) {throw 'GPT write/readback mismatch. Stop and preserve backups.'}
    }
    if ((Hash-Bytes (Read-At $stream $plan.root_offset 65536)) -ne $plan.root_prefix_sha256) {throw 'Unexpected root prefix change after GPT writes.'}
    Write-Output ('PASS: restored and read back '+$written+' GPT bytes. Root filesystem and sector 0 were not written.')
    Write-Output 'Safely eject/reconnect, rerun Inspect-UsbImage.ps1, and confirm darcy-root before booting.'
} finally {if ($stream) {$stream.Dispose()}}
