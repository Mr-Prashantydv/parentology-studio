"""Offline regression tests for script-only signature planning. No providers."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from director_lab import studio as director
from research_lab import studio as research
from creative_lab import studio as creative


class SignatureTest(TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        for name,value in [
            ('MEDIA',self.root),('DATA',self.root),
            ('probe',lambda _:dict(streams=[dict(codec_type='video',width=720,height=1280)],format={'duration':6})),
            ('score_frames',lambda *_:{}),
        ]:
            mocked=patch.object(research,name,value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def prepare(self, text, titles, seconds=12, discovery=False, speed=1, web=None):
        assets=[]
        for number,title in enumerate(titles):
            file=f'test{number}.mp4'
            (self.root/file).touch()
            assets.append(dict(id=str(number),file=file,title=title,duration=6,source='Magnific'))
        t=dict(text=text,speaker='Vimal',duration=seconds*speed,speed=speed,cuts=[])
        t['words']=[dict(word=w,start=seconds*speed*j/len(text.split())) for j,w in enumerate(text.split())]
        p=dict(editStyle='signature',turns=[t])
        r=dict(draft=p,allowDiscovery=discovery)
        r['brief']=director.direct(r,False)
        with patch.object(research,'ask_json',return_value=web) as call:
            p['research']=research.research(r,assets,web is not None)
            self.assertEqual(call.call_count,int(web is not None))
        return r

    def apply(self,r):
        shots=creative.compile_edit(r,False)
        t=r['draft']['turns'][0]
        t['cuts']=shots
        self.assertEqual(director.validate_cut(r),len(shots))
        self.assertTrue(all(a['end']<=b['at'] for a,b in zip(t['graphics'],t['graphics'][1:])))
        self.assertEqual(r['draft']['research']['flags'],r['draft']['storyboard']['flags'])
        return shots,t

    def test_action_matching_real_time_rate_and_hook(self):
        text=('What happens when we finish our dinner at home? After that we take turns and '
              'read a lovely story to the little ones. Then we give everyone a warm hug before bed.')
        r=self.prepare(text,['Reading a book','Mother giving child a hug','Cooking dinner','Random playground'],16,True,1.3)
        cuts,t=self.apply(r)
        self.assertEqual([s['assetId'] for s in cuts],['2','0','1'])
        self.assertTrue(all(s['rate']==1 for s in cuts))
        self.assertGreaterEqual(cuts[0]['at']/t['speed'],1)
        self.assertGreater(len(t['graphics']),3)
        self.assertIn('book',[g['kind'] for g in t['graphics']])
        self.assertEqual(t['text'],text)

    def test_drawings_do_not_cross_a_short_closeup(self):
        marks=[dict(at=0,end=1.65,kind='kite'),dict(at=3.05,end=4.05,kind='question')]
        cuts=[dict(at=1.1,duration=2.18,assetId='saved')]
        creative.beats.keep_marks_on_presenter(marks,cuts)
        self.assertEqual(marks[0]['end'],1.1)
        self.assertAlmostEqual(marks[1]['at'],3.28)
        self.assertEqual(marks[1]['end'],4.05)

    def test_crying_phrase_is_an_action_in_hindi_and_hinglish(self):
        for text in ('Beti ro rahi hai. Ab main kya karun?', 'बेटा रो रहा है। मैं क्या करूँ?'):
            r=self.prepare(text,['Child crying with tears','Father and child playing'],4)
            cuts,_=self.apply(r)
            self.assertEqual([c['assetId'] for c in cuts],['0'])
        r=self.prepare('Bring some RO water and roti.', ['Child crying with tears'],4)
        self.assertFalse(self.apply(r)[0])

    def test_hinglish_absence_avoids_smiling_clip(self):
        r=self.prepare('Woh har din mere saath time kyun nahi bitana chahta?',[
            'Father and child play together','Lonely worried child holding teddy'],6)
        cuts,t=self.apply(r)
        self.assertEqual([s['assetId'] for s in cuts],['1'])
        self.assertIn('clock',[g['kind'] for g in t['graphics']])

    def test_sparse_library_no_forced_footage_or_generic_discovery(self):
        r=self.prepare('What if we take a moment to pause and reflect on our day?', ['Random family'],discovery=True)
        cuts,t=self.apply(r)
        self.assertFalse(cuts)
        self.assertGreater(len(t['graphics']),1)

    def test_stock_gap_suggestions_deduplicate_and_respect_opt_out(self):
        text='Some of us read just before a break, then we read once again later this afternoon.'
        offline,_=self.apply(self.prepare(text,[],discovery=False))
        self.assertFalse(offline)
        proposals,_=self.apply(self.prepare(text,[],discovery=True))
        self.assertEqual(len(proposals),1)
        self.assertIsNone(proposals[0]['assetId'])
        self.assertIn('book',proposals[0]['query'])

    def test_live_model_cannot_redirect_a_verified_beat(self):
        r=self.prepare('Here is a child doing origami at the table.',['Folding paper','Dinner'],8,
                       web={'turns':[dict(turn=1,beats=[dict(focus=6,assetId='0',query='folding paper')])]})
        with patch.object(creative,'ask_json',return_value={'turns':[dict(turn=1,beats=[dict(focus=6,assetId='1')])]}) as call:
            with self.assertRaisesRegex(ValueError,'unverified'):
                creative.compile_edit(r,True)
            self.assertEqual(call.call_count,1)
        cuts,_=self.apply(r)
        self.assertEqual(cuts[0]['assetId'],'0')

    def test_short_turns_and_missing_word_timing(self):
        r=self.prepare('Bachche ke liye pyaar zaroori hai.', ['Hugging mother'],1.2)
        r['draft']['turns'][0].pop('words')
        cuts,t=self.apply(r)
        self.assertFalse(cuts)
        self.assertEqual(len(t['graphics']),1)


class VisionCacheTest(TestCase):
    def test_identical_queries_only_and_reject_partial_or_corrupt(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            models=root/'runtime/vision/models'
            models.mkdir(parents=True)
            for name in ('text_model_quantized.onnx','vision_model_quantized.onnx','tokenizer.json'):
                (models/name).touch()
            clip=root/'clip.mp4'
            clip.touch()
            library=[dict(id='abc',file=clip.name,duration=3)]
            with patch.multiple(research,DATA=root,MEDIA=root,ROOT=root), patch.object(research.subprocess,'run') as run:
                run.return_value.stdout=b'{"abc":[0.234]}'
                for _ in range(2):
                    self.assertEqual(research.score_frames(library,['private query']),{'abc':[.234]})
                self.assertEqual(run.call_count,1)
                cache=next((root/'vision-cache').glob('*.json'))
                self.assertNotIn('private query',cache.read_text())
                cache.write_text('{"abc":[]}')
                research.score_frames(library,['private query'])
                research.score_frames(library,['different query'])
                clip.write_bytes(b'new footage')
                research.score_frames(library,['different query'])
                (models/'tokenizer.json').write_text('changed')
                research.score_frames(library,['different query'])
                self.assertEqual(run.call_count,5)
                run.return_value.stdout=b'{}'
                for _ in range(2):
                    research.score_frames(library,['missing result'])
                self.assertEqual(run.call_count,7)
