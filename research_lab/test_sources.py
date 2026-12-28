"""Offline checks for free video sources, coverage and local-only failover."""
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from . import free_sources as sources, local_vision as vision
from . import auto_report, automate
from .reel_report import rows, top_picks
from .reel_search import care_evidence


class SourceTests(TestCase):
    def test_close_ties_can_show_both_parents(self):
        mother=dict(title='Mother playing',publisher='Mixkit',match='play',margin=.0325)
        father=dict(mother,title='Father coloring',margin=.0321)
        care=dict(mother,title='Mother comforting her child',match='care')
        groups={'play':[mother,father],'care':[care]}
        self.assertIn(father,top_picks(groups))
        father['margin']=.016
        self.assertIn(mother,top_picks(groups))

    def test_archive_confined_to_library(self):
        self.assertTrue(sources.local_asset('../media/test.mp4'))
        for url in ('../media/../x.mp4','../media/a/b.mp4','file:///x.mp4','../media/test.jpg'):
            self.assertFalse(sources.local_asset(url))

    def test_care_requires_parent_and_action(self):
        self.assertTrue(care_evidence('Mother with children asleep on her lap'))
        self.assertFalse(care_evidence('Sleeping infant'))
        self.assertFalse(care_evidence('A mother at home'))

    def test_missing_adapter_and_repeated_lead(self):
        lead=dict(url='https://www.pexels.com/video/father-carrying-a-baby-1/',
                  publisher=sources.PEXELS,target='care',reel=True)
        data=dict(intents={'care':{}},items=[],searches=[],catalogue_size=0)
        with patch.object(sources,'archive',autospec=True,side_effect=FileNotFoundError()), \
             patch.object(sources,'commons',return_value=([],[])), \
             patch.object(sources,'pexels',return_value=([lead,dict(lead)],{})):
            automate.enrich(data)
        self.assertEqual(data['searches'][0]['status'],'FileNotFoundError')
        self.assertEqual(len(data['items']),1)
        self.assertIn('hold',data['items'][0])

    def test_unlicensed_or_uncredited_video_excluded(self):
        video=dict(url=sources.COMMONS+'/wiki/File:Family.webm',publisher=sources.WIKI,
                   rights='CC BY 4.0',license_url=sources.CC+'licenses/by/4.0/',
                   preview='https://upload.wikimedia.org/wikipedia/commons/a/ab/Family.webm')
        self.assertFalse(sources.shortlistable(video))
        self.assertTrue(sources.shortlistable(dict(video,creator='Example')))
        self.assertFalse(sources.shortlistable(dict(video,creator='Example',preview='https://example.org/x')))


class FailoverTests(TestCase):
    def test_no_local_models_stops(self):
        with TemporaryDirectory() as tmp, patch.object(vision,'BACKENDS',[('primary',Path(tmp)),('backup',Path(tmp))]), \
             patch.object(vision,'_score') as score:
            with self.assertRaisesRegex(RuntimeError,'No remote model'):
                vision.verify({},[],None)
            score.assert_not_called()

    def test_runtime_failure_retries_only_locally(self):
        with patch.object(Path,'is_file',return_value=True), \
             patch.object(vision,'_score',side_effect=[RuntimeError('unavailable'),[]]) as score:
            data={}
            vision.verify(data,[],None)
            self.assertEqual([call.args[-1] for call in score.call_args_list],[b[1] for b in vision.BACKENDS])
            self.assertEqual([a['status'] for a in data['model_attempts']],['failed','completed'])

    def test_weak_result_does_not_retry(self):
        with patch.object(Path,'is_file',return_value=True), \
             patch.object(vision,'_score',return_value=[{'hold':'Weak match'}]) as score:
            self.assertIn('hold',vision.verify({},[],None)[0])
            score.assert_called_once()


@skipUnless((sources.RESULTS/'results.json').exists(),'Saved portrait trial required')
class TrialTests(TestCase):
    @skipUnless((sources.RESULTS/'recovery-test.json').exists(),'Local fallback trial required')
    def test_local_fallback_covers_same_beats(self):
        data=json.loads(sources.load(sources.RESULTS/'recovery-test.json'))
        self.assertEqual(data['beats'],json.loads(sources.load(sources.RESULTS/'results.json'))['beats'])
        self.assertEqual(data['vision_model'],vision.BACKENDS[1][0])
        self.assertEqual([s['status'] for s in data['model_attempts']],['unavailable','completed'])
        self.assertEqual(len(rows(data)[1]),8)

    def test_eight_distinct_web_picks(self):
        data=json.loads(sources.load(sources.RESULTS/'results.json'))
        clips,picks=rows(data)
        chosen=[r for r in clips if r['id'] in picks]
        self.assertEqual(len(picks),8)
        self.assertEqual({r['match'] for r in chosen},set(data['intents']))
        self.assertEqual(len({r['url'] for r in chosen if r['url'].startswith('https://')}),8)
        self.assertFalse(any(r.get('supplement') or r['publisher']==sources.PEXELS for r in clips))

    def test_combined_report_with_new_sources(self):
        data=json.loads(sources.load(sources.RESULTS/'results.json'))
        data['fallbacks']=0
        with TemporaryDirectory() as tmp, patch.object(auto_report,'OUT',Path(tmp)):
            auto_report.build(data)
            html=sources.load(Path(tmp)/'index.html')
            self.assertIn('Check rights before use',html)
            self.assertIn('www.pexels.com/video/',html)
            self.assertNotIn('src="https://www.pexels.com/',html)

