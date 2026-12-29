"""No network, provider authentication, paid rendering or real studio state."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import media
import production as flow
import signature
from test_production import Queue


class Automatic(TestCase):
    def replace(self,module,key,value):
        p=patch.object(module,key,value)
        p.start()
        self.addCleanup(p.stop)

    def setUp(self):
        work=TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root=Path(work.name)
        for key in ('RUNS','MEDIA','PROJECTS','EXPORTS'):
            d=self.root/key
            d.mkdir()
            self.replace(flow,key,d)
        self.replace(media,'MEDIA',flow.MEDIA)
        self.replace(flow.researcher,'DATA',self.root)
        self.replace(flow.researcher,'MEDIA',flow.MEDIA)
        self.replace(flow.researcher,'score_frames',lambda *a:{})
        self.replace(flow.researcher,'probe',lambda f:dict(streams=[dict(codec_type='video',width=720,height=1280)],format={'duration':9}))
        self.replace(flow.providers,'cached_take',lambda t:None)
        self.replace(flow,'probe',lambda f:dict(streams=[dict(codec_type='video',width=1080,height=1920),dict(codec_type='audio')],format={'duration':self.total}))
        self.replace(flow,'ff',lambda a:b'\x00\x01')
        self.external=[]
        def forbidden(*a,**kw):
            self.external.append(True)
            raise AssertionError('Unexpected call')
        for module,keys in [(flow.models,['agent_request','runcli','direct','ask']),
                            (flow.providers,['heygen','archive','stock','import_asset']),
                            (flow.local_speech,['make_takes'])]:
            for key in keys:self.replace(module,key,forbidden)
        self.library=[]
        self.queue=Queue()
        self.pipe=flow.Production(self.queue,self.render,lambda:self.library,forbidden)
        self.script='Vimal: Feeling lonely?\nNavnidhi: Give your child a hug.'
        self.project=flow.new_project(dict(script=self.script))
        for index,t in enumerate(self.project['turns']):
            t.update(kind='video',file=f'p{index}.mp4',duration=5.2,width=1920,height=1080)
            (flow.MEDIA/t['file']).touch()

    def tearDown(self):self.assertFalse(self.external)

    def render(self,d,key,update):
        self.result=d['p']
        self.total=sum(round(t['duration']*30/t['speed']) for t in self.result['turns'])/30
        return dict(id=key,quality='1080',duration=self.total)

    def seed(self):
        media.write(flow.file_for('previous',flow.PROJECTS),dict(self.project,id='previous'))

    def start(self,**opts):
        r=self.pipe.start(dict(script=self.script,**opts))
        self.queue.drain()
        return self.pipe.get(r['id'])

    def test_untagged_shared_words_use_exact_hosts_and_source_clock(self):
        self.seed()
        (flow.MEDIA/'child.mp4').touch()
        self.library.append(dict(kind='video',duration=9,title='Child hugging mother',source='Magnific',
                                 tags=['hug','child','comfort','embrace'],file='child.mp4',id='x',inPoint=8.95))
        self.script='Feeling  lonely? Give your\nchild a hug.'
        r=self.start(discover=False)
        self.assertEqual(r['status'],'done',r.get('issue'))
        self.assertEqual([t['file'] for t in self.result['turns']],['p0.mp4','p1.mp4'])
        self.assertEqual([t['speed'] for t in self.result['turns']],[1,1.3])
        self.assertTrue(all(h['provider']=='local' for h in r['route']))
        self.assertEqual(self.result['editStyle'],'signature')
        self.assertEqual(media.read(flow.file_for(r['id']))['decisions'],[])

    def test_script_change_prompts_for_only_the_new_line(self):
        self.seed()
        self.script=self.script.replace('hug','kiss')
        r=self.start()
        self.assertEqual((r['stage'],r['status']),('presenter','waiting'))
        self.assertIn('Navnidhi',r['approval']['title'])
        self.assertEqual(r['approval']['excerpt'],'Give your child a kiss.')
        with self.assertRaises(ValueError):
            self.pipe.decide(r['id'],{'action':'approve','token':r['approval']['token']})
        self.assertFalse(self.queue.jobs)
        self.pipe.decide(r['id'],dict(action='cancel'))

    def test_voiceonly_clone_requires_heygen_and_never_synthesizes(self):
        self.project['turns'][0]['voiceOnly']=True
        self.seed()
        r=self.start(project='previous')
        self.assertEqual(r['stage'],'presenter')
        self.assertIn('Vimal',r['approval']['title'])

    def test_each_approved_take_needs_a_new_decision(self):
        calls=[]
        def take(t,update):
            calls.append(t['speaker'])
            return dict(file='p0.mp4',kind='video',duration=5.2,width=1920,height=1080)
        self.replace(flow.providers,'heygen',take)
        r=self.start()
        action=dict(action='approve',token=r['approval']['token'],confirmed=True)
        self.pipe.decide(r['id'],action)
        self.queue.drain()
        r=self.pipe.get(r['id'])
        self.assertIn('Navnidhi',r['approval']['title'])
        with self.assertRaises(ValueError):self.pipe.decide(r['id'],action)
        self.assertEqual(calls,['Vimal'])

    def test_stock_only_after_approval_and_license_separate(self):
        self.project['turns'][1]['text']='Start with a simple family story. Read a book together each night before bed.'
        self.project['turns'][1]['duration']=12
        self.seed()
        self.script='Vimal: Feeling lonely?\nNavnidhi: '+self.project['turns'][1]['text']
        r=self.start()
        self.assertEqual((r['stage'],r['status']),('stock','waiting'),r)
        self.replace(flow.providers,'stock',lambda q:[dict(id='5',title=q,cost=1,source='Magnific')])
        self.pipe.decide(r['id'],dict(action='approve',confirmed=True,token=r['approval']['token']))
        self.queue.drain()
        r=self.pipe.get(r['id'])
        self.assertEqual(r['stage'],'license')
        self.pipe.decide(r['id'],dict(action='skip',token=r['approval']['token']))
        self.queue.drain()
        self.assertEqual(self.pipe.get(r['id'])['status'],'done')

    def test_editor_progress_file_with_concurrent_reader(self):
        f=self.root/'progress.json'
        media.write(f,{'percent':21})
        rename=Path.replace
        attempts=[]
        def blocked_once(tmp,target):
            attempts.append(tmp)
            if len(attempts)==1:raise PermissionError('sharing violation')
            return rename(tmp,target)
        with patch.object(Path,'replace',blocked_once),patch.object(media,'sleep'):
            media.write(f,{'percent':22})
        self.assertEqual(len(attempts),2)
        self.assertEqual(attempts[0],attempts[1])
        self.assertEqual(media.read(f),{'percent':22})
        with patch.object(Path,'replace',side_effect=PermissionError),patch.object(media,'sleep'):
            with self.assertRaises(PermissionError):media.write(f,{'percent':23})
        self.assertEqual(media.read(f),{'percent':22})
        self.assertFalse(list(self.root.glob('*.tmp')))

    def test_real_heygen_markers_and_saved_clock_recovery(self):
        marks=[dict(word=word,start=a,end=b) for word,a,b in (
              ('<start>',0,0),('Bachcha',0,.48),('ro',.56,.72),('raha',.8,1.04),
              ('hai.',1.12,1.28),('<end>',1.5,1.5))]
        t=dict(file='v.mp4',speaker='Vimal',text='Bachcha ro raha hai.',duration=1.5,
               width=1920,height=1080,words=marks)
        self.assertTrue(signature.clock(t))
        self.assertEqual([m['start'] for m in t['words']],[0,.56,.8,1.12])
        self.assertEqual(len(marks),6)
        t.update(words=[],estimatedWords=True)
        self.replace(flow.providers,'cached_take',lambda _:dict(file='v.mp4',words=marks))
        self.assertTrue(signature.prepare(dict(turns=[t]),flow.MEDIA))
        self.assertEqual([m['word'] for m in t['words']],t['text'].split())
        self.assertEqual(t['words'][2]['start'],.8)
        t.update(file='other.mp4',words=[],estimatedWords=True)
        self.assertFalse(signature.prepare(dict(turns=[t]),flow.MEDIA))

    def test_timing_reconciliation_and_cut_bounds(self):
        t=dict(text='Words are intact.',duration=5,speed=1.3,words=[dict(word='bad',start=2,end=1)])
        self.assertFalse(signature.clock(t))
        self.assertEqual([w['word'] for w in t['words']],t['text'].split())
        c=signature.cut(t,dict(at=1,duration=2.6),dict(id='a',kind='video',duration=3,inPoint=2.9))
        self.assertAlmostEqual(c['duration']/1.3,2)
        self.assertLessEqual(c['inPoint']+c['duration']/1.3,3)
