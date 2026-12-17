"""Reviewed binary/hardware CI inputs: hashed data only, never a runnable SDK script."""
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
MAX_BYTES = 8 * 1024**3
COMPONENTS = {
    'console': 'components/console.tar.gz',
    'media': 'components/media.tar.gz',
    'ffmpeg-source': 'components/ffmpeg.tar.xz',
    'x264-copyright': 'components/x264-copyright',
    'drm-copyright': 'components/drm-copyright',
    'nvdec-header': 'components/nvdec-header',
}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def safe(name):
    p = PurePosixPath(name)
    if not name or p.is_absolute() or '..' in p.parts or str(p) != name:
        raise ValueError('Unsafe input path')
    return name


def hardware_sources():
    paths = [ROOT / 'config.sh', ROOT / 'debian/config.sh']
    for directory in ('debian/dts', 'debian/patches', 'kernel', 'patches/u-boot'):
        paths.extend(p for p in (ROOT / directory).rglob('*') if p.is_file())
    return {str(p.relative_to(ROOT)): digest(p) for p in sorted(paths)}


def component_sources():
    paths = [ROOT/'debian/build-ffmpeg-hevc.py', ROOT/'debian/shield_build/vic_byte_planes.py',
             ROOT/'debian/shield_build/integrity.py']
    for directory in ('debian/hevc', 'debian/ffmpeg', 'debian/web-console'):
        paths.extend(p for p in (ROOT/directory).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
    return {str(p.relative_to(ROOT)): digest(p) for p in sorted(paths)}


def unpack(archive, lock, output):
    """Reject a changed archive or any non-regular/extra member before extraction."""
    if lock.get('schema') != 1 or digest(archive) != lock['archive_sha256']:
        raise ValueError('CI input archive checksum/schema mismatch')
    if output.exists() or not output.resolve().is_relative_to(ROOT / 'build'):
        raise ValueError('Fresh build output required')
    expected = lock['files']
    if not expected or len(expected) > 4096:
        raise ValueError('Input inventory cap')
    with tarfile.open(archive, 'r:*') as source:
        members = []
        names = set()
        total = 0
        for member in source:
            if len(members) >= 4096:
                raise ValueError('Archive entry cap')
            members.append(member)
            name = safe(member.name)
            if (name in names or name not in expected or not member.isfile() or
                    member.mode & 0o7000 or member.size != expected[name]['bytes']):
                raise ValueError('Unexpected/redirected CI input member')
            names.add(name)
            total += member.size
        if names != set(expected) or total > MAX_BYTES:
            raise ValueError('Missing/oversized CI input kit')
        output.mkdir(parents=True)
        try:
            for member in members:
                target = output / member.name
                target.parent.mkdir(parents=True, exist_ok=True)
                sha = hashlib.sha256()
                with source.extractfile(member) as src, target.open('xb') as dst:
                    while chunk := src.read(4 * 1024**2):
                        sha.update(chunk)
                        # Keep the reviewed factory builder image sparse on CI disks.
                        if chunk == bytes(len(chunk)):
                            dst.seek(len(chunk), 1)
                        else:
                            dst.write(chunk)
                    dst.truncate(member.size)
                target.chmod(0o644)
                if sha.hexdigest() != expected[member.name]['sha256']:
                    raise ValueError('CI input member checksum mismatch')
        except BaseException:
            # Retain partial evidence, never present an interrupted kit as verified.
            (output / 'INVALID').touch()
            raise
    return output


def check_sdk(sdk, lock):
    if (sdk / 'INVALID').exists() or lock['hardware_sources'] != hardware_sources():
        raise ValueError('Hardware recipe changed; review and repin inputs')
    if lock['component_sources'] != component_sources():
        raise ValueError('Imported component source changed; rebuild/review and repin inputs')
    for name, entry in lock['files'].items():
        path = sdk / safe(name)
        if path.is_symlink() or path.stat().st_size != entry['bytes'] or digest(path) != entry['sha256']:
            raise ValueError('CI input changed after hydration: ' + name)
    release = (sdk / 'kernel/include/config/kernel.release').read_text().strip()
    metadata = json.loads((sdk / 'modules/BUILD-METADATA.json').read_text())
    if metadata != dict(kernel_release=release, config_sha256=digest(sdk/'kernel/.config'),
                        kernel_image_sha256=digest(sdk/'kernel/arch/arm64/boot/Image.gz')):
        raise ValueError('Kernel/modules mismatch')
    if hashlib.sha256(gzip.decompress((sdk/'kernel/arch/arm64/boot/Image.gz').read_bytes())).hexdigest() != digest(sdk/'kernel/arch/arm64/boot/Image'):
        raise ValueError('VM kernel and Shield kernel mismatch')
    full = json.loads((ROOT/'debian/appliance/full.json').read_text())
    for name, path in COMPONENTS.items():
        if digest(sdk/path) != full['artifact_requirements'][name]['sha256']:
            raise ValueError('Component lock mismatch: ' + name)
    if release != json.loads((ROOT/'debian/appliance/bootstrap.json').read_text())['kernel']:
        raise ValueError('Kernel/bootstrap profile mismatch')
    verify_boot(sdk)
    return release


def verify_boot(sdk):
    from .fdt import properties
    data = (sdk/'payload/boot-hevc-server.img').read_bytes()
    if data[:8] != b'ANDROID!' or len(data) > 26738688:
        raise ValueError('Invalid reviewed boot wrapper')
    size, page, ramdisk = (struct.unpack_from('<I', data, n)[0] for n in (8, 36, 16))
    if page != 2048 or not 0 < size < len(data):
        raise ValueError('Invalid wrapper geometry')
    start = page + ((size+page-1)//page)*page
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
        fit = Path(tmp)/'payload.itb'
        fit.write_bytes(data[start:start+ramdisk])
        props = properties(fit)
        if props['/images/kernel', 'data'] != (sdk/'kernel/arch/arm64/boot/Image.gz').read_bytes():
            raise ValueError('Kernel/payload mismatch')
        if props['/images/initramfs', 'data'] != (sdk/'initramfs/firmware.cpio.gz').read_bytes():
            raise ValueError('Firmware/payload mismatch')
        dtb = Path(tmp)/'board.dtb'
        dtb.write_bytes(props['/images/fdt', 'data'])
        tree = properties(dtb)
        if b'nvidia,p2894-0050-a04' not in tree['/', 'compatible'].split(b'\0'):
            raise ValueError('Wrong Shield board profile')
        for node in ('dc@54200000', 'dc@54240000', 'sor@54540000', 'sor@54580000'):
            if tree['/host1x@50000000/'+node, 'status'] != b'disabled\0':
                raise ValueError('HDMI profile isolation changed')
        args = tree['/chosen', 'bootargs'].rstrip(b'\0').decode().split()
        if 'root=PARTLABEL=darcy-root' not in args or 'ro' not in args:
            raise ValueError('External read-only initial root required')
        if any(x.startswith('systemd.mask=jellyfin') for x in args):
            raise ValueError('Diagnostic service mask in server payload')
