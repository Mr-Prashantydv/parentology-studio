"""Offline regression tests for the portrait-first selector and saved Reels trial."""
from unittest import TestCase, skipUnless
from unittest.mock import patch
from . import discovery as d, reel_search as reels
from .verify_visuals import Metadata
from .reel_report import rows, DIR
import json


class PortraitTests(TestCase):
    def test_exact_decoded_ratio_and_source_resolution(self):
        for pair in [(720,1280),(1080,1920),(2160,3840)]:
            self.assertTrue(reels.exact_vertical(*pair))
        for pair in [(0,0),(1920,1080),(720,1080),(1080,1350),(720,1279),(640,640)]:
            self.assertFalse(reels.exact_vertical(*pair))
        self.assertFalse(reels.full_hd([(720,1280),(1920,1080)]))
        self.assertTrue(reels.full_hd([(720,1080),(1080,1920)]))

    def test_format_evidence(self):
        md=Metadata(d.MIX+'one-123/')
        md.feed('<span>1080x1920</span><span class="video-item__download-resolution">720x1080</span>')
        self.assertEqual(md.info['formats'],[[720,1080]])
        md.feed('<span class="video-item__download-resolution">1080 × 1920</span>')
        self.assertTrue(reels.full_hd(md.info['formats']))

    def test_queries_and_sensitive_cue(self):
        for kind,url in reels.queries(d.INTENTS):
            self.assertEqual(kind,'broll')
            self.assertTrue(url.startswith(d.MIX+'discover/') and url.endswith('?orientation=vertical'))
        self.assertFalse(reels.relevance('mother and child playing a puzzle','question'))
        self.assertFalse(reels.relevance('mother and daughter seated comfortably','care'))
        self.assertGreater(reels.relevance('hand holding a puzzle cube','question'),0)
        self.assertFalse(reels.relevance('woman watching television','time'))

    def test_stop_on_rate_limit(self):
        choices=[dict(kind='broll',url=d.MIX+f'clock-{i}/',found_on='clock',target='time',
                      origin='Portrait search',reel=True) for i in range(3)]
        with patch.object(reels,'recent_search',return_value=None), \
             patch('pathlib.Path.write_text'), \
             patch.object(reels,'listing',return_value=({'status':200},[])), \
             patch.object(reels,'choose',return_value=choices), \
             patch.object(reels.time,'sleep'), \
             patch.object(reels,'inspect_portrait',return_value={'status':429,'hold':'limited'}) as inspect:
            result=reels.search({'time':{}})
            inspect.assert_called_once()
            self.assertEqual(len(result['items']),3)
            self.assertTrue(all('hold' in row for row in result['items']))

    def test_bad_format_never_promoted(self):
        broken={'reel': True,'check':dict(width=960,height=1280,played=True)}
        with self.assertRaises(ValueError):rows({'items':[broken]})

    def test_mixed_run_prefers_portrait_and_respects_rate_limit(self):
        url=d.MIX+'watch-101/'
        portrait=dict(kind='broll',url=url,origin='Portrait search',target='time',
                      preview='https://assets.mixkit.co/a',reel=True)
        metadata=dict(items=[portrait],searches=[dict(status=429)],catalogue_keys=[d.normalize(url)])
        seeds=[dict(url=url,kind='broll'),dict(url=d.MIX+'clock-102/',kind='broll')]
        beats=[dict(beat=1,start=0,end=1,dialogue='time')]
        with patch.object(d,'seed_data',return_value=(beats,seeds,[('time',0)])), \
             patch.object(reels,'search',return_value=metadata), \
             patch.object(d,'listing',side_effect=AssertionError('Unexpected live listing')), \
             patch.object(d,'inspect',side_effect=AssertionError('Unexpected live request')), \
             patch.object(d,'save') as persist:
            d.discover()
            items=persist.call_args.args[1]['items']
            self.assertEqual(len(items),2)
            self.assertTrue(items[0]['reel'])
            self.assertEqual(items[1]['status'],429)


@skipUnless((DIR/'results.json').exists(),'Local portrait trial required')
class PortraitEvidence(TestCase):
    def test_saved_results(self):
        result=json.loads(d.load(DIR/'results.json'))
        clips,picks=rows(result)
        self.assertEqual(result['beats'],d.seed_data()[0])
        self.assertEqual(len(clips),result['shortlisted'])
        self.assertEqual(len(picks),len({a['match'] for a in clips}))
        self.assertEqual(len(clips),len({a['url'] for a in clips}))
        for a in clips:
            self.assertEqual(a['status'],200)
            if a['publisher']=='Mixkit':
                self.assertTrue(a['found_on'].endswith('orientation=vertical'))
            self.assertIn(a['publisher'],['Mixkit','Wikimedia Commons','Parentology archive'])
            self.assertEqual(len(set(a['sample_times'])),5)
            self.assertIn(a['strongest_sample'],a['sample_times'])
            self.assertGreater(a['check']['decoded'],2)
            self.assertEqual(a['cue'],result['intents'][a['match']]['cue'])
            self.assertTrue(a['margin']>=.012)
            self.assertGreaterEqual(a['change'],.45)

