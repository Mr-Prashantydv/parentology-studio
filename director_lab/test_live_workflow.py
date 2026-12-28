"""No model calls. Validate the one-session Creative contract and the three-stage spending limits."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import live_workflow as live, workflow
from creative_lab import connected, session, live_plan, offline


class ConnectedLive(TestCase):
    def setUp(self):
        for name in ('subprocess.Popen', 'socket.socket.connect', 'models.ask', 'creative_lab.session.launch'):
            scope = patch(name, side_effect=AssertionError(name))
            scope.start()
            self.addCleanup(scope.stop)
        request, result, visuals = (live.read(live.SOURCE / file) for file in
                                    ('handoff.json', 'research.json', 'results.json'))
        script, project = live.episode()
        self.order, self.data = workflow.assign_creative(request, result, visuals, project, script, 'live')

    def sample(self):
        answer = offline.draft(self.data, hosts_only=True)
        answer['accents'] = [dict(key=w['key'], view='natural', focus_word=w['focus_words'][0],
                             variant=next(iter(w['variants'])), title='Test', reason='Local check')
                             for w in self.data['payload']['accent_windows']]
        return answer

    def test_no_approval_or_repeated_run(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'test'
            for step in (live.run, live.prepare_research, live.finish_creative):
                with self.assertRaises(ValueError):
                    step(directory=path)
            self.assertFalse(path.exists())
            path.mkdir()
            with self.assertRaises(FileExistsError):
                live.run(approved=True, directory=path)
        with self.assertRaises(ValueError):
            connected.respond(self.order, self.data)

    def test_combined_prompt_preserves_claims_and_timing(self):
        self.assertEqual(session.schema_for(self.data), live_plan.SCHEMA)
        self.assertIn(self.order['creative_id'], session.prompt_for(self.data))
        self.assertEqual(self.data['payload']['findings'], [s['claim'] for s in self.data['result']['sections']])
        for inserts in (False, True):
            answer = self.sample()
            used = set()
            if inserts:
                for w in self.data['payload']['insert_windows']:
                    key = next(k for k in w['assets'] if k not in used)
                    used.add(key)
                    answer['beats'][w['beat']-1]['inserts'].append(
                        dict(kind='cutaway', asset=key, first_word=w['first_word'], last_word=w['last_word'],
                             purpose='Test', concept=''))
            board = live_plan.assemble(self.data, answer)
            self.assertEqual(workflow.check_tracks(self.data, board)['frames'], 1524)
            self.assertEqual(board['checks']['motion_cues'], 14)
            self.assertEqual(board['pending_assets'], sorted(used))
            self.assertEqual([q['beat'] for q in board['review_flags']], self.order['unverified'])
            self.assertFalse(board['execute'])

    def test_invalid_choices_are_not_repaired(self):
        for edit in (lambda x: x.update(execute=True), lambda x: x['accents'].pop(),
                     lambda x: x['accents'][0].update(focus_word=100),
                     lambda x: x['accents'][0].update(variant='new-claim'),
                     lambda x: x['review_flags'].clear(),
                     lambda x: x['beats'][1]['inserts'].append(dict(kind='cutaway', asset='clip:v1',
                             first_word=36, last_word=49, purpose='Test', concept=''))):
            answer = self.sample()
            edit(answer)
            with self.assertRaises(ValueError):
                live_plan.assemble(self.data, answer)

    def test_stored_run_can_be_verified_without_new_sessions(self):
        if not (live.LIVE / 'final-review.json').exists():
            self.skipTest('No completed live run')
        previous = live.read(live.LIVE / 'final-review.json')
        checked = live.verify()
        self.assertEqual(previous['storyboard_id'], checked['storyboard_id'])
        self.assertEqual(checked['provider_calls'], 3)
        self.assertGreater(checked['web_actions'], 0)
        self.assertEqual(checked['renders'], 0)
        self.assertFalse(checked['execute'])

