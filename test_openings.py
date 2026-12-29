"""Offline opening, timing, stock and export integrity regressions."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import openers, production, reel_checks, signature, stock_previews


class Openings(TestCase):
    def setUp(self):
        self.p = dict(turns=[dict(speaker='Vimal',speed=1,duration=4,cuts=[
            dict(kind='video',file='local.mp4',title='Upset toddler',at=1.1,duration=2,inPoint=4.46)])])

    def test_earlier_child_moment_does_not_change_source_clock(self):
        original=deepcopy(self.p)
        b=openers.alternate(self.p)
        shot=b['turns'][0]['cuts'][0]
        self.assertEqual(self.p,original)
        self.assertEqual(shot['at'],0)
        self.assertAlmostEqual(shot['inPoint'],3.36)
        self.assertAlmostEqual(shot['duration'],3.1)
        self.assertAlmostEqual(shot['duration']+shot['inPoint'],6.46)

    def test_no_unrelated_or_out_of_bounds_lead_in(self):
        for wrong in (dict(inPoint=.1),dict(title='Office desk'),dict(at=1.8),dict(kind='image')):
            p=deepcopy(self.p)
            p['turns'][0]['cuts'][0].update(wrong)
            with self.assertRaises(ValueError):
                openers.alternate(p)

    def test_comparison_requires_local_takes_before_saving_or_queuing(self):
        with TemporaryDirectory() as root,patch.object(production,'PROJECTS',Path(root)), \
             patch.object(production.providers,'cached_take',return_value=None):
            pipe=production.Production(None,None,None,None)
            with self.assertRaisesRegex(ValueError,'saved presenter recordings'):
                pipe.start(dict(compareOpenings=True,script='Vimal: Tears already?',discover=True))
            self.assertFalse(list(Path(root).iterdir()))

    def test_original_pace_for_reassurance_unless_directed(self):
        script="Vimal: What can I say?\nNavnidhi: Kaho, ‘Main yahin hoon.’"
        for extra,expected in [('',1),('\n(body speed 1.25x)',1.25)]:
            self.assertEqual(signature.parse(script+extra,'auto',[])['turns'][1]['speed'],expected)

    def test_verification_rejects_different_body_subtitles_and_sound(self):
        with TemporaryDirectory() as d:
            a,b=Path(d)/'a.mp4',Path(d)/'b.mp4'
            for f in (a,b): f.with_suffix('.srt').write_bytes(b'Hello')
            one=dict(audio=['sound'],video=['host']*33+['shared'])
            two=dict(audio=['sound'],video=['child']*33+['shared'])
            with patch.object(reel_checks,'_packets',side_effect=[one,two]):
                reel_checks.verify_pair(a,b)
            for variant in (one,dict(two,audio=[]),dict(two,video=['child']*34)):
                with patch.object(reel_checks,'_packets',side_effect=[one,variant]),self.assertRaises(ValueError):
                    reel_checks.verify_pair(a,b)
            b.with_suffix('.srt').write_bytes(b'Changed')
            with patch.object(reel_checks,'_packets',side_effect=[one,two]),self.assertRaises(ValueError):
                reel_checks.verify_pair(a,b)

    def test_no_preview_requests_outside_provider_previews(self):
        with patch.object(stock_previews,'build_opener') as fetch:
            self.assertIsNone(stock_previews.select('child',[
                dict(preview=url) for url in ('https://localhost/','http://videocdn.cdnpk.net/x',
                'https://videocdn.cdnpk.net.example.org/y','file:///secret')]))
            fetch.assert_not_called()
