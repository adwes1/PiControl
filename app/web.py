"""HTTP endpoint on a systemd Unix socket. No host administration privileges."""
import json
import re
import socket
import socketserver
from http.server import BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from settings import HOST

COOKIE = '__Host-picontrol'
WEB = Path(__file__).resolve().parents[1] / 'web'
AGENT = '/run/picontrol-agent/api.sock'
TYPES = {'html': 'text/html; charset=utf-8', 'css': 'text/css', 'js': 'text/javascript',
         'png': 'image/png', 'svg': 'image/svg+xml', 'woff2': 'font/woff2'}


class HTTP(BaseHTTPRequestHandler):
    server_version = 'PiControl'
    sys_version = ''
    timeout = 15

    def log_message(self, *args):
        pass

    def reply(self, status, data, mime='application/json', token=None):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'")
        if token is not None:
            self.send_header('Set-Cookie', f'{COOKIE}={token}; Path=/; Max-Age={28800 if token else 0}; Secure; HttpOnly; SameSite=Strict')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data)

    def serve(self):
        if self.headers.get('Host') not in (HOST, HOST+':443'):
            return self.reply(403, {'error': 'Ungültiger Host.'})
        url = urlsplit(self.path)
        if self.command in ('GET', 'HEAD') and not url.path.startswith('/api/'):
            asset = url.path[1:] or 'index.html'
            mime = TYPES.get(asset.split('.')[-1])
            if mime and re.fullmatch(r'[\w-]+\.[\w]+', asset) and (WEB / asset).is_file():
                return self.reply(200, (WEB / asset).read_bytes(), mime)
            return self.reply(404, {'error': 'Datei fehlt.'})
        body = {}
        if self.command == 'POST':
            if (self.headers.get('Origin') != 'https://' + HOST
                    or self.headers.get('X-PiControl') != '1'
                    or self.headers.get_content_type() != 'application/json'):
                return self.reply(403, {'error': 'Anfrage abgelehnt. Seite neu laden.'})
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 4096:
                return self.reply(413, {'error': 'Ungültige Anfragegröße.'})
            body = json.loads(self.rfile.read(length))
        cookie = SimpleCookie(self.headers.get('Cookie', '')).get(COOKIE)
        request = dict(path=url.path, method=self.command, ip=self.headers.get('X-PiControl-IP'),
                       token=cookie.value if cookie else '', body=body,
                       name=parse_qs(url.query).get('name', [''])[0])
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(45)
            sock.connect(AGENT)
            sock.sendall(json.dumps(request).encode() + b'\n')
            with sock.makefile('rb') as f:
                status, result, token = json.loads(f.readline(2000000))
        self.reply(status, result, token=token)

    def do_GET(self):
        try:
            self.serve()
        except (ValueError, RecursionError, UnicodeError):
            self.reply(400, {'error': 'Ungültige Anfrage.'})
        except OSError:
            self.reply(503, {'error': 'Pi-Dienst vorübergehend nicht verfügbar.'})

    do_HEAD = do_POST = do_GET


if __name__ == '__main__':
    with socketserver.ThreadingUnixStreamServer('', HTTP, bind_and_activate=False) as server:
        server.socket.close()
        server.socket = socket.socket(fileno=3)
        server.serve_forever()
