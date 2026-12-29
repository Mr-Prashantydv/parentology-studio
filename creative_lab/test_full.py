"""Offline continuity, coverage, provider isolation and visual review checks."""
from unittest import TestCase, skipUnless
from .episode import SOURCE as SAVED_EPISODE
from unittest.mock import patch
from copy import deepcopy
from .full import source,continuation,DEST,read,fingerprint


@skipUnless((SAVED_EPISODE/'handoff.json').is_file(), 'Needs private Shared Parenting handoff and receipts')
class CompletePreview(TestCase):
    @classmethod
    def setUpClass(cls):
        with patch('models.status',side_effect=AssertionError),patch('models.ask',side_effect=AssertionError), \
             patch('creative_lab.session.subprocess.run',side_effect=AssertionError):
            cls.d,cls.prior=source()
            cls.board=continuation(cls.d,cls.prior)

    def test_no_new_provider_or_edited_script(self):
        b=self.board
        self.assertEqual(b,read(DEST/'storyboard.json'))
        audit=read(DEST/'audit.json')
        self.assertEqual(audit['storyboard_id'],fingerprint(b))
        self.assertEqual(b['baseline_id'],fingerprint(self.prior))
        self.assertEqual(audit['provider_calls'],0)
        self.assertFalse(b['execute'])
        self.assertEqual(b['recordings'],self.prior['recordings'])
        self.assertEqual([r['speed'] for r in b['recordings']],[1,1.3])
        self.assertEqual(b['review_flags'],self.prior['review_flags'])
        for old,new in zip(self.prior['beats'],b['beats']):
            for k in ('speaker','dialogue','captions','first_word','last_word','start','stop','caution','verdict'):
                self.assertEqual(old[k],new[k])
        self.assertEqual(b['checks']['word_count'],175)
        self.assertEqual(b['checks']['frames'],1524)
        self.assertEqual(b['checks']['caption_count'],43)

    def test_motifs(self):
        cues=self.board['motion']['cues']
        self.assertEqual(cues[:6],self.prior['motion']['cues'])
        self.assertEqual([c['key'] for c in cues[6:]],['thought','paths','ellipsis','unravel','list','crayon','tree','give'])
        self.assertTrue(all(a['stop']<=b['start'] for a,b in zip(cues,cues[1:])))
        self.assertTrue(all(x['stop']<=846 or x['start']>=936 for x in cues))
        for c in cues:
            self.assertEqual(self.d['words'][c['focus_word']-1]['at'],c['focus'])
        self.assertEqual(self.board['beats'][-1]['emphasis'],'pyaar dena')

    def test_visual_story(self):
        inserts=[s for b in self.board['beats'] for s in b['shots'] if s['kind']=='cutaway']
        self.assertEqual([s['asset'] for s in inserts],['clip:v16','clip:v12','clip:v13','clip:v6','clip:v10','clip:v1','clip:v21','clip:v25'])
        self.assertEqual(self.board['pending_assets'],sorted(s['asset'] for s in inserts))
        self.assertTrue(all(s['source_out']-s['source_in']==s['stop']-s['start']>=30 for s in inserts))
        for b in self.board['beats']:
            if b['sensitive'] or b['host_only']:
                self.assertFalse(any(s['kind']=='cutaway' for s in b['shots']))

    def test_reject_new_source_or_invalid_time(self):
        for update in [dict(beat=1),dict(preview='https://example.com/test'),dict(seconds=.1),dict(rights='unverified')]:
            d=deepcopy(self.d)
            d['assets']['clip:v12'].update(update)
            with self.subTest(update=update),self.assertRaises(ValueError):continuation(d,self.prior)

    def test_final_movie(self):
        proof=read(DEST/'preview-test.json')
        self.assertEqual(proof['storyboard'],fingerprint(self.board))
        self.assertTrue(proof['opening_identical'] and proof['all_stock_audio_muted'])
        self.assertEqual(proof['provider_calls'],0)
        video=proof['video']
        self.assertEqual((video['width'],video['height'],video['avg_frame_rate'],video['codec_name']),(720,1280,'30/1','h264'))
        self.assertEqual(int(video['nb_frames']),1524)
        self.assertAlmostEqual(float(video['duration']),50.8,places=3)
        self.assertAlmostEqual(float(proof['audio']['duration']),50.8,places=2)
        self.assertTrue((DEST/'Shared-Parenting-full-preview.mp4').is_file())

