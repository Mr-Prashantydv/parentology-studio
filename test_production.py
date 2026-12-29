"""Offline regression coverage of the actual handoffs, decisions and durable state."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from unittest import TestCase
from unittest.mock import patch
import media
import production as flow

class Queue:
    def __init__(self):self.jobs=[]
    def submit(self,fn,*args):self.jobs.append((fn,args))
    def drain(self):
        for _ in range(50):
            if not self.jobs:return
            fn,args=self.jobs.pop(0)
            fn(*args)
        raise AssertionError('Production loop')

class ProductionTest(TestCase):
    def replace(self,obj,name,value):
        temp=patch.object(obj,name,value)
        temp.start()
        self.addCleanup(temp.stop)

    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        for name in ('RUNS','MEDIA','PROJECTS','EXPORTS'):
            folder=self.root/name
            folder.mkdir()
            self.replace(flow,name,folder)
        self.replace(media,'MEDIA',flow.MEDIA)
        self.replace(flow.researcher,'MEDIA',flow.MEDIA)
        self.replace(flow.researcher,'DATA',self.root)
        self.replace(flow.researcher,'score_frames',lambda *args:{})
        self.replace(flow.researcher,'probe',lambda path:dict(streams=[dict(codec_type='video',width=720,height=1280)],format={'duration':6}))
        self.replace(flow,'probe',lambda path:dict(streams=[dict(codec_type='video',width=1080,height=1920),dict(codec_type='audio')],format={'duration':4}))
        self.replace(flow,'ff',lambda args:b'\x00\x10')
        self.replace(flow.local_speech,'make_takes',self.takes)
        self.replace(flow.models,'agent_request',self.agent)
        def forbidden(*args,**kw):
            self.unauthorized=True
            raise AssertionError('No external service is allowed')
        self.unauthorized=False
        for module,names in [(flow.providers,('stock','import_asset','archive','heygen')),(flow.models,('runcli','ask','direct'))]:
            for name in names:self.replace(module,name,forbidden)
        self.pool=Queue()
        self.library=[dict(id='abc',file='clip.mp4',kind='video',title='Dinner',duration=6)]
        (flow.MEDIA/'clip.mp4').touch()
        self.agent_calls=[]
        self.p=flow.Production(self.pool,self.render,lambda:self.library,forbidden)
        self.data=dict(title='Fresh episode',script='Vimal: Dinner already?\nNavnidhi: Help make dinner.',voice='local',mode='assisted',provider='codex')

    def tearDown(self):self.assertFalse(self.unauthorized)

    def agent(self,r,prompt,web):
        self.agent_calls.append((r['stage'],web))
        return json.dumps(dict(brief='Dinner together',summary='An anecdote',turns=[
            dict(turn=i,query='dinner',assetId='abc',graphic='spark',focus=1) for i in (1,2)],
            sources=[dict(url='https://example.test/s',title='Example',finding='Discussion')]))

    def takes(self,turns,*args):
        result=[]
        for t in turns:
            f=flow.uid()+'.mp4'
            (flow.MEDIA/f).touch()
            result.append(dict(file=f,voiceOnly=True,duration=2,kind='video',words=[]))
        return result

    def render(self,d,key,update):
        self.rendered=d['p']
        update('Rendering · 75%')
        return dict(id=key,url='/exports/'+key+'.mp4',duration=4)

    def start(self,**options):
        r=self.p.start({**self.data,**options})
        self.key=r['id']
        return r

    def state(self):
        self.pool.drain()
        return self.p.get(self.key)

    def approve(self,r):
        return self.p.decide(self.key,dict(action='approve',confirmed=True,token=r['approval']['token']))

    def test_narration_uses_separate_line_approvals_without_avatars(self):
        self.replace(media,'DATA',self.root)
        self.replace(media,'JOBS',self.root)
        media.write(self.root/'hosts.json',{n[0]:dict(name=n,voice=n,speed=1) for n in flow.HOSTS})
        self.library=[]
        self.start(voice='narration',mode='automatic',discover=False,webResearch=False)
        def fake_voice(t, update):
            self.assertTrue(t['voiceOnly'])
            self.assertNotIn('studioLook',t)
            name='voice-'+('a' if t['speaker']=='Vimal' else 'b')*24+'.m4a'
            (flow.MEDIA/name).touch()
            return dict(file=name,kind='audio',duration=2,voiceOnly=True)
        with patch.object(flow.voiceover,'generate',side_effect=fake_voice) as speak:
            for i,name in enumerate(flow.HOSTS):
                r=self.state()
                self.assertEqual((r['stage'],r['status']),('presenter','waiting'),r.get('issue'))
                self.assertEqual(speak.call_count,i)
                self.assertIn(name,r['approval']['title'])
                self.assertEqual(r['approval']['action'],'Approve voice')
                self.assertFalse(r['approval'].get('upload'))
                with self.assertRaises(ValueError):
                    self.p.decide(self.key,dict(action='approve',confirmed=True,token='bad'))
                self.approve(r)
                with self.assertRaises(ValueError):self.approve(r)
            r=self.state()
            self.assertEqual(r['status'],'done',r.get('issue'))
            self.assertEqual(speak.call_count,2)
            self.assertEqual(r['counts']['shots'],0)
            self.assertTrue(self.rendered['narrationOnly'])
            self.assertTrue(all(t['kind']=='audio' and t['graphics'] for t in self.rendered['turns']))
            self.assertEqual(self.agent_calls,[])
            self.rendered['turns'][0]['file']='clip.mp4'
            with self.assertRaises(ValueError):media.validate(self.rendered)

    def test_narration_rejects_avatar_and_comparison_options(self):
        for options in [dict(studioLook='daylight'),dict(performance={'expression':'auto'}),
                        dict(recordingsOnly=True),dict(compareOpenings=True)]:
            with self.assertRaises(ValueError):
                self.start(voice='narration',mode='automatic',**options)
        self.assertFalse(self.p.all())

    def test_full_handoff_single_use_approvals(self):
        r=self.start()
        self.assertFalse(self.pool.jobs)
        self.assertNotIn('draft',r)
        for stage in flow.AGENTS:
            self.assertEqual((r['status'],r['stage']),('waiting',stage))
            with self.assertRaises(ValueError):self.p.decide(self.key,dict(action='approve',token=r['approval']['token']))
            self.approve(r)
            with self.assertRaises(ValueError):self.approve(r)
            previous=r
            r=self.state()
            with self.assertRaises(ValueError):self.approve(previous)
        self.assertEqual(self.agent_calls,[('director',False),('research',True),('creative',False)])
        self.assertEqual(r['status'],'done',r.get('issue'))
        self.assertEqual([a['stage'] for a in r['route']],[*flow.AGENTS,'editor'])
        self.assertEqual(r['counts'],dict(turns=2,graphics=2,shots=2,sources=1))
        p=media.read(flow.file_for(r['project'],flow.PROJECTS))
        self.assertEqual(p['exports'][0]['id'],r['version'])
        self.assertEqual(p['storyboard']['run'],self.key)
        self.assertEqual(p['storyboard']['route'],r['route'])
        self.assertEqual([t['text'] for t in p['turns']],['Dinner already?','Help make dinner.'])
        self.assertTrue(all(t['cuts'][0]['file']=='clip.mp4' and t['graphics'][0]['kind']=='spark' for t in self.rendered['turns']))

    def test_offline_empty_library_and_version_isolation(self):
        self.library.clear()
        self.start(mode='offline')
        r=self.state()
        self.assertEqual(r['status'],'done',r.get('issue'))
        self.assertEqual(r['counts']['shots'],0)
        self.assertEqual(r['counts']['graphics'],2)
        first=flow.file_for(r['project'],flow.PROJECTS)
        old=first.read_bytes()
        self.start(mode='offline',project=r['project'])
        clone=self.state()
        self.assertEqual(clone['status'],'done',clone.get('issue'))
        self.assertNotEqual(r['project'],clone['project'])
        self.assertEqual(old,first.read_bytes())
        self.assertFalse(self.agent_calls)

    def test_failure_requires_explicit_fallback(self):
        def fail(*args):
            self.agent_calls.append('failed')
            raise ValueError('No result')
        self.replace(flow.models,'agent_request',fail)
        self.approve(self.start())
        self.assertEqual(self.state()['status'],'failed')
        self.p.decide(self.key,dict(action='local'))
        r=self.state()
        self.assertEqual((r['stage'],r['status']),('research','waiting'))
        self.assertEqual(r['route'][0]['provider'],'local')
        self.p.decide(self.key,dict(action='cancel'))
        self.assertEqual(self.state()['status'],'cancelled')
        self.assertEqual(self.agent_calls,['failed'])

    def test_recovery_never_resubmits(self):
        r=self.start()
        self.approve(r)
        self.pool.jobs.clear()
        self.p.live.clear()
        self.p.recover()
        self.assertEqual(self.state()['status'],'failed')
        resumed=self.p.decide(self.key,dict(action='resume'))
        self.assertEqual(resumed['status'],'waiting')
        self.assertNotEqual(resumed['approval']['token'],r['approval']['token'])
        self.assertFalse(self.agent_calls)

    def test_unknown_clip_rejected_and_local_only_resume(self):
        self.approve(self.start())
        self.approve(self.state())
        self.replace(flow.models,'agent_request',lambda *args:json.dumps({'turns':[{'turn':i,'assetId':'untrusted'} for i in (1,2)]}))
        self.approve(self.state())
        err=self.state()
        self.assertEqual(err['status'],'failed')
        self.assertIn('unverified',err['issue'])
        self.p.decide(self.key,dict(action='local'))
        self.assertEqual(self.state()['status'],'done')

    def test_declining_one_agent_does_not_approve_the_next(self):
        r=self.start(voice='presenter')
        for step in flow.AGENTS[:2]:
            self.assertEqual(r['stage'],step)
            self.p.decide(self.key,dict(action='skip',token=r['approval']['token']))
            r=self.state()
        self.assertEqual((r['stage'],r['status']),('presenter','waiting'))
        self.assertFalse(self.agent_calls)
        self.assertIn('HeyGen',r['approval']['title'])

    def test_bad_inputs_before_any_work(self):
        for item in [dict(mode='offline',voice='presenter'),dict(mode='offline',discover=True),dict(discover='false'),
                     dict(script='Random: Hello'),dict(script='Vimal: '),dict(model='--flag'),dict(provider='unknown')]:
            with self.assertRaises(ValueError):self.start(**item)
        self.assertEqual(self.p.all(),[])
        self.assertEqual(list(flow.PROJECTS.iterdir()),[])

    def test_silent_output_not_listed_as_success(self):
        self.replace(flow,'ff',lambda args:b'\0'*10)
        self.start(mode='offline')
        r=self.state()
        self.assertEqual((r['stage'],r['status']),('check','failed'))
        self.assertIn('silent',r['issue'])
        self.assertFalse(media.read(flow.file_for(r['project'],flow.PROJECTS))['exports'])

    def test_switch_shows_the_new_cost_before_dispatch(self):
        def malformed(*args):
            self.agent_calls.append('malformed')
            return 'wrong'
        self.replace(flow.models,'agent_request',malformed)
        self.approve(self.start())
        self.assertEqual(self.state()['status'],'failed')
        for key in ('anthropic','openai'):
            with self.assertRaises(ValueError):
                self.p.decide(self.key,dict(action='switch',provider=key))
        r=self.p.decide(self.key,dict(action='switch',provider='claude'))
        self.assertEqual(r['status'],'waiting')
        self.assertIn('Claude Code',r['approval']['title'])
        self.assertIn('signed-in plan',r['approval']['billing'])
        self.assertEqual(self.agent_calls,['malformed'])
        self.assertFalse(self.pool.jobs)

    def test_old_approvals_cannot_trigger_retired_routes(self):
        for field,name in [('provider','anthropic'),('provider','openai'),('stage','generate')]:
            r=self.start()
            path=flow.file_for(self.key)
            media.write(path,{**media.read(path),field:name})
            with self.assertRaises(ValueError):self.approve(r)
            self.assertFalse(self.pool.jobs)
            self.assertEqual(self.p.decide(self.key,dict(action='cancel'))['status'],'cancelled')

    def test_links_and_directions_are_not_narrated(self):
        p=flow.new_project(dict(script='Sir: Want to help?\nhttps://example.test/demo\nNavneeti: Of course!\n[hook normal speed, body 1.2x speed]'))
        self.assertEqual([(v['speaker'],v['text'],v['speed']) for v in p['turns']],
                         [('Vimal','Want to help?',1),('Navnidhi','Of course!',1.2)])
        self.assertEqual(len(p['directions']),1)

    def test_script_drift_blocked_before_edit(self):
        self.start(mode='offline')
        self.state()
        r=media.read(flow.file_for(self.key))
        r['draft']['turns'][0]['text']='A later change'
        with self.assertRaisesRegex(ValueError,'changed'):flow.director.validate_cut(r)

    def test_visual_search_has_separate_permission(self):
        self.library.clear()
        calls=[]
        self.replace(flow.providers,'archive',lambda query:calls.append(query) or [])
        r=self.start(discover=True)
        for stage in flow.AGENTS:
            self.p.decide(self.key,dict(action='skip',token=r['approval']['token']))
            r=self.state()
        self.assertEqual((r['stage'],r['status']),('stock','waiting'))
        self.assertEqual(len(calls),1)
        self.assertIn('Magnific',r['approval']['title'])
        self.p.decide(self.key,dict(action='skip',token=r['approval']['token']))
        self.assertEqual(self.state()['status'],'done')
        self.assertEqual(len(calls),1)
        self.assertFalse(self.agent_calls)

    def test_claim_flags_survive_the_storyboard(self):
        self.start(mode='offline',script='Vimal: Every child wants to help.\nNavnidhi: Is that true?')
        self.state()
        self.assertEqual(self.rendered['storyboard']['flags'][0]['turn'],1)
        self.assertEqual(self.rendered['research']['flags'],self.rendered['storyboard']['flags'])
