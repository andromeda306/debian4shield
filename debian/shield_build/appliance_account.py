"""Selected offline administrator metadata; never copies whole account databases."""
import re


def admin_name(root):
    marker=root/'etc/shield/admin-user'
    if not marker.exists():
        return None
    if marker.is_symlink() or not marker.is_file() or marker.stat().st_size>4096:
        raise ValueError('Invalid administrator marker')
    name=marker.read_text().strip()
    if not re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}',name) or name=='root':
        raise ValueError('Invalid administrator name')
    return name


def account(root):
    name=admin_name(root)
    if name is None:return None
    def records(filename,fields):
        path=root/'etc'/filename
        if path.is_symlink() or not path.resolve().is_relative_to(root) or not path.is_file() or path.stat().st_size>4*1024**2:
            raise ValueError('Invalid offline '+filename)
        rows=[line.split(':') for line in path.read_text().splitlines() if line and not line.startswith('#')]
        if any(len(row)!=fields for row in rows):raise ValueError('Invalid '+filename+' records')
        return rows
    passwd=records('passwd',7);shadow=records('shadow',9);groups=records('group',4)
    selected=[row for row in passwd if row[0]==name]
    secrets=[row for row in shadow if row[0]==name]
    if len(selected)!=1 or len(secrets)!=1:raise ValueError('Administrator account must be unique')
    row=selected[0]
    try:uid,gid=int(row[2]),int(row[3])
    except ValueError:raise ValueError('Invalid administrator IDs') from None
    if not 1000<=uid<65534 or not 0<gid<65534 or row[5]!='/home/'+name or row[6] not in ('/bin/bash','/bin/sh','/usr/bin/bash','/usr/bin/sh'):
        raise ValueError('Unreviewed administrator account layout')
    primary=[group for group in groups if group[2]==str(gid)]
    if len(primary)!=1:raise ValueError('Administrator primary group must be unique')
    return dict(name=name,uid=uid,gid=gid,home=row[5],shell=row[6],gecos=row[4],
                primary_group=primary[0][0],groups=sorted(group[0] for group in groups if name in group[3].split(',')),
                shadow_fields=secrets[0][1:],password_application_performed=False)


def check_mapping(source,target):
    if source is None:
        if target is not None:raise ValueError('Missing source administrator metadata; migration review required')
        return
    if target is None or any(source[key]!=target[key] for key in ('name','uid','gid','home','primary_group')):
        raise ValueError('Administrator identity mapping differs; explicit migration required')
    if not set(source['groups']).issubset(set(target['groups'])):
        raise ValueError('Administrator group mapping differs; explicit migration required')
