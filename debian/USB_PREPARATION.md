# Preparing the USB from Windows

No pre-formatting is necessary when writing the whole-disk image. It already
contains GPT and an ext4 partition named darcy-root.

Use the whole-disk image named in `AGENT/RELEASE.md` (currently
**build/debian/usb-disk-samba-final.img**) for a whole-drive image writer.
Do **not** select rootfs.img, a boot-uboot image, or the release .tar.zst.
The separate usb-disk.img.xz is a compressed copy: extract it first if your
writer does not support .xz directly.

Windows Explorer directory:

`\\wsl.localhost\Debian\<repo>\build\debian`

With [balenaEtcher](https://etcher.balena.io/), select the raw usb-disk.img,
select the exact USB drive by model/capacity, then write and let validation
finish. This erases that selected drive. Identify the drive and preserve its
contents before approving a write. If the file picker cannot use a WSL path,
copy the image to a Windows folder with Explorer first.

Windows may offer to format the ext4 partition afterward: **cancel**. It cannot
normally browse ext4; that does not mean writing failed. Safely eject the drive.

Before a hardware boot, run the read-only `windows/Inspect-UsbImage.ps1` from
Administrator PowerShell with an explicit disk number, uncompressed image path
and Windows evidence directory. It checks the actual primary GPT header and
the partition array it points to, not just Windows' cached/backup partition
view. Require `primary_gpt_valid=true`, the correct `darcy-root` entry and ext4
signature. A whole-prefix hash mismatch can be legitimate after relocating
backup GPT to the larger disk's end; CRC-valid partition metadata is decisive.

Observed hardware blocker: a modified primary header pointed at an all-zero
array at sector2016 while valid entries remained at sector2. Windows could see
the backup but Linux did not find sda1. A separately approved, evidence-bound
single-sector repair restored boot. Do not treat that historical repair helper
as a generic repair command or run it on another disk/capture.

The disk image is 4 GiB + 16 MiB. The root filesystem initially stays 4 GiB,
leaving unused space on larger drives. That is enough for initial bring-up
(roughly 2.9 GiB free), not a media library. Grow the partition and ext4 later
from Linux after identifying the actual device. GPT backup-header relocation
to the physical disk's end may be needed when growing onto a larger drive.
Do not accept blanket repair/format prompts without checking their target.

There is no EFI partition: the Shield uses its separately supplied boot payload,
not a PC/UEFI boot path. Writing this USB does **not** make a locked stock Shield
boot it. Matching Android restoration and a04 board compatibility still gate
unlocking/flashing. See DEPLOYMENT.md.

Local construction: `bash debian/make-usb-image.sh` creates regular workspace
files only, refuses an existing output and verifies partition label/layout plus
the entire embedded filesystem SHA-256 against rootfs.img. The image and
compressed copy have their own .sha256 files. No physical disk is written by
the builder.
