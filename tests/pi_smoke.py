"""Isolated test on the Pi. Local sockets only, disposable login, real read-only telemetry."""
import http.client
import json
from pathlib import Path
import secrets
import socket
import socketserver
import sys
import tempfile
import threading
import time
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import agent
import system
import web


def start(server):
    threading.Thread(target=server.serve_forever,daemon=True).start()


def test():
    with tempfile.TemporaryDirectory() as t, patch('system.action') as action, patch('system.domain') as domain:
        path = Path(t)
        web.AGENT = t+'/api.sock'
        first = secrets.token_urlsafe(24)
        agent.password_file(path,first,True)
        with socketserver.UnixStreamServer(web.AGENT, agent.Handler) as backend, \
                socketserver.ThreadingUnixStreamServer(t+'/test.sock',web.HTTP) as frontend:
            backend.service = agent.Service(path)
            start(backend)
            start(frontend)
            system.start()
            cookie = ''
            def call(key, status=200, data=None):
                nonlocal cookie
                conn = http.client.HTTPConnection(web.HOST)
                conn.sock = socket.socket(socket.AF_UNIX)
                conn.sock.settimeout(20)
                conn.sock.connect(t+'/test.sock')
                headers = {'X-PiControl-IP':agent.FIRST,'Origin':'https://'+web.HOST,
                           'Content-Type':'application/json','Cookie':cookie,'X-PiControl':'1'}
                conn.request('GET' if data is None else 'POST','/api/'+key,json.dumps(data) if data is not None else None,headers)
                res = conn.getresponse()
                if res.getheader('Set-Cookie'):
                    cookie = res.getheader('Set-Cookie').split(';')[0]
                value = json.load(res)
                assert res.status == status,(key,res.status)
                return value
            identity = dict(username=agent.USER,password=first)
            assert call('login',data=identity)['setup']
            call('status',403)
            pwd = secrets.token_urlsafe(6)
            assert len(pwd) == 8
            call('password',400,dict(current=first,password=pwd[:-1]))
            assert not call('password',data=dict(current=first,password=pwd))['setup']
            for _ in range(90):
                if system.snapshot:
                    break
                time.sleep(1)
            status = call('status')
            for name in ('system','backup',*system.CONTAINERS):
                assert isinstance(call('logs?name='+name)['lines'],list)
            assert not call('logout',data={})['authenticated']
            call('login',401,identity)
            assert call('login',data=dict(username=agent.USER,password=pwd))['authenticated']
            call('logout',data={})
            action.assert_not_called()
            domain.assert_not_called()
            print('Isolated web and API test passed.')
            assert 'history' in status
            backend.shutdown()
            frontend.shutdown()


if __name__ == '__main__':
    test()
