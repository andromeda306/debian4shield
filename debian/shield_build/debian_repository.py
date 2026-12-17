"""Authenticate Debian indexes without installing packages or running hooks."""
import lzma
from pathlib import Path
import re
import subprocess

from .integrity import checked

MIRROR = 'https://deb.debian.org/debian/'


def download(relative, destination):
    if relative.startswith('/') or '..' in Path(relative).parts:
        raise ValueError('Unsafe repository path')
    subprocess.run(['curl', '--fail', '--location', '--retry', '2',
                    MIRROR + relative, '-o', str(destination)], check=True)


def package_index(out, component):
    if component not in {'main', 'non-free-firmware'}:
        raise ValueError('Unsupported Debian component')
    release = out / 'InRelease'
    download('dists/trixie/InRelease', release)
    subprocess.run(['gpgv', '--keyring', '/usr/share/keyrings/debian-archive-keyring.gpg',
                    str(release)], check=True)
    path = f'{component}/binary-arm64/Packages.xz'
    signed = release.read_text().split('SHA256:\n', 1)[1].split('\nSHA', 1)[0]
    matches = re.findall(r'^ ([0-9a-f]{64})\s+(\d+)\s+' + re.escape(path) + r'$', signed, re.M)
    if len(matches) != 1:
        raise ValueError('Missing unique SHA256 package index')
    index = out / 'Packages.xz'
    download('dists/trixie/' + path, index)
    checked(index.read_bytes(), *matches[0])
    packages = {}
    for stanza in lzma.decompress(index.read_bytes()).decode().split('\n\n'):
        fields = dict(line.split(': ', 1) for line in stanza.splitlines()
                      if ': ' in line and not line.startswith(' '))
        if 'Package' in fields:
            packages[fields['Package']] = fields
    return packages, matches[0][0]


def extract_package(fields, out, destination):
    package = out / Path(fields['Filename']).name
    download(fields['Filename'], package)
    checked(package.read_bytes(), fields['SHA256'], fields['Size'])
    subprocess.run(['dpkg-deb', '--extract', str(package), str(destination)], check=True)
    return package
