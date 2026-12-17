"""Build a partial CycloneDX inventory from the installed-package receipt."""

from uuid import uuid4


def appliance_sbom(bootstrap, image_sha256, boot_sha256):
    packages = bootstrap['packages']
    components = [
        {'type': 'application', 'name': name, 'version': version,
         'bom-ref': 'dpkg:' + name}
        for name, version in sorted(packages.items())
    ]
    components.append({
        'type': 'file',
        'name': 'boot-hevc-server.img',
        'version': bootstrap['kernel'],
        'hashes': [{'alg': 'SHA-256', 'content': boot_sha256}],
    })
    return {
        'bomFormat': 'CycloneDX',
        'specVersion': '1.6',
        'serialNumber': uuid4().urn,
        'version': 1,
        'metadata': {
            'component': {
                'type': 'operating-system',
                'name': 'Debian on Shield USB image',
                'version': packages['shield-appliance'],
                'hashes': [{'alg': 'SHA-256', 'content': image_sha256}],
            },
            'properties': [{
                'name': 'shield:inventory:scope',
                'value': 'Installed dpkg packages and boot payload. Embedded components, licenses, and dependency graph are incomplete.',
            }],
        },
        'components': components,
        'compositions': [{'aggregate': 'incomplete'}],
    }
