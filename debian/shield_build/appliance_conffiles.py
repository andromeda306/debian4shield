"""Conservative three-way selection for offline, package-owned configuration."""
import hashlib,json
from .appliance import relative


def baselines(root,names):
    result={}
    for path in sorted((root/'usr/share/doc').glob('shield-*/file-inventory.json')):
        if path.is_symlink() or not path.resolve().is_relative_to(root) or path.stat().st_size>4*1024**2:
            raise ValueError('Invalid package configuration inventory')
        inventory=json.loads(path.read_bytes())
        for name,entry in inventory['files'].items():
            relative(name)
            if name in names and name.startswith('etc/'):
                if name in result:raise ValueError('Duplicate configuration ownership')
                result[name]=entry['sha256']
    return result


def plan(source,old_bases,target_root,new_bases):
    """Return candidate defaults to retain; refuse ambiguous concurrent changes."""
    keep={}
    for name in sorted(set(old_bases)|set(new_bases)):
        if name not in source:continue
        target=target_root/relative(name)
        if target.is_symlink() or not target.resolve().is_relative_to(target_root) or not target.is_file():
            raise ValueError('Configuration conflict: target path changed: '+name)
        target_hash=hashlib.sha256(target.read_bytes()).hexdigest()
        actual=source[name]['sha256'];old=old_bases.get(name);new=new_bases.get(name)
        if actual==target_hash:continue
        # Target must itself match the candidate's packaged default before
        # retaining it; never discard target operator changes silently.
        if old is not None and actual==old and new is not None and target_hash==new:
            keep[name]=target_hash
        elif old is not None and old==new and target_hash==new:
            continue  # Only the source operator changed the setting.
        else:
            raise ValueError('Configuration conflict requires explicit merge: '+name)
    return keep
