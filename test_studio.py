import unittest
from unittest.mock import patch
import server,models,providers,media
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
class Studio(unittest.TestCase):
    def setUp(self):
        self.client=server.app.test_client()
        self.headers={'Origin':server.ORIGIN,'X-Studio':'1'}
    def post(self,d,headers=None):
        return self.client.post('/api/jobs',json=d,headers=headers or self.headers,base_url=server.ORIGIN)
    def test_approval(self):
        for op in ['authorize','heygen','magnific','revise','research','import']:
            for source in ['Magnific','Generated']:
                self.assertEqual(self.post({'op':op,'item':{'source':source}}).status_code,400)
        self.assertEqual(self.post({'op':'export'},{'Origin':'https://example.com','X-Studio':'1'}).status_code,403)
    def test_private_files(self):
        for key in ['data/hosts.json','media/assembly-ready-edl.json','media/../account.txt','assets/../server.py']:
            self.assertEqual(self.client.get('/'+key,base_url=server.ORIGIN).status_code,404)
    def test_desktop_media_belongs_to_this_window_origin(self):
        with TemporaryDirectory() as tmp,patch.object(server,'MEDIA',Path(tmp)),patch.object(server,'EXPORTS',Path(tmp)):
            for name in ('media/clip.mp4','exports/0123456789abcdef.srt','media/voice-'+'b'*24+'.m4a'):
                (Path(tmp)/name.split('/')[-1]).write_bytes(b'local media')
                for headers in ({'Origin':'https://other.test'},{'Sec-Fetch-Site':'same-site'},{'Sec-Fetch-Site':'cross-site'}):
                    self.assertEqual(self.client.get('/'+name,base_url=server.ORIGIN,headers=headers).status_code,403)
                with self.client.get('/'+name,base_url=server.ORIGIN,headers={'Sec-Fetch-Site':'same-origin'}) as res:
                    self.assertEqual(res.data,b'local media')
                    self.assertIn('no-store',res.headers['Cache-Control'])
                    self.assertNotIn('Access-Control-Allow-Origin',res.headers)
                    self.assertEqual(res.headers['Cross-Origin-Resource-Policy'],'same-origin')
    def test_auth_modes(self):
        self.assertFalse(any(k in models.clean() for k in ('ANTHROPIC_API_KEY','OPENAI_API_KEY','CODEX_API_KEY')))
        with patch.object(models,'status',return_value='Sign in with your plan'),patch.object(models,'request') as api:
            for n in ('codex','claude'):
                with self.assertRaises(ValueError):models.ask(n,'no')
            api.assert_not_called()
    def test_plan(self):
        with patch.object(models,'ask',return_value='{"summary":"example","sources":[{"url":"https://example.org"},{"url":"javascript:bad"}],"shots":[{"turn":1,"at":2,"query":"father reading"}]}'):
            d=models.direct(dict(provider='codex',op='research',input=[]))
            self.assertEqual(len(d['sources']),1)
            self.assertEqual(len(d['shots']),1)
    def test_cached_failure(self):
        with TemporaryDirectory() as tmp,patch.object(providers,'JOBS',Path(tmp)),patch.object(providers,'DATA',Path(tmp)),patch.object(providers,'MEDIA',Path(tmp)),patch.object(providers.mcp,'refresh',return_value='test'):
            username='studio-test'
            (Path(tmp)/'account.txt').write_text(username, encoding='utf8')
            media.write(Path(tmp)/'hosts.json',{'V':dict(name='Vimal',look='test',voice='test',speed=1)})
            def fake(url,*args,**kwargs):
                if url.endswith('/me'):return dict(username=username,billing_type='subscription',subscription=dict(plan='pro'))
                raise TimeoutError()
            with patch.object(providers,'request',side_effect=fake) as req:
                t={'speaker':'Vimal','text':'Testing request safety'}
                with self.assertRaises(TimeoutError):providers.heygen(t,lambda msg:None)
                with self.assertRaisesRegex(ValueError,'unresolved'):providers.heygen(t,lambda msg:None)
                self.assertEqual(req.call_count,3)
    def test_existing_project(self):
        p=dict(id='shared',turns=[dict(speaker=n,speed=1,duration=4,cuts=[]) for n in ('Vimal','Navnidhi')])
        self.assertEqual(len(media.validate(p)['turns']),2)
        p['turns'][0]['file']='../account.txt'
        with self.assertRaises(ValueError):media.validate(p)
if __name__=='__main__':unittest.main()
