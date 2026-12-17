"""Read-only socket/route inventory. No scanning, DNS lookup or root access."""
import ipaddress
import json
import os

from console_process import command, read_text


def endpoint(value):
    address, _, port = value.rpartition(':')
    return address.strip('[]'), int(port) if port.isdigit() else None


def connections(output, web_port=8080):
    ports = {22: 'SSH', web_port: 'Web console', 445: 'SMB', 8096: 'Jellyfin', 8920: 'Jellyfin TLS'}
    result = []
    for line in output.splitlines():
        fields = line.split()
        if len(fields) < 4:
            continue
        local, port = endpoint(fields[-2])
        remote, remote_port = endpoint(fields[-1])
        if port not in ports:
            continue
        try:
            if ipaddress.ip_address(remote.split('%')[0]).is_loopback:
                continue
        except ValueError:
            continue
        result.append({'service': ports[port], 'local_address': local, 'local_port': port,
                       'remote_address': remote, 'remote_port': remote_port})
    return result[:64]


def json_list(value):
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, list) else []
    except ValueError:
        return []


async def snapshot():
    import asyncio
    sockets, routes, neighbours = await asyncio.gather(
        command('ss', '-Htn', 'state', 'established'),
        command('ip', '-j', 'route', 'show', 'default'),
        command('ip', '-j', 'neigh', 'show'))
    return {'connections': connections(sockets, int(os.environ.get('SHIELD_WEB_PORT', '8080'))),
            'connections_available': bool(sockets),
            'default_routes': [{'interface': r.get('dev'), 'gateway': r.get('gateway'),
                                'metric': r.get('metric')} for r in json_list(routes)[:8]],
            'neighbours': [{'address': n.get('dst'), 'interface': n.get('dev'),
                            'state': n.get('state', [])} for n in json_list(neighbours)[:32]],
            'note': 'Established inbound TCP connections, not authenticated users. Neighbours are not confirmed clients.'}


def link_details(name):
    # Called only with names obtained from the kernel's ip-address inventory.
    if '/' in name or name in {'.', '..'}:
        return {}
    base = '/sys/class/net/' + name + '/'
    speed = read_text(base + 'speed')
    return {'mac': read_text(base + 'address'), 'carrier': read_text(base + 'carrier') == '1',
            'speed_mbps': int(speed) if speed.isdigit() else None,
            'duplex': read_text(base + 'duplex') or None}
