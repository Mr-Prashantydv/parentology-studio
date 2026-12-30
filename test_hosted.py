"""Exercise owner-only hosting with disposable credentials, offline and without production jobs."""
import http.client
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlsplit

import server
from owner_auth import Owner, COOKIE, FORM, IDLE, LIFETIME, LIMIT, COOLDOWN
from render_media import source_url

HOST = 'studio.example.test'
ORIGIN = 'https://' + HOST


class Hosted(TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        runs=patch.object(server.production,'RUNS',self.root/'runs')
        runs.start()
        self.addCleanup(runs.stop)
        for key in ('PROJECTS','MEDIA','EXPORTS','JOBS','DATA'):
            folder=self.root/key
            folder.mkdir()
            hook=patch.object(server, key, folder)
            hook.start()
            self.addCleanup(hook.stop)
        worker=patch.object(server.workers,'submit',side_effect=AssertionError('Production dispatch'))
        worker.start()
        self.addCleanup(worker.stop)
        self.password = secrets.token_urlsafe(30)
        self.owner=Owner(self.root/'private.db')
        self.owner.set_password(self.password)
        self.app=server.create_app(self.owner, HOST)
        self.app.testing=True
        self.client=self.app.test_client()

    def get(self,path,**kwargs):
        return self.client.get(path, base_url=ORIGIN, **kwargs)

    def post(self,path,csrf,body=None):
        return self.client.post(path, base_url=ORIGIN, json=body or {},
            headers={'Origin':ORIGIN,'X-Studio':'1','X-Studio-CSRF':csrf})

    def login(self,password=None, name='owner'):
        response=self.get('/signin')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers['Referrer-Policy'],'same-origin')
        token=self.client.get_cookie(FORM,domain=HOST)
        self.assertTrue(token.secure and token.http_only)
        return self.client.post('/signin',base_url=ORIGIN,headers={'Origin':ORIGIN},
            data=dict(username=name,password=password or self.password,csrf=token.value))

    def test_fails_closed_and_single_owner(self):
        self.assertNotIn(self.password.encode(), self.owner.path.read_bytes())
        with self.assertRaises(ValueError):self.owner.set_password('short',rotate=True)
        with self.assertRaises(ValueError):self.owner.set_password(self.password)
        with self.assertRaises(RuntimeError):server.create_app(Owner(self.root/'absent'), HOST)
        with self.assertRaises(ValueError):server.create_app(self.owner,'*')
        self.assertEqual(self.client.get('/signin',base_url='http://'+HOST).status_code,403)
        self.assertIn(self.client.get('/',base_url='https://wrong.test').status_code,(400,403))
        self.assertEqual(self.get('/').location,'/signin')
        for path in ('/api/state','/assets/app.js','/exports/0123456789abcdef.mp4','/media/V1.thumb.jpg',
                     '/api/providers','/api/models/claude','/api/models/codex','/api/exports',
                     '/api/video-hooks/0123456789abcdef','/api/video-hooks/0123456789abcdef/preview',
                     '/api/jobs/t','/api/productions/abc','/register','/data/owner.sqlite3'):
            self.assertEqual(self.get(path).status_code,401)
        self.assertEqual(self.get('/healthz').json,dict(status='ok'))

    def test_ssh_mode_is_exact_loopback_only(self):
        from owner_auth import TUNNEL,origin
        base=origin(TUNNEL)
        client=server.create_app(self.owner,TUNNEL).test_client()
        self.assertEqual(client.get('/api/state',base_url=base).status_code,401)
        for target in ('http://localhost:17952','http://parentology.localhost',
                       'https://'+TUNNEL,'http://parentology.localhost:9999'):
            self.assertIn(client.get('/signin',base_url=target).status_code,(400,403))
        self.assertEqual(client.get('/signin',base_url=base,
            environ_overrides={'REMOTE_ADDR':'192.0.2.1'}).status_code,403)
        self.assertEqual(client.get('/signin',base_url=base).status_code,200)
        token=client.get_cookie(FORM,domain='parentology.localhost')
        self.assertTrue(token.secure and token.http_only)
        form=dict(username='owner',password=self.password,csrf=token.value)
        self.assertEqual(client.post('/signin',data=form,base_url=base,
            headers={'Origin':'http://localhost:17952'}).status_code,403)
        self.assertEqual(client.post('/signin',data=form,base_url=base,
            headers={'Origin':base}).status_code,303)
        self.assertTrue(client.get('/api/state',base_url=base).json['hosted'])

    def test_https_with_optional_private_tunnel(self):
        from hosted import keep_private_tunnel
        from owner_auth import TUNNEL, origin
        base = origin(TUNNEL)
        self.assertIn(self.client.get('/signin',base_url=base).status_code,(400,403))
        keep_private_tunnel(self.app, self.owner)
        self.assertEqual(self.client.get('/api/state',base_url=base).status_code,401)
        self.assertEqual(self.client.get('/signin',base_url=base).status_code,200)
        self.assertIn(self.client.get('/signin',base_url=base,
            environ_overrides={'REMOTE_ADDR':'192.0.2.1'}).status_code,(400,403))
        self.assertIn(self.client.get('/signin',base_url=base,
            headers={'X-Forwarded-Proto':'https'}).status_code,(400,403))
        self.assertIn(self.client.get('/signin',base_url='https://'+TUNNEL).status_code,(400,403))
        self.assertEqual(self.client.get('/signin',base_url='http://'+HOST).status_code,403)
        self.assertEqual(self.client.post('/signin',base_url=base,headers={'Origin':ORIGIN}).status_code,403)
        self.assertEqual(self.login().status_code,303)
        self.assertEqual(self.get('/api/state').status_code,200)
        self.assertEqual(self.client.get('/api/state',base_url=base).status_code,401)

    def test_sign_in_expiry_and_sign_out(self):
        self.assertEqual(self.login('wrong').status_code,401)
        self.assertEqual(self.login(name='other').status_code,401)
        self.assertEqual(self.login().status_code,303)
        cookie=self.client.get_cookie(COOKIE,domain=HOST)
        self.assertTrue(cookie.http_only and cookie.secure and cookie.same_site=='Strict')
        state=self.get('/api/state')
        self.assertTrue(state.json['hosted'])
        self.assertIn('no-store',state.headers['Cache-Control'])
        self.assertIn('frame-ancestors',state.headers['Content-Security-Policy'])
        self.assertEqual(self.post('/api/signout',state.json['csrf']).status_code,200)
        self.assertIsNone(self.owner.session(cookie.value))
        self.assertEqual(self.get('/api/state').status_code,401)
        self.login()
        with patch('owner_auth.time.time',return_value=time.time()+IDLE+1):
            self.assertEqual(self.get('/api/state').status_code,401)

    def test_absolute_expiry_and_rotation(self):
        token,_=self.owner.login('owner',self.password)
        start=time.time()
        for offset in range(1800,LIFETIME,1800):
            with patch('owner_auth.time.time',return_value=start+offset):
                self.assertTrue(self.owner.session(token))
        with patch('owner_auth.time.time',return_value=start+LIFETIME+1):
            self.assertIsNone(self.owner.session(token))
        self.login()
        self.owner.set_password(secrets.token_urlsafe(25),rotate=True)
        self.assertEqual(self.get('/api/state').status_code,401)
        self.assertEqual(self.login().status_code,401)

    def test_session_csrf_and_provider_confirmation(self):
        self.assertEqual(self.client.post('/signin',base_url=ORIGIN,headers={'Origin':ORIGIN}).status_code,403)
        self.assertEqual(self.login().status_code,303)
        csrf=self.get('/api/state').json['csrf']
        self.assertEqual(self.post('/api/signout','bad').status_code,403)
        self.assertEqual(self.post('/api/productions','bad',{'script':'Demo'}).status_code,403)
        self.assertEqual(self.post('/api/video-hooks','bad',{}).status_code,403)
        self.assertEqual(self.post('/api/video-hooks/0123456789abcdef/clip','bad',{}).status_code,403)
        self.assertEqual(self.post('/api/productions/abc/decision','bad',{'action':'approve'}).status_code,403)
        self.assertEqual(self.client.post('/api/save',base_url=ORIGIN,json={},
            headers={'Origin':'https://wrong.test','X-Studio':'1','X-Studio-CSRF':csrf}).status_code,403)
        self.assertEqual(self.post('/api/jobs',csrf,{'op':'research','provider':'codex'}).status_code,400)
        for name in ('anthropic','openai'):
            self.assertEqual(self.post('/api/jobs',csrf,dict(op='revise',provider=name,confirmed=True)).status_code,400)
            self.assertEqual(self.post('/api/productions',csrf,dict(script='Vimal: Hi',provider=name)).status_code,400)
        self.assertEqual(self.post('/api/jobs',csrf,dict(op='import',item={'source':'Generated'},confirmed=True)).status_code,400)
        self.assertEqual(self.post('/api/jobs',csrf,{'op':'authorize','confirmed':True}).status_code,400)
        p=dict(id='test',title='Test',turns=[dict(text='Hello',speaker='Vimal',speed=1,duration=4,cuts=[])])
        self.assertEqual(self.post('/api/save',csrf,p).status_code,200)
        self.assertEqual(self.get('/api/state').json['projects'],[p])
        (server.MEDIA/'test.jpg').write_bytes(b'img')
        with self.get('/media/test.jpg') as response:
            self.assertEqual(response.data,b'img')
            self.assertNotIn('Access-Control-Allow-Origin',response.headers)
        self.assertEqual(self.get('/data/owner.sqlite3').status_code,404)

    def test_revoke_only_other_sessions(self):
        self.assertEqual(self.get('/api/sessions').status_code,401)
        self.login()
        csrf=self.get('/api/state').json['csrf']
        self.assertEqual(self.get('/api/sessions').json,dict(others=0))
        with patch('owner_auth.time.time',return_value=time.time()-IDLE-5):
            expired,_=self.owner.login('owner',self.password)
        other,_=self.owner.login('owner',self.password)
        self.assertEqual(self.get('/api/sessions').json,dict(others=1))
        self.assertIsNone(self.owner.session(expired))
        path='/api/sessions/revoke-others'
        self.assertEqual(self.post(path,'wrong',dict(confirmed=True)).status_code,403)
        self.assertEqual(self.post(path,csrf).status_code,400)
        self.assertEqual(self.post(path,csrf,dict(confirmed=1)).status_code,400)
        self.assertIsNotNone(self.owner.session(other))
        self.assertEqual(self.post(path,csrf,dict(confirmed=True)).json,dict(revoked=1))
        self.assertIsNone(self.owner.session(other))
        self.assertEqual(self.get('/api/state').json['csrf'],csrf)
        self.assertEqual(self.post(path,csrf,dict(confirmed=True)).json,dict(revoked=0))
        self.assertIsNone(self.owner.other_sessions(other,revoke=True))
        self.assertEqual(self.get('/api/sessions').json,dict(others=0))

    def test_storage_requires_owner_and_explicit_confirmation(self):
        server.production.RUNS.mkdir()
        key='a'*16
        url='/api/exports/'+key+'/delete'
        body=dict(project='fixture',confirmed=True)
        self.assertEqual(self.post(url,'',body).status_code,401)
        self.login()
        csrf=self.get('/api/state').json['csrf']
        video=server.EXPORTS/(key+'.mp4')
        video.write_bytes(b'video')
        project=dict(id='fixture',title='Temporary',exports=[dict(id=key,url='/exports/'+video.name)],
                     turns=[dict(text='Saved',speaker='Vimal',duration=1,speed=1,cuts=[])])
        server.write(server.PROJECTS/'fixture.json',project)
        with patch('model_catalog.Path.home',return_value=self.root):
            self.assertEqual(self.get('/api/models/codex').json['source'],'fallback')
            self.assertEqual(self.get('/api/models/not-a-plan').status_code,400)
        self.assertEqual(self.get('/api/exports').json['bytes'],5)
        self.assertEqual(self.post(url,'',body).status_code,403)
        self.assertEqual(self.post(url,csrf,dict(project='fixture')).status_code,400)
        self.assertTrue(video.is_file())
        self.assertEqual(self.post(url,csrf,body).json,dict(deleted=key,freed=5))
        self.assertFalse(video.exists())
        self.assertEqual(self.post('/api/save',csrf,project).status_code,200)
        self.assertEqual(server.read(server.PROJECTS/'fixture.json')['exports'],[])

    def test_private_recordings_and_exports(self):
        paths=['/media/voice-'+'a'*24+'.m4a']+['/exports/'+'b'*16+ext for ext in ('.mp4','.srt','.csv')]
        for route in paths:
            folder=server.MEDIA if route.startswith('/media/') else server.EXPORTS
            (folder/route.split('/')[-1]).write_bytes(b'private')
            self.assertEqual(self.get(route).status_code,401)
        self.login()
        for route in paths:
            with self.get(route,headers={'Range':'bytes=0-2'}) as result:
                self.assertEqual(result.status_code,206)
                self.assertEqual(result.data,b'pri')
                self.assertIn('no-store',result.headers['Cache-Control'])
                self.assertEqual(result.headers['Cross-Origin-Resource-Policy'],'same-origin')
                self.assertNotIn('Access-Control-Allow-Origin',result.headers)

    def test_throttle_survives_restart(self):
        for _ in range(LIMIT):
            self.assertEqual(self.login('wrong').status_code,401)
        self.client=server.create_app(Owner(self.owner.path),HOST).test_client()
        self.assertEqual(self.login().status_code,429)
        with patch('owner_auth.time.time',return_value=time.time()+COOLDOWN+2):
            self.assertEqual(self.login().status_code,303)

    def test_render_access_is_per_job(self):
        (self.root/'take.mp4').write_bytes(b'fake-video')
        (self.root/'unrelated.mp4').write_bytes(b'private')
        with source_url({'turns':[dict(file='take.mp4',cuts=[])]},self.root) as base:
            parsed=urlsplit(base)
            for name,expected in ((parsed.path+'take.mp4',206), (parsed.path+'unrelated.mp4',404), ('/take.mp4',404)):
                client=http.client.HTTPConnection('127.0.0.1',parsed.port,timeout=4)
                try:
                    client.request('GET',name,headers={'Range':'bytes=0-2'})
                    response=client.getresponse()
                    self.assertEqual(response.status,expected)
                    if expected==206:self.assertEqual(response.read(),b'fak')
                finally:
                    client.close()
