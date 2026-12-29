"""Offline motion tests. All decisions and media are read locally."""
from copy import deepcopy
from unittest import TestCase, skipUnless
from .episode import SOURCE as SAVED_EPISODE
from unittest.mock import patch
from .motion import prepare_motion,offline,assemble,DEST,read,fingerprint,session,build,STOP


@skipUnless((SAVED_EPISODE/'handoff.json').is_file(), 'Needs private Shared Parenting handoff and receipts')
class MotionPass(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=prepare_motion()
        cls.choices,cls.receipt=session.replay(cls.data,DEST)
        cls.board=assemble(cls.data,cls.choices,'codex')

    def test_replay_lineage(self):
        with patch('models.status',side_effect=AssertionError),patch('creative_lab.session.subprocess.run',side_effect=AssertionError):
            self.assertEqual(self.board,read(DEST/'storyboard.json'))
            self.assertEqual(self.board['baseline_id'],fingerprint(self.data['v2']))
            self.assertEqual(self.receipt['items'],{'agent_message':1})
            self.assertFalse(self.receipt['web'])
            self.assertEqual(self.receipt['provider'],'codex')
            local=assemble(self.data,offline(self.data),'local')
            self.assertEqual(local['checks'],self.board['checks'])
            with self.assertRaisesRegex(ValueError,'approval'):build('live')
            with self.assertRaisesRegex(ValueError,'already'):build('live',approved=True)
            prompt=session.prompt_for(self.data)
            for term in ('"amplitude":[','"wave":[','../media/','https://','.mp4','API_KEY'):
                self.assertNotIn(term,prompt)

    def test_original_delivery_and_later_shots(self):
        source=self.data['v2']
        self.assertFalse(self.board['execute'])
        for key in ['review_flags','recordings','assets','research_id','pending_assets','visual_id','gaps']:
            self.assertEqual(self.board[key],source[key])
        for b,a in zip(self.board['beats'],source['beats']):
            for key in ('dialogue','speaker','captions','verdict','cues','start','stop'):
                self.assertEqual(b[key],a[key])
            self.assertEqual(len(b['shots']),len(a['shots']))
            for shot,prior in zip(b['shots'],a['shots']):
                if shot['start']>=STOP:self.assertEqual(shot,prior)
                for key in ('kind','asset','view','start','stop','host','first_word','last_word'):
                    self.assertEqual(shot.get(key),prior.get(key))
        self.assertEqual(self.board['checks']['word_count'],175)
        self.assertEqual(self.board['checks']['frames'],1524)
        self.assertEqual(self.board['checks']['motion_stop'],480)

    def test_motion_windows_and_attribution(self):
        track=self.board['motion']['cues']
        self.assertEqual([(c['start'],c['stop']) for c in track],[(0,90),(90,139),(139,227),(227,295),(295,409),(409,452)])
        self.assertEqual([self.data['words'][c['focus_word']-1]['at'] for c in track],[c['focus'] for c in track])
        self.assertEqual([c['key'] for c in track if 227<=c['start']<409],['reply','voice'])
        self.assertGreater(len(set(track[4]['amplitude'])),20)
        self.assertEqual(len(track[4]['amplitude']),114)
        self.assertEqual([x['beat'] for x in self.board['review_flags']],[2,5])
        self.assertTrue(all(x['start']<x['still']<x['stop']<=STOP for x in track))

    def test_reject_unsafe_misplaced_or_unsourced_motion(self):
        for i,update in [(0,dict(focus_word=18)),(4,dict(variant='cradle')),(3,dict(key='growth')),
                         (1,dict(stop=900)),(5,dict(variant='stock')),(2,dict(asset='clip:v16'))]:
            case=deepcopy(self.choices)
            case['windows'][i].update(update)
            with self.subTest(change=update),self.assertRaises(ValueError):assemble(self.data,case,'codex')
        for update in (dict(execute=True),dict(request_id='other'),dict(windows=self.choices['windows'][:-1])):
            with self.assertRaises(ValueError):assemble(self.data,{**self.choices,**update},'codex')

    def test_16_second_proof(self):
        result=read(DEST/'preview-test.json')
        self.assertEqual(result['storyboard'],fingerprint(self.board))
        self.assertEqual(result['network'],0)
        self.assertEqual(result['graphics'],[g['key'] for g in self.board['motion']['cues']])
        video,audio=result['streams']
        self.assertEqual([video['width'],video['height'],video['avg_frame_rate'],int(video['nb_frames'])],[720,1280,'30/1',480])
        self.assertEqual(float(video['duration']),16)
        self.assertEqual(float(audio['duration']),16)

