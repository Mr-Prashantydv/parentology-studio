"""Only local fixtures and mocks. No provider or model sessions."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import hashlib
import os
import providers as p


class Performances(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ('DATA','MEDIA','JOBS'):
            self.replace(p,name,self.root)
        self.host = dict(name='Vimal',voice='test',look='look',speed=1,motion='Quiet.')
        self.line = dict(speaker='Vimal',text='Kya bolun?',speed=1)
        self.config = self.root/'hosts.json'
        p.write(self.config,{'V':self.host})
        self.replace(p,'describe',lambda f,_:dict(file=f.name,width=1080,height=1920,duration=2))
        for target,name in ((p,'request'),(p,'tool'),(p.mcp,'refresh'),(p,'download'),(p,'ff')):
            self.replace(target,name,self.forbidden)

    def replace(self,target,name,value):
        shim = patch.object(target,name,value)
        shim.start()
        self.addCleanup(shim.stop)

    def forbidden(self,*args,**kwargs):
        raise AssertionError('External call attempted')

    def test_auto_direction_and_performance_identity(self):
        q = dict(self.line, performance=dict(expression='auto'))
        reply = dict(q,text='Main yahin hoon. Ek hug chahiye?')
        self.assertEqual(p.performance(q)['expression'],'curious')
        self.assertEqual(p.performance(reply)['expression'],'reassuring')
        self.assertIn('Reassuring',p.performance_label(reply))
        with self.assertRaises(ValueError):
            p.performance(dict(q,performance=dict(aspectRatio='square')))
        text = q['text']
        keys = {p.take_key(dict(self.host,**opts),text) for opts in (
            {},dict(look='new'),dict(voice='new'),dict(motion='different'),dict(speed=1.1))}
        keys.add(p.take_key(self.host,text,p.performance(q)))
        keys.add(p.take_key(self.host,text,dict(aspectRatio='9:16')))
        with patch.object(p,'AVATAR','different'):
            keys.add(p.take_key(self.host,text))
        with patch.object(p,'SPEECH',dict(engine='different')):
            keys.add(p.take_key(self.host,text))
        self.assertEqual(len(keys),9)

    def test_legacy_receipt_and_host_change(self):
        orig='V'+self.line['text']+self.host['look']+self.host['voice']
        legacy=hashlib.sha256(orig.encode()).hexdigest()[:24]
        (self.root/(legacy+'.mp4')).touch()
        receipt=self.root/(legacy+'.receipt')
        p.write(receipt,dict(complete=True,words=[]))
        self.assertEqual(p.cached_take(self.line)['file'],legacy+'.mp4')
        self.assertIsNone(p.cached_take(dict(self.line,performance=dict(expression='auto'))))
        old=dict(self.line,file=legacy+'.mp4')
        t=dict(self.line,speed=1.3)
        p.reuse_takes([t],[dict(turns=[old])],self.root)
        self.assertEqual((t['file'],t['speed']),(legacy+'.mp4',1.3))
        p.write(self.config,{'V':dict(self.host,motion='New gaze')})
        os.utime(receipt,(1,1))
        self.assertIsNone(p.cached_take(self.line))
        newer=dict(self.line)
        p.reuse_takes([newer],[dict(turns=[old])],self.root)
        self.assertNotIn('file',newer)

    def test_default_upload_and_directed_turns_do_not_cross(self):
        (self.root/'old.mp4').touch()
        (self.root/'new.mp4').touch()
        old=dict(self.line,file='old.mp4')
        t=dict(old)
        opts=dict(expression='auto',aspectRatio='9:16')
        p.apply_performance([t],opts)
        self.assertNotIn('file',t)
        p.reuse_takes([t],[dict(turns=[old])],self.root)
        self.assertNotIn('file',t)
        directed=dict(t,file='new.mp4',takeKey=p.take_key(self.host,t['text'],opts))
        plain=dict(self.line)
        p.reuse_takes([t,plain],[dict(turns=[old,directed])],self.root)
        self.assertEqual((t['file'],plain['file']),('new.mp4','old.mp4'))
        p.write(self.config,dict(V=dict(self.host,speed=1.1)))
        newer=dict(self.line,performance=opts)
        p.reuse_takes([newer],[dict(turns=[directed])],self.root)
        self.assertNotIn('file',newer)

    def test_mocked_portrait_uses_plan_then_reuses_exactly_once(self):
        calls=[]
        (self.root/'account.txt').write_text('test')
        def request(url,*args,**kwargs):
            if url.endswith('/me'):
                return dict(username='test',billing_type='subscription',subscription=dict(plan='pro'))
            if url.endswith('/speech'):
                return dict(audio_url='fixture')
            self.assertEqual(url,'upload')
        def tool(provider,name,**args):
            if name=='create_asset_upload':
                return dict(upload_url='upload',asset_id='test')
            if name=='complete_asset_upload':
                return {}
            if name=='create_video_from_studio':
                calls.append(args)
                return dict(video_id='fake')
            self.assertEqual(name,'get_video')
            return dict(status='completed',video_url='local')
        t=dict(self.line,performance=dict(expression='auto',aspectRatio='9:16'))
        with patch.object(p.mcp,'refresh',return_value='mock'),patch.object(p,'request',request), \
                patch.object(p,'download',return_value=b'fixture'),patch.object(p,'tool',tool), \
                patch.object(p,'ff',lambda args:args[-1].touch()):
            first=p.heygen(t,lambda s:None)
        self.assertEqual(first,p.heygen(t,lambda s:None))
        self.assertEqual(first,p.cached_take(t))
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0]['aspectRatio'],'9:16')
        self.assertIn('curiosity',calls[0]['scenes'][0]['input']['motion_prompt'])
        self.assertIsNone(p.cached_take(self.line))
        with patch.object(p,'describe',return_value=dict(width=1920,height=1080)):
            with self.assertRaisesRegex(ValueError,'framing'):
                p.cached_take(t)

    def test_directed_recut_waits_for_per_turn_approval(self):
        import media
        import production as flow
        from test_production import Queue
        for field in ('RUNS','PROJECTS'):
            path=self.root/field
            path.mkdir()
            self.replace(flow,field,path)
        for module in (flow,media,flow.researcher):
            self.replace(module,'MEDIA',self.root)
        self.replace(flow.researcher,'DATA',self.root)
        self.replace(flow.researcher,'score_frames',lambda *args:{})
        self.replace(flow.models,'agent_request',self.forbidden)
        self.replace(p,'heygen',self.forbidden)
        queue=Queue()
        pipeline=flow.Production(queue,self.forbidden,lambda:[],self.forbidden)
        original=flow.new_project(dict(script='Vimal: Kya bolun?'))
        original['turns'][0]['file']='host.mp4'
        (self.root/'host.mp4').touch()
        p.write(flow.file_for(original['id'],flow.PROJECTS),original)
        recut=dict(project=original['id'],performance=dict(expression='auto',aspectRatio='9:16'))
        with self.assertRaisesRegex(ValueError,'Opening comparisons'):
            pipeline.start(dict(recut,compareOpenings=True))
        run=pipeline.start(recut)
        queue.drain()
        state=pipeline.get(run['id'])
        self.assertEqual((state['status'],state['stage']),('waiting','presenter'))
        self.assertIn('Curious · 9:16',state['approval']['detail'])
        self.assertFalse(queue.jobs)
