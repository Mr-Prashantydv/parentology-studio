"""Word-timed narration planning. All footage and model responses are fixtures."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from creative_lab import studio as creative, narration, beats
from director_lab import studio as director
from research_lab import studio as research
import media
import signature


def take(speaker, text, duration, starts=None, speed=1):
    tokens=text.split()
    if starts is None:starts=[duration*i/len(tokens) for i in range(len(tokens))]
    return dict(speaker=speaker,text=text,duration=duration*speed,speed=speed,cuts=[],voiceOnly=True,
                words=[dict(word=w,start=x*speed) for w,x in zip(tokens,starts,strict=True)])


class NarrationTest(TestCase):
    def plan(self, speed=1, motion=True, still=False):
        a=take('Vimal','Sabzi dekhte hi bachcha kehta hai, ‘Bas!’ Ab kya?',4.21,
               [0,.48,.96,1.16,1.48,1.76,1.92,3.20,3.52],speed)
        b=take('Navnidhi','Fridge kholo aur poocho, “Aaj kheera khaoge ya tamatar?” Phir saath milkar dho lo.',
               5.8,[0,.4,.88,1.12,1.52,2.4,2.8,3.2,3.36,4.2,4.48,4.84,5.2,5.44],speed)
        p=dict(id='demo',narrationOnly=True,editStyle='signature',turns=[a,b],motion=motion)
        r=dict(draft=p,allowDiscovery=True)
        r['brief']=director.direct(r,False)
        with TemporaryDirectory() as folder:
            root=Path(folder)
            assets=[]
            for i,title in enumerate(('Child explores fresh vegetables','Opening the refrigerator','Family playing together')):
                file=str(i)+('.jpg' if still and i==0 else '.mp4')
                (root/file).touch()
                assets.append(dict(id=str(i),file=file,title=title,duration=12,source='Magnific',inPoint=1.5))
            info=dict(streams=[dict(codec_type='video',width=720,height=1280)],format={'duration':12})
            with patch.object(research,'MEDIA',root),patch.object(research,'DATA',root), \
                 patch.object(research,'probe',return_value=info),patch.object(research,'score_frames',return_value={}):
                p['research']=research.research(r,assets,False)
        return r

    def test_footage_closer_then_two_drawings(self):
        for speed in (1,1.25):
            r=self.plan(speed)
            p=r['draft']
            a,b=p['turns']
            shots=creative.compile_edit(r,False)
            self.assertEqual([c['assetId'] for c in shots],['0','0','1'])
            for c in shots:
                t=p['turns'][c['i']]
                t['cuts'].append(signature.cut(t,c,dict(id=c['assetId'],duration=12)))
            self.assertEqual(director.validate_cut(r),3)
            media.validate(p)
            first,closer=a['cuts']
            self.assertEqual(first['at'],0)
            self.assertAlmostEqual(closer['at'],a['words'][6]['start'])
            self.assertAlmostEqual(closer['at']+closer['duration'],a['duration'])
            self.assertAlmostEqual(closer['inPoint']-first['inPoint'],58/30)
            self.assertGreater(closer['zoom'],first['zoom'])
            self.assertEqual(a['captionBreaks'],[1,4,7,8])
            self.assertEqual(a['graphics'][0]['kind'],'question')
            self.assertEqual(b['heroes'],[1,6,9,13])
            choice,wash=b['scenes']
            self.assertEqual(choice['items'],['cucumber','tomato'])
            self.assertEqual(wash['items'],choice['items'])
            self.assertAlmostEqual(b['cuts'][0]['duration'],choice['at'])
            self.assertEqual((choice['at'],choice['end']),(b['words'][4]['start'],b['words'][9]['start']))
            self.assertEqual((wash['at'],wash['end']),(choice['end'],b['duration']))
            self.assertFalse(b['graphics'])

    def test_model_receives_timing_and_cannot_lose_literal_opener(self):
        r=self.plan()
        answer={'turns':[dict(turn=i,beats=[dict(focus=1,assetId=None)]) for i in (1,2)]}
        with patch.object(creative,'ask_json',return_value=answer) as ask:
            shots=creative.compile_edit(r,True)
        self.assertEqual([s['assetId'] for s in shots],['0','0','1'])
        self.assertEqual(ask.call_count,1)
        inputs=ask.call_args.args[2]['takes']
        self.assertEqual(inputs[1]['wordStarts'][4],1.52)
        self.assertEqual([s['kind'] for s in inputs[1]['reservedScenes']],['vegetable_choice','wash_vegetables'])
        answer['turns'][0]['beats'][0]['assetId']='1'
        with patch.object(creative,'ask_json',return_value=answer),self.assertRaisesRegex(ValueError,'unverified'):
            creative.compile_edit(r,True)

    def test_no_punch_on_still_or_motion_off(self):
        for r in (self.plan(still=True),self.plan(motion=False)):
            self.assertEqual([c['assetId'] for c in creative.compile_edit(r,False)],['0','1'])

    def test_auto_hook_compresses_only_a_neutral_attribution(self):
        for auto in (False,True):
            r=self.plan()
            p=r['draft']
            original=p['turns'][0]['text']
            p['openingHook']=original
            r['autoHook']=auto
            creative.compile_edit(r,False)
            self.assertEqual(p['openingHook'],'Sabzi dekhte hi ‘Bas!’' if auto else original)
            self.assertEqual(p['turns'][0]['text'],original)
        for hook in ('At home my child never says, “No!”','At home my child says, “Not now!”'):
            self.assertEqual(narration.compact_hook(hook),hook)

    def test_object_carries_between_speakers_and_respects_new_subject(self):
        for text,expected in [('Apple or banana?',['apple','banana']),('गाजर या मटर।',['carrot','peas'])]:
            a=take('Vimal',text,2)
            a.pop('words')
            b=take('Navnidhi','Then rinse them together.',2)
            c=take('Vimal','Wash your hands.',1.5)
            narration.prepare([a,b,c],beats.anchors)
            self.assertEqual(a['scenes'][0]['items'],expected)
            self.assertEqual(b['scenes'][0]['items'],expected)
            self.assertEqual(c['scenes'],[])
        for text in ('Wash your hands.','Wash the dishes.','Play outside. Then wash it.','Carrots and peas.'):
            t=take('Vimal',text,3)
            self.assertFalse(narration.illustrations(t,beats.anchors(t),['peas'])[0])

    def test_existing_illustration_is_valid_but_new_automatic_overlap_is_not(self):
        r=self.plan()
        creative.compile_edit(r,False)
        p=r['draft']
        t=p['turns'][1]
        t['cuts']=[dict(at=2,duration=1)]
        media.validate(p)  # an editor may put a manual cutaway over an illustration
        with self.assertRaisesRegex(ValueError,'covers'):
            director.validate_cut(r)
        t['scenes'][0]['end']=t['scenes'][1]['at']+.1
        with self.assertRaisesRegex(ValueError,'timing'):
            media.validate(p)
