"""Read host telemetry and submit explicitly supported operations to systemd."""
from collections import deque
from contextlib import closing
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time

import routes
from routes import Invalid, adguard, command, PI
from settings import CONFIG

CONTAINERS = ('adguardhome', 'caddy', 'uptime-kuma')
BACKUP = CONFIG['backup']
SSD = BACKUP['uuid']
SERVICE = BACKUP['unit'] + '.service'
TIMER = BACKUP['unit'] + '.timer'
history = deque(maxlen=5761)
snapshot = {}
dirty = threading.Event()
last_cpu = None


def stamp(value):
    return int(datetime.fromisoformat(value.replace('Z','+00:00')).timestamp())


def has_ssd():
    try:
        return bool(SSD) and command('findmnt','-rn','-o','UUID','--mountpoint',BACKUP['mount']) == SSD
    except subprocess.CalledProcessError:
        return False


def disks():
    result = []
    for path, name in (('/', 'System-SD'), (BACKUP['mount'], 'USB-SSD')):
        if path != '/' and not has_ssd():
            continue
        total, used, free = shutil.disk_usage(path)
        result.append(dict(name=name, mount=path, total=total, free=free,
                           percent=round(100*used/(used+free),1)))
    return result


def units():
    names = ['docker.service','ssh.service',TIMER,'picontrol-update.service',
             'picontrol-agent.service','picontrol.socket']
    return [dict(name=name, status=prop(name, 'ActiveState')) for name in names
            if prop(name,'LoadState') != 'not-found']


def prop(name, key):
    return command('systemctl','show',name,'-p',key,'--value')


def backup():
    mounted = has_ssd()
    result = prop(SERVICE,'Result')
    active = prop(SERVICE,'ActiveState')
    next_run = prop(TIMER,'NextElapseUSecRealtime')
    info = dict(last=None, next=int(command('date','-d',next_run,'+%s')) if next_run and next_run != 'n/a' else None,
                result='Läuft' if active in ('activating','active') else 'failed' if result != 'success' else 'Unbekannt',
                timer=prop(TIMER,'ActiveState')=='active', mounted=mounted, count=None, snapshots=[])
    if not mounted or active in ('activating','active'):
        return info
    with open(BACKUP['lock'],'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return info
        raw = command('restic','--no-lock','--no-cache','--password-file',BACKUP['password_file'],
                      '-r',BACKUP['repository'],'snapshots','--json',timeout=40)
    snaps = sorted([dict(id=s['short_id'],time=stamp(s['time'])) for s in json.loads(raw)],
                   key=lambda r:r['time'],reverse=True)
    info.update(snapshots=snaps,count=len(snaps))
    if snaps:
        info['last'] = snaps[0]['time']
        if result == 'success':
            info['result'] = 'success' if time.time()-info['last'] < 36*3600 else 'Überfällig'
    return info


def containers():
    rows = []
    for c in json.loads(command('docker','inspect','--type=container',*CONTAINERS)):
        config = c['Config']
        state = c['State']
        image = config['Image'].split('@')[0]
        version = (config.get('Labels') or {}).get('org.opencontainers.image.version','').lstrip('v')
        ports = [p for p, bind in (c['NetworkSettings']['Ports'] or {}).items() if bind]
        rows.append(dict(name=c['Name'].strip('/'),version=version or c['Image'][7:19],image=image,
                         status=state['Status'],health=state.get('Health',{}).get('Status'),
                         restarts=c['RestartCount'],started=stamp(state['StartedAt']) if not state['StartedAt'].startswith('0001') else None,
                         ports=ports,id=c['Id'][:12]))
    return rows


def network():
    rows = []
    for link in json.loads(command('ip','-j','-s','addr')):
        if link['ifname'].startswith(('lo','br-','docker','veth')):
            continue
        stats = link.get('stats64') or link['stats']
        ip = ', '.join(f"{r['local']}/{r['prefixlen']}" for r in link['addr_info'] if r['family']=='inet')
        rows.append(dict(name=link['ifname'],ip=ip or '–',state=link['operstate'],
                         rx=stats['rx']['bytes'],tx=stats['tx']['bytes']))
    return rows


def monitors():
    with closing(sqlite3.connect(Path(CONFIG['services']['kuma_database']).as_uri()+'?mode=ro', uri=True, timeout=1)) as db:
        db.execute('pragma trusted_schema=off')
        rows = db.execute('''SELECT m.name,h.status,unixepoch(h.time),h.ping FROM monitor m
            LEFT JOIN heartbeat h ON h.id=(SELECT id FROM heartbeat WHERE monitor_id=m.id
            ORDER BY id DESC LIMIT 1) WHERE m.active=1 ORDER BY m.name''')
        return [dict(name=n,ok=s==1,time=t,ping=p) for n,s,t,p in rows]


def protection():
    state, stats = adguard('status'), adguard('stats')
    q,b = stats['num_dns_queries'],stats['num_blocked_filtering']
    return dict(enabled=state.get('protection_enabled'),queries=q,blocked=b,
                percent=round(100*b/q,1) if q else 0, version=state['version'].lstrip('v'))


def updates():
    return command('apt','list','--upgradable',timeout=30).splitlines()[1:]


def metrics():
    global last_cpu
    data = list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    total, idle = sum(data), sum(data[3:5])
    prev_total, prev_idle = last_cpu or (0,0)
    last_cpu = total, idle
    cpu = round(100*(1-(idle-prev_idle)/max(1,total-prev_total)),1)
    mem = dict(re.findall(r'^(\w+):\s+(\d+)',Path('/proc/meminfo').read_text(),re.M))
    ram = round(100*(1-int(mem['MemAvailable'])/int(mem['MemTotal'])),1)
    temp = round(int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000,1)
    point = dict(time=int(time.time()),cpu=cpu,ram=ram,temp=temp)
    history.append(point)
    return dict(**point,host=socket.gethostname(),ip=PI,ramTotal=int(mem['MemTotal'])*1024,load=os.getloadavg(),
                model=Path('/proc/device-tree/model').read_text().strip('\0'),kernel=os.uname().release,
                os='Debian '+Path('/etc/debian_version').read_text().strip(),
                uptime=int(float(Path('/proc/uptime').read_text().split()[0])))


def sample():
    global snapshot
    cache, due, errors = {}, {}, {}
    sources = [('containers',containers,15,[]),('network',network,15,[]),('disks',disks,60,[]),
               ('monitors',monitors,60,[]),('adguard',protection,60,None),('units',units,60,[]),
               ('docker',lambda:command('docker','version','--format','{{.Server.Version}}'),600,None),
               ('backup',backup,300,None),('updates',updates,300,[]),('domains',routes.domains,120,[])]
    while True:
        dirty.clear()
        start_time = time.monotonic()
        current = metrics()
        for key, read, interval, default in sources:
            if due.get(key,0) > start_time:
                continue
            try:
                cache[key] = read()
                due[key] = start_time+interval-0.1
                errors.pop(key,None)
            except Exception as exc:
                print(key, type(exc).__name__, file=sys.stderr)
                cache[key] = default
                errors[key] = 'Daten fehlen für '+key+'.'
        warnings = list(errors.values())
        if not (cache['adguard'] or {}).get('enabled'):
            warnings.append('DNS-Schutz ist aus oder nicht erreichbar.')
        b = cache['backup'] or {}
        if not b.get('mounted') or not b.get('timer') or b.get('result') not in ('success','Läuft'):
            warnings.append('USB-SSD, Zeitplan und letzte Sicherung prüfen.')
        for c in cache['containers']:
            if c['status'] != 'running' or c['health'] == 'unhealthy':
                warnings.append(c['name']+' ist nicht betriebsbereit.')
        for disk in cache['disks']:
            if disk['percent'] >= 85:
                warnings.append(disk['name']+' ist fast voll.')
        for row in cache['domains']:
            if not row['online']:
                warnings.append(row['domain']+' prüfen.')
        for row in cache['monitors']:
            if not row['ok']:
                warnings.append('Uptime Kuma meldet '+row['name']+' als nicht erreichbar.')
        snapshot = dict(**current,**cache,history=list(history),warnings=warnings)
        if dirty.wait(max(1,15-(time.monotonic()-start_time))):
            due.clear()


def status():
    if not snapshot or time.time()-snapshot['time'] > 180:
        raise OSError('Status unavailable')
    return snapshot


def start():
    threading.Thread(target=sample,daemon=True).start()


def logs(name):
    if name in CONTAINERS:
        proc = subprocess.run(['docker','logs','--timestamps','--tail','100',name],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=8,check=True)
        lines = proc.stdout.decode(errors='replace').splitlines()
    elif name in ('backup','system'):
        selector = ['-u', SERVICE] if name=='backup' else ['-u','picontrol-agent','-u','picontrol','-u','docker']
        lines = command('journalctl','--no-pager','-o','short-iso','-n','100',*selector).splitlines()
    else:
        raise Invalid('Unbekannte Quelle.')
    # Skip request dumps, URLs with parameters and likely secrets entirely.
    private = re.compile(r'passw|token|key|secret|auth|cookie|headers?|query|session|bearer|://[^ ]*@|\?|[a-z0-9_+/=-]{36}',re.I)
    return [line[:360] for line in lines if line and not private.search(line)][-60:]


def ready():
    if prop(SERVICE,'ActiveState') not in ('inactive','failed'):
        raise Invalid('Datensicherung läuft. Bitte später wiederholen.')


def action(kind, name):
    ready()
    if kind == 'restart' and name in CONTAINERS:
        command('systemd-run','--collect','--on-active=3s','/usr/bin/docker','restart',name)
        msg = 'Neustart für '+name+' geplant.'
    elif kind == 'backup' and has_ssd():
        command('systemctl','start','--no-block',SERVICE)
        msg = 'Datensicherung angefordert.'
    elif kind == 'check-updates':
        command('systemctl','start','--no-block','picontrol-update.service')
        msg = 'Paketprüfung gestartet. Liste wird nach Abschluss aktualisiert.'
    elif kind in ('reboot','poweroff'):
        command('systemd-run','--collect','--on-active=5s','/usr/bin/systemctl',kind)
        msg = 'Neustart angefordert.' if kind=='reboot' else 'Herunterfahren angefordert.'
    else:
        raise Invalid('Aktion nicht verfügbar. Bei Backups SSD prüfen.')
    dirty.set()
    return msg


def domain(kind, host, target):
    ready()
    msg = routes.domain(kind, host, target)
    dirty.set()
    return msg
