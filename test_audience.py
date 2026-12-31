"""Local editorial tests. No network or credentials are required."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from creative_lab import audience, reviewer
from director_lab.studio import validate_cut, identity


def episode(text, duration=14, speed=1, **extra):
    t = dict(text=text,speaker='Vimal',duration=duration*speed,speed=speed,
             graphics=[],cuts=[],words=[dict(start=j*duration*speed/len(text.split()))
                                       for j in range(len(text.split()))])
    p = dict(turns=[t],motion=True,editStyle='signature',**extra)
    digest = identity(p)
    p.update(research=dict(flags=[],script=digest),storyboard=dict(script=digest))
    return dict(draft=p,brief=dict(script=digest),warnings=[]),t


def clip(scene):
    return dict(file='animation.mp4',kind='video',width=1080,height=1920,duration=scene['frames']/30)


class StoryTest(TestCase):
    def test_word_clock_and_safe_return(self):
        r,t=episode('Pick one for school. Blue shirt or red shirt? They both say "No, neither."',8,1.3)
        before=deepcopy(t)
        audience.plan(r,[{}])
        card,=r['direction']['cards']
        self.assertEqual(card['scene']['kind'],'pair')
        self.assertFalse(card['scene']['redFirst'])
        self.assertEqual(card['scene']['text'],'No, neither.')
        self.assertEqual(card['scene']['ticks'],[audience.frame(t,t['words'][k]['start']) for k in (4,7)])
        self.assertEqual(t,before)
        with patch.object(reviewer.hyperframes,'render',side_effect=clip):
            self.assertEqual(reviewer.prepare(r,[],lambda msg: None),[])
        self.assertEqual(validate_cut(r),1)
        self.assertEqual(reviewer.inspect(r)['cards'],1)
        self.assertEqual(t['cuts'][0]['duration'],card['last']*1.3/30)

    def test_hook_and_narration_have_priority(self):
        for options in [dict(videoHook=dict(mode='cover',frames=80)),
                        dict(videoHook=dict(mode='intro',frames=70)),dict(openingHook='A favourite?')]:
            r,t=episode('Pick one now, red shirt or blue shirt?',6,**options)
            audience.plan(r,[{}])
            self.assertEqual(r['direction']['cards'],[])
        r,t=episode('Carrot or peas?',4,narrationOnly=True)
        t['scenes']=[dict(at=0,end=4)]
        audience.plan(r,[{}])
        self.assertEqual(r['direction']['cards'],[])

    def test_comparison_preserves_the_existing_cut(self):
        r,t=episode('Tea or coffee?',4)
        r['compareOpenings']=True
        t['cuts']=[dict(title='Toddler crying',planned=True,at=1.1,duration=2)]
        before=deepcopy(t)
        audience.plan(r,[{}])
        reviewer.inspect(r)
        self.assertEqual(t,before)
        self.assertNotIn('direction',r)

    def test_novel_topic_and_coverage(self):
        r,t=episode('Morning walk ya bedtime story?',4)
        audience.plan(r,[{}])
        card,=r['direction']['cards']
        self.assertEqual(card['scene']['choices'],['Morning walk','bedtime story'])
        with patch.object(reviewer.hyperframes,'render',side_effect=clip):
            kept=reviewer.prepare(r,[dict(i=0,at=0,duration=3,query='unneeded stock')],lambda msg:None)
        self.assertFalse(kept)
        self.assertEqual(validate_cut(r),1)

    def test_provider_free_fallback(self):
        r,t=episode('Coffee or chai?',4)
        audience.plan(r,[{}])
        saved=[dict(i=0,at=0,duration=2)]
        with patch.object(reviewer.hyperframes,'render',side_effect=OSError()) as call:
            self.assertEqual(reviewer.prepare(r,saved,lambda msg:None),saved)
        self.assertEqual(call.call_count,1)
        self.assertFalse(t['cuts'])
        self.assertTrue(r['warnings'])

    def test_clip_preserved_for_manual_edits_and_talking_about_tears(self):
        for text,planned,expected in [('Kids say no every day.',True,0),
                                      ('A child is crying here.',True,1),
                                      ('I would like another turn.',False,1)]:
            r,t=episode(text,4)
            t['cuts']=[dict(at=1,duration=2,title='A child cries',planned=planned)]
            reviewer.inspect(r)
            self.assertEqual(len(t['cuts']),expected)

    def test_cover_flash_and_claim_warning(self):
        r,t=episode('A brief line',8,videoHook=dict(mode='cover',frames=150))
        r['draft']['research']['flags']=[dict(turn=1,reason='Verify')]
        t['cuts']=[dict(at=4.2,duration=1.08,planned=True)]
        report=reviewer.inspect(r)
        self.assertFalse(t['cuts'])
        self.assertIn('flash',report['changes'][0])
        self.assertTrue(report['checks'])
        self.assertTrue(r['draft']['research']['flags'])

    def test_live_choice_can_only_select_original_words(self):
        r,t=episode('A louder voice can never fix every problem in a relationship.',9)
        for mark in [{'first':-1,'last':5},{'first':'2','last':4},{'first':5,'last':4000},'oops']:
            audience.plan(r,[dict(spotlight=mark)])
            self.assertFalse(r['direction']['cards'])
        audience.plan(r,[dict(spotlight=dict(first=5,last=8,html='<a>'))])
        card,=r['direction']['cards']
        self.assertEqual(card['scene']['text'],'never fix every problem')

    def test_long_hold_review_does_not_invent_footage(self):
        r,t=episode('Sometimes we can wait before choosing. The easiest path is "no." And then we pause.',18)
        audience.plan(r,[{}])
        reviewer.suggest(r,[])
        card,=r['direction']['cards']
        self.assertEqual(card['scene']['kind'],'path')
        self.assertLess(card['scene']['ticks'][0],card['scene']['frames'])
        self.assertEqual(card['scene']['text'],'No.')
        r,t=episode('This is a calm long statement with no obvious visual cue.',15)
        audience.plan(r,[{}])
        reviewer.suggest(r,[])
        self.assertFalse(r['direction']['cards'])
        self.assertEqual(reviewer.inspect(r)['longestHold'],15)

    def test_animated_scene_respects_neighboring_trim(self):
        r,t=episode('Would you prefer a red shirt or blue shirt? I like both of them.',8)
        audience.plan(r,[{}])
        card,=r['direction']['cards']
        end=card['last']/30
        with patch.object(reviewer.hyperframes,'render',side_effect=clip):
            kept=reviewer.prepare(r,[dict(i=0,at=end-1,duration=2.5,rate=1.5,inPoint=.6)],lambda msg:None)
        self.assertAlmostEqual(kept[0]['at'],end)
        self.assertAlmostEqual(kept[0]['inPoint'],2.1)
        self.assertAlmostEqual(kept[0]['duration'],1.5)
