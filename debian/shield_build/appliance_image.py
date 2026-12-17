"""Factory-archive checks for the package-owned profile, without extraction."""
import hashlib,json,tarfile
from pathlib import PurePosixPath


def check_archive(path):
    with tarfile.open(path) as archive:
        members={}
        for member in archive:
            name=member.name.removeprefix('./').rstrip('/')
            if not name or name=='.':continue
            if name in members or name.startswith('/') or '..' in PurePosixPath(name).parts:
                raise ValueError('Ambiguous factory archive path')
            members[name]=member
        def data(name):
            member=members[name]
            if not member.isfile():raise ValueError('Expected regular file: '+name)
            return archive.extractfile(member).read()
        def require(value,message):
            if not value:raise ValueError(message)
        require(not data('etc/machine-id').strip(),'Factory machine identity present')
        require(not any(n.startswith('etc/ssh/ssh_host_') or n.endswith('/authorized_keys') or
                        n.startswith('var/lib/jellyfin/') and n.endswith('.db') for n in members),
                'Private identity or initialized database in factory archive')
        release=json.loads(data('usr/lib/shield/appliance-release.json'))
        require(release['architecture']=='arm64' and release['suite']=='trixie','Wrong release platform')
        checked=0
        for package in ('shield-platform','shield-console','shield-media-runtime','shield-appliance'):
            inventory=json.loads(data('usr/share/doc/'+package+'/file-inventory.json'))
            require(inventory['version']==release['version'],'Mixed component version')
            for name,entry in inventory['files'].items():
                member=members[name]
                require((member.uid,member.gid)==(0,0),'Wrong package owner: '+name)
                require(member.mode==int(entry['mode'],8),'Wrong package mode: '+name)
                # Explicit factory-only bring-up credential policy overrides this conffile.
                if name=='etc/ssh/sshd_config.d/10-shield.conf':
                    require(data('etc/shield/access-mode').strip()==b'bringup','Unreviewed access mode')
                    require(b'PermitRootLogin no' in data(name) and b'PasswordAuthentication yes' in data(name),'Wrong bring-up policy')
                else:require(hashlib.sha256(data(name)).hexdigest()==entry['sha256'],'Package file changed: '+name)
                checked+=1
        kernel=release['kernel']
        require('usr/lib/modules/'+kernel+'/modules.dep' in members,'Paired kernel modules missing')
        require(members['usr/bin/sudo'].uid==0 and members['usr/bin/sudo'].mode==0o4755,'sudo ownership/mode')
        require(b'0 1' in data('etc/fstab') and b'PARTLABEL=darcy-root' in data('etc/fstab'),'Wrong root policy')
        bootstrap=json.loads(data('usr/share/shield-build/bootstrap.json'))
        require(bootstrap['status']=='PASS_BOOTSTRAP_ASSEMBLY' and bootstrap['kernel']==kernel,'Bootstrap mismatch')
        require(data('etc/shield/web-console.env') and members['etc/shield/web-console.env'].mode==0o600,'Credential policy')
        return dict(status='PASS_PACKAGE_FACTORY_ARCHIVE',version=release['version'],kernel=kernel,
                    package_files_checked=checked,factory_identity_absent=True,
                    scope='Archive only; filesystem, first boot and Shield hardware require separate checks')
