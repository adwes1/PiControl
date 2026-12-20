"""Run with python3 -B tests/check.py. Never call host actions, even on a production Pi."""
import os
from pathlib import Path
import secrets
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
os.environ['PICONTROL_CONFIG'] = str(Path(__file__).resolve().parents[1]/'deploy/site.example.toml')
import agent
import routes
import system
import pi_smoke


class Security(unittest.TestCase):
    def test_isolated_http(self):
        with patch.object(system, 'start'), patch.object(system, 'snapshot', {'history': []}), \
                patch.object(system, 'status', return_value={'history': []}), \
                patch.object(system, 'logs', return_value=[]):
            pi_smoke.test()

    @patch('system.command')
    @patch('system.prop', return_value='inactive')
    @patch('system.has_ssd', return_value=True)
    def test_allowed_operations(self, mounted, state, run):
        for operation, name in [('restart','unknown'),('stop','caddy'),('shell',''),('remove','')]:
            with self.assertRaises(routes.Invalid):
                system.action(operation,name)
        run.assert_not_called()
        for name in system.CONTAINERS:
            system.action('restart',name)
            run.assert_called_with('systemd-run','--collect','--on-active=3s','/usr/bin/docker','restart',name)
        for op in ('reboot','poweroff'):
            system.action(op,'')
            run.assert_called_with('systemd-run','--collect','--on-active=5s','/usr/bin/systemctl',op)
        system.action('check-updates','')
        run.assert_called_with('systemctl','start','--no-block','picontrol-update.service')
        system.action('backup','')
        run.assert_called_with('systemctl','start','--no-block',system.SERVICE)
        run.reset_mock()
        mounted.return_value = False
        with self.assertRaises(routes.Invalid):
            system.action('backup','')
        state.return_value = 'activating'
        with self.assertRaises(routes.Invalid):
            system.action('reboot','')
        run.assert_not_called()

    def test_setup_and_session_rotation(self):
        with tempfile.TemporaryDirectory() as t, patch('system.action') as action:
            p = Path(t)
            first = secrets.token_urlsafe(24)
            agent.password_file(p, first, True)
            svc = agent.Service(p)
            identity = dict(username=agent.USER,password=first)
            def post(path, body, token='', ip=agent.FIRST):
                return svc.request('POST','/api/'+path,ip,token,body)
            self.assertEqual(post('login',identity,ip='192.0.2.21')[0],403)
            self.assertEqual(post('login',identity,ip='198.51.100.1')[0],403)
            code, info, token = post('login',identity)
            self.assertEqual(code,200)
            self.assertTrue(info['setup'])
            self.assertEqual(svc.request('GET','/api/status',agent.FIRST,token,{})[0],403)
            self.assertEqual(post('action',dict(action='reboot',password=first),token)[0],403)
            pwd = secrets.token_urlsafe(6)  # 8 characters
            self.assertEqual(len(pwd),8)
            self.assertEqual(post('password',dict(current=first,password=pwd[:-1]),token)[0],400)
            code, result, new = post('password',dict(current=first,password=pwd),token)
            self.assertFalse(result['setup'])
            self.assertNotEqual(token,new)
            self.assertEqual(post('logout',{},token)[0],401)
            self.assertEqual(post('login',identity)[0],401)
            self.assertEqual(post('action',dict(action='reboot',password=first),new)[0],403)
            action.assert_not_called()
            self.assertEqual(post('logout',{},new)[0],200)
            self.assertEqual(post('logout',{},new)[0],401)
            svc = agent.Service(p)
            self.assertEqual(post('login',dict(username=agent.USER,password=pwd),ip='192.0.2.21')[0],200)
            for _ in range(5):
                self.assertEqual(post('login',identity)[0],401)
            self.assertEqual(post('login',identity)[0],429)
            self.assertNotIn(pwd,(p/'credential').read_text())
            with self.assertRaises(FileExistsError):
                agent.password_file(p,first,True)

    def test_routes(self):
        with patch.object(routes,'protected',return_value={}):
            good = 'http://192.0.2.30:12000'
            for host in ['control','filter','health','foo.bar','-x','foo+bar','a\nb','*','x-','']:
                with self.assertRaises(routes.Invalid):
                    routes.validate(host+'.home.arpa',good)
            for bad in ['http://192.0.2.40:8080',good+'/','https://outside:443',good+'\n}',good+'0','http://192.0.2.10:443',good+'@foo']:
                with self.assertRaises(routes.Invalid):
                    routes.validate('test.home.arpa',bad)
            with tempfile.TemporaryDirectory() as tmp, patch.object(routes,'EXTRA',Path(tmp)/'test.caddy'), \
                 patch.object(routes,'reload') as reload, patch.object(routes,'adguard') as ag, patch.object(routes.os,'chown'), patch.object(routes.grp,'getgrnam'):
                routes.write_routes({})
                ag.side_effect = [[],OSError('dns'),[]]
                with self.assertRaises(OSError):
                    routes.domain('add','test.home.arpa',good)
                self.assertEqual(reload.call_count,2)
                self.assertEqual(routes.custom(),{})
                rule = dict(domain='test.home.arpa',answer=routes.PI,enabled=True)
                ag.side_effect = [[],None,[rule],[rule],None,[]]
                routes.domain('add',rule['domain'],good)
                self.assertEqual(routes.custom(),{rule['domain']:good})
                routes.domain('remove',rule['domain'],'')
                self.assertEqual(routes.custom(),{})


if __name__ == '__main__':
    unittest.main(verbosity=2)
