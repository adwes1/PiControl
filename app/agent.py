"""Local privileged service. One request at a time, fixed operations only."""
import collections
import getpass
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import secrets
import signal
import socketserver
import sys
import time

import system
from settings import FIRST, LAN, USER

STATE = Path('/var/lib/picontrol')


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768, r=8,
                          p=3, maxmem=67108864).hex()


def password_file(folder, password, setup=False):
    salt = secrets.token_hex(24)
    tmp = folder / 'credential.new'
    with tmp.open('w') as stream:
        json.dump(dict(salt=salt, key=derive(password, salt), setup=setup), stream)
        stream.flush()
        os.fsync(stream.fileno())
    if setup:
        os.link(tmp, folder / 'credential')
        tmp.unlink()
    else:
        tmp.replace(folder / 'credential')
    fd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Service:
    def __init__(self, path):
        self.path = path
        self.auth = json.loads((path / 'credential').read_text())
        self.sessions = {}
        self.failures = collections.defaultdict(list)
        self.events = collections.deque(maxlen=80)
        if (path / 'events').exists():
            self.events.extend(json.loads((path / 'events').read_text()))

    def event(self, text):
        self.events.appendleft(dict(time=int(time.time()), text=text))
        tmp = self.path / 'events.new'
        tmp.write_text(json.dumps(list(self.events)))
        tmp.replace(self.path / 'events')

    def request(self, method, path, ip, token, body, name=''):
        def error(code, msg):
            return code, {'error': msg}, None

        def session(active, new=None):
            return 200, dict(authenticated=active, setup=active and self.auth['setup'], username=USER), new

        if not isinstance(ip, str) or ipaddress.ip_address(ip) not in LAN:
            return error(403, 'Zugriff nur aus dem Heimnetz.')
        if not isinstance(body, dict) or any(type(v) is not str for v in body.values()):
            return error(400, 'Ungültige Eingabe.')
        now = time.monotonic()
        self.sessions = {key: pair for key, pair in self.sessions.items() if pair[1] > now}
        active = token in self.sessions and self.sessions[token][0] == ip
        if method == 'GET' and path == '/api/session':
            return session(active)
        login = method == 'POST' and path == '/api/login'
        if not login and not active:
            return error(401, 'Bitte melde dich an.')
        if method == 'POST' and path == '/api/logout':
            self.sessions.pop(token)
            return session(False, '')
        if self.auth['setup']:
            if ip != FIRST:
                return error(403, 'Ersteinrichtung nur vom freigegebenen Gerät möglich.')
            if not login and (method, path) != ('POST', '/api/password'):
                return error(403, 'Bitte zuerst das Erstpasswort ändern.')
        if method == 'GET':
            if path == '/api/status':
                return 200, dict(system.status(), events=list(self.events)), None
            if path == '/api/logs':
                return 200, dict(lines=system.logs(name)), None
        if method != 'POST' or path not in ('/api/login','/api/password','/api/action','/api/domain'):
            return error(404, 'Unbekannter Aufruf.')
        changes = path == '/api/password'
        password = body.get('current' if changes else 'password', '')
        recent = self.failures[ip] = [t for t in self.failures[ip] if now-t < 300]
        if len(recent) >= 5:
            return error(429, 'Zu viele Fehlversuche. Bitte fünf Minuten warten.')
        if (not 1 <= len(password) <= 128 or
                not hmac.compare_digest(self.auth['key'], derive(password, self.auth['salt'])) or
                (login and body.get('username') != USER)):
            recent.append(now)
            self.event('Zugangsdaten abgewiesen · '+ip)
            return error(401 if login else 403, 'Benutzername oder Passwort falsch.')
        self.failures[ip] = []
        if changes:
            new = body.get('password', '')
            if not 8 <= len(new.strip()) <= len(new) <= 128 or new == password:
                return error(400, 'Neues Passwort mit 8 bis 128 Zeichen wählen.')
            password_file(self.path, new)
            self.sessions.clear()
            self.auth = json.loads((self.path / 'credential').read_text())
            self.event('Passwort geändert · '+ip)
        if login or changes:
            self.sessions.pop(token, None)
            if len(self.sessions) >= 20:
                self.sessions.pop(next(iter(self.sessions)))
            key = secrets.token_urlsafe(36)
            self.sessions[key] = (ip, now + (600 if self.auth['setup'] else 28800))
            self.event('Anmeldung erfolgreich · '+ip)
            return session(True, key)
        try:
            if path == '/api/domain':
                result = system.domain(body.get('action'), body.get('domain',''), body.get('target',''))
            else:
                result = system.action(body.get('action'), body.get('name',''))
        except Exception:
            self.event('Verwaltungsauftrag fehlgeschlagen · '+ip)
            raise
        self.event(result+' · '+ip)
        return 200, dict(message=result), None


class Handler(socketserver.StreamRequestHandler):
    timeout = 8

    def handle(self):
        try:
            response = self.server.service.request(**json.loads(self.rfile.readline(16384)))
        except system.Invalid as exc:
            response = 400, dict(error=str(exc)), None
        except (ValueError, KeyError, TypeError, RecursionError):
            response = 400, dict(error='Ungültige Eingabe.'), None
        except Exception as exc:
            print('Fehler:', type(exc).__name__, file=sys.stderr)
            response = 503, dict(error='Auftrag fehlgeschlagen. Dienststatus prüfen.'), None
        self.wfile.write(json.dumps(response).encode()+b'\n')


if __name__ == '__main__':
    os.umask(0o077)
    if sys.argv[1:] == ['init']:
        if (STATE / 'credential').exists():
            sys.exit('Bereits eingerichtet.')
        if not sys.stdin.isatty():
            sys.exit('Interaktives Terminal erforderlich.')
        initial = getpass.getpass('Einmaliges Erstpasswort (8 bis 128 Zeichen): ')
        if not 8 <= len(initial.strip()) <= len(initial) <= 128:
            sys.exit('Ungültige Passwortlänge.')
        if initial != getpass.getpass('Erstpasswort wiederholen: '):
            sys.exit('Passwörter stimmen nicht überein.')
        STATE.mkdir(mode=0o700, exist_ok=True)
        password_file(STATE, initial, True)
        sys.exit()
    service = Service(STATE)
    sock = Path('/run/picontrol-agent/api.sock')
    sock.unlink(missing_ok=True)
    with socketserver.UnixStreamServer(str(sock), Handler) as server:
        server.service = service
        sock.chmod(0o660)
        signal.signal(signal.SIGUSR1, lambda *_: system.dirty.set())
        system.start()
        server.serve_forever()
