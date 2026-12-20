"""Caddy and AdGuard Home. Core mappings are never writable through the website."""
import base64
import grp
import http.client
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
from contextlib import closing

from settings import CONFIG, HOST, LAN, PI, TARGETS

LABELS = CONFIG['labels']
DNS = CONFIG['adguard']
CORE = Path(CONFIG['services']['caddyfile'])
EXTRA = Path('/opt/picontrol/bridge/routes.caddy')
CA = CONFIG['services']['caddy_ca']


class Invalid(Exception):
    pass


def command(*args, timeout=15):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
                          text=True, timeout=timeout, env=dict(os.environ, LC_ALL='C')).stdout.strip()


def adguard(path, data=None):
    tls = ssl.create_default_context(cafile=DNS['ca_file'])
    password = Path(DNS['password_file']).read_bytes().strip()
    auth = base64.b64encode(DNS['user'].encode()+b':'+password).decode()
    with closing(http.client.HTTPSConnection(PI, DNS['port'], timeout=4, context=tls)) as conn:
        conn.request('POST' if data else 'GET', '/control/'+path,
                     json.dumps(data) if data else None,
                     {'Authorization': 'Basic '+auth, 'Content-Type': 'application/json'})
        response = conn.getresponse()
        if response.status != 200:
            raise OSError('AdGuard API')
        raw = response.read()
        return json.loads(raw) if not data else None


def protected():
    pairs = re.findall(r'^([\w.-]+\.home\.arpa) \{[^}]*?reverse_proxy (\S+)', CORE.read_text(), re.M)
    return {key: ('PiControl · Unix-Socket' if key == HOST else val) for key, val in pairs}


def validate(host, target):
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.home\.arpa', host):
        raise Invalid('Ein einzelner DNS-Name unter home.arpa ist erforderlich.')
    if host == HOST or host.split('.')[0] in LABELS or host in protected():
        raise Invalid('Diese Adresse ist geschützt.')
    match = re.fullmatch(r'https?://([0-9.]+):([1-9][0-9]{0,4})', target)
    if not match or match[1] not in TARGETS or int(match[2]) > 65535:
        raise Invalid('Nur HTTP(S) mit freigegebener IP und explizitem Port ist erlaubt.')
    if int(match[2]) in (21,22,23,25,53,111,135,139,445,2049,2375,2376,3306,5432,6379) or (
            match[1] == PI and int(match[2]) in (80,443,2019)):
        raise Invalid('Geschützter Port oder Proxy-Schleife.')


def render(mapping):
    text = '# PiControl\n'
    for host, target in sorted(mapping.items()):
        validate(host, target)
        text += (host+' {\n    tls internal\n    @outside not remote_ip '+str(LAN)+'\n'
                 '    respond @outside 403\n    reverse_proxy '+target+'\n}\n')
    return text


def custom():
    text = EXTRA.read_text()
    pairs = dict(re.findall(r'^([\w.-]+\.home\.arpa) \{[^}]*?reverse_proxy (\S+)', text, re.M))
    if render(pairs) != text:
        raise Invalid('Manuell geänderte Routendatei. Bitte per SSH prüfen.')
    return pairs


def write_routes(mapping):
    tmp = EXTRA.with_suffix('.tmp')
    tmp.write_text(render(mapping))
    os.chown(tmp, 0, grp.getgrnam('picontrol-caddy').gr_gid)
    tmp.chmod(0o640)
    tmp.replace(EXTRA)


def reload():
    base = ['docker', 'exec', 'caddy', 'caddy']
    args = ['--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile']
    command(*base, 'validate', *args)
    command(*base, 'reload', *args, '--address', 'unix//tmp/picontrol-admin.sock')


def domain(action, host, target):
    before = custom()
    after = before.copy()
    rules = [r for r in adguard('rewrite/list') if r['domain'].lower() == host]
    rule = dict(domain=host, answer=PI, enabled=True)
    if action == 'add':
        validate(host, target)
        if rules or host in before or len(before) >= 50:
            raise Invalid('Name belegt oder Höchstzahl eigener Domains erreicht.')
        after[host] = target
        change = 'add'
    elif action == 'remove' and host in before and rules == [rule]:
        del after[host]
        change = 'delete'
    else:
        raise Invalid('Nur unveränderte, selbst angelegte Zuordnungen lassen sich entfernen.')
    write_routes(after)
    try:
        reload()
        adguard('rewrite/'+change, rule)
        changed = [r for r in adguard('rewrite/list') if r['domain'] == host]
        if changed != ([rule] if action == 'add' else []):
            raise OSError('DNS validation')
    except Exception:
        write_routes(before)
        reload()
        actual = [r for r in adguard('rewrite/list') if r['domain'] == host]
        if actual != rules and actual in ([], [rule]):
            adguard('rewrite/'+('delete' if action == 'add' else 'add'), rule)
        raise
    return host+(' hinzugefügt.' if action == 'add' else ' entfernt.')


def probe(host):
    context = ssl.create_default_context(cafile=CA)
    with socket.create_connection((PI,443), timeout=3) as raw:
        with context.wrap_socket(raw, server_hostname=host) as sock:
            expires = ssl.cert_time_to_seconds(sock.getpeercert()['notAfter'])
            sock.sendall(f'GET / HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n'.encode())
            response = http.client.HTTPResponse(sock)
            response.begin()
            return response.status, expires


def domains():
    core = protected()
    extra = custom()
    rules = {r['domain']:r['answer'] for r in adguard('rewrite/list') if r.get('enabled',True)}
    rows = []
    for host, target in {**core, **extra}.items():
        label = host.split('.')[0]
        code = expires = None
        try:
            code, expires = probe(host)
        except (OSError, http.client.HTTPException):
            pass
        rows.append(dict(name=LABELS.get(label,label), domain=host, target=target,
                         dns=rules.get(host), code=code, expires=expires,
                         online=rules.get(host)==PI and code is not None and (code < 400 or code == 401),
                         custom=host in extra))
    return rows
