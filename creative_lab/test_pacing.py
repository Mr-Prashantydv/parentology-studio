"""Exercise the revised prompt and plan using the two immutable, previously approved receipts only."""
from copy import deepcopy
from unittest import TestCase, skipUnless
from .episode import SOURCE as SAVED_EPISODE
from unittest.mock import patch
from . import pacing
from .episode import read,OUT,prepare
from .session import replay,prompt_for


@skipUnless((SAVED_EPISODE/'handoff.json').is_file(), 'Needs private Shared Parenting handoff and receipts')
class PacingRevision(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=pacing.prepare_revision()
        cls.c,cls.receipt=replay(cls.d,pacing.DEST)
        cls.b=pacing.assemble(cls.d,cls.c)

    def test_separate_lineage_and_no_model_needed(self):
        with patch('models.status',side_effect=AssertionError),patch('creative_lab.session.subprocess.run',side_effect=AssertionError):
            data=pacing.prepare_revision()
            self.assertEqual(self.c,replay(data,pacing.DEST)[0])
            original=replay(prepare(),OUT)[0]
            self.assertNotEqual(original['request_id'],self.c['request_id'])
            with self.assertRaises(ValueError):replay(data,OUT)
            self.assertEqual(self.b['baseline_id'],read(OUT/'audit.json')['storyboard_id'])
            self.assertFalse(self.b['execute'])
            self.assertFalse(self.receipt['web'])
            self.assertEqual(self.receipt['items'],{'agent_message':1})
            self.assertEqual(self.receipt['provider'],'codex')
            self.assertEqual(self.b,read(pacing.DEST/'storyboard.json'))

    def test_scope_and_voice(self):
        for key in ('review_flags','recordings','research_id','visual_id','director_request_id','gaps'):
            self.assertEqual(self.d['original'][key],self.b[key])
        for before,after in zip(self.d['original']['beats'],self.b['beats']):
            for key in ('speaker','dialogue','start','stop','caution','verdict','host_only','sensitive','sources'):
                self.assertEqual(before[key],after[key])
            if after['beat']>3:
                for track in ('captions','cues','emphasis'):self.assertEqual(before[track],after[track])
                self.assertEqual([s for s in before['shots'] if s['kind']!='presenter'],
                                 [s for s in after['shots'] if s['kind']!='presenter'])
        self.assertEqual(self.b['checks']['frames'],1524)
        self.assertEqual(self.b['checks']['word_count'],175)
        self.assertEqual(self.b['checks']['cue_decisions'],8)
        self.assertEqual([x['beat'] for x in self.b['review_flags']],[2,5])

    def test_timing_and_rationale(self):
        early=[s for b in self.b['beats'][:3] for s in b['shots']]
        self.assertEqual([s['start'] for s in early],[0,90,139,227,295,409,506,556,610])
        self.assertTrue(all(s['stop']-s['start']>=39 for s in early))
        self.assertEqual(self.b['pacing']['before']['longest_opening_shot_frames'],291)
        self.assertEqual(self.b['pacing']['after']['longest_opening_shot_frames'],114)
        self.assertEqual(self.b['pacing']['before']['first_cutaway_frame'],700)
        self.assertEqual(self.b['pacing']['after']['first_cutaway_frame'],506)
        self.assertEqual([(s['overlay'],s['overlay_start'],s['overlay_stop']) for s in early if 'overlay_stop' in s],
                         [('name',0,60),('question',90,139),('name',227,287),('pair',409,452)])
        self.assertTrue(all(s['kind']=='presenter' for s in early[:5]))
        self.assertTrue(all(not c['highlight'] for c in self.b['beats'][1]['captions']))

    def test_routine_is_reviewed_and_independently_attributed(self):
        routine=next(s for s in self.b['beats'][2]['shots'] if s['kind']=='cutaway')
        self.assertEqual((routine['asset'],routine['original_beat'],routine['original_cue'],routine['usage_cue']),
                         ('clip:v16',7,'study','care'))
        self.assertEqual(routine['fallback'],'host:n1')
        self.assertEqual(routine['source_out']-routine['source_in'],50)
        self.assertEqual(self.b['assets']['clip:v16']['cue'],'study')
        self.assertIn('clip:v16',self.b['pending_assets'])
        self.assertEqual(len(self.b['pending_assets']),4)
        self.assertEqual(self.b['beats'][2]['cues'][0]['selected'],'clip:v16')
        for token in ('https://','.mp4','clip:v29','../media/'):
            self.assertNotIn(token,prompt_for(self.d))

    def test_reject_early_wrong_or_unverified_edits(self):
        for i,j,edit in [(0,0,dict(first_word=2)),(0,1,dict(overlay='pair')),(1,0,dict(asset='clip:v16',view='detail')),
                         (1,1,dict(overlay='question')),(2,1,dict(asset='clip:v29')),(2,1,dict(asset='clip:v10')),
                         (2,1,dict(first_word=56)),(2,1,dict(overlay='name')),(2,2,dict(first_word=62))]:
            c=deepcopy(self.c)
            c['opening'][i]['shots'][j].update(edit)
            with self.subTest(i=i,j=j,edit=edit),self.assertRaises(ValueError):pacing.assemble(self.d,c)

    def test_reject_instructions_to_generate_or_rewrite(self):
        for edit in [dict(execute=True),dict(request_id='bad'),dict(later_views=[]),dict(cue_decisions=[]),dict(generate=True)]:
            with self.subTest(edit=edit),self.assertRaises(ValueError):pacing.assemble(self.d,{**self.c,**edit})
        c=deepcopy(self.c)
        c['opening'][1]['emphasis']='poori attention'
        with self.assertRaises(ValueError):pacing.assemble(self.d,c)

