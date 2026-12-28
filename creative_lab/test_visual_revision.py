"""Offline comparison and guardrails for a single-session revision."""
from copy import deepcopy
from unittest import TestCase, skipUnless
from unittest.mock import patch
from . import visual_revision as v


@skipUnless((v.DEST/'review.json').exists(), 'Needs private Shared Parenting receipts')
class VisualRevision(TestCase):
    def setUp(self):
        for name in ('models.ask','subprocess.Popen','socket.socket.connect','creative_lab.session.launch'):
            guard=patch(name,side_effect=AssertionError(name))
            guard.start()
            self.addCleanup(guard.stop)
        self.order,self.data,self.baseline=v.prepare()
        self.answer,self.receipt=v.session.replay(self.data,v.DEST)

    def test_comparison(self):
        board, proof=v.review(self.order,self.data,self.baseline,self.answer,self.receipt)
        self.assertEqual(board,v.read(v.DEST/'storyboard.json'))
        self.assertEqual(proof['after']['broll_frames'],475)
        self.assertEqual((proof['checks']['motion_cues'],len(proof['after']['assets'])),(15,9))
        self.assertEqual((proof['checks']['frames'],proof['checks']['word_count']),(1524,175))
        self.assertEqual(proof['unverified'],[2,5])
        self.assertEqual(proof['provider_calls'],1)
        self.assertEqual(board['recordings'],self.baseline['recordings'])
        self.assertEqual(board['beats'][5]['shots'][0]['asset'],'clip:v27')
        self.assertTrue(all(s['kind']=='presenter' for b in board['beats'] if b['sensitive'] for s in b['shots']))

    def test_rejects_wrong_film_or_unapproved_action(self):
        for edit in [lambda a:a.update(execute=True), lambda a:a['beats'][5]['inserts'][0].update(asset='clip:v29'),
                     lambda a:a['accents'][0].update(focus_word=32), lambda a:a.update(review_flags=[])]:
            answer=deepcopy(self.answer)
            edit(answer)
            with self.assertRaises(ValueError):
                v.review(self.order,self.data,self.baseline,answer,self.receipt)

    def test_no_resubmission(self):
        with self.assertRaises(FileExistsError):
            v.run(approved=True)
