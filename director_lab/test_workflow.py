"""Exercise the entire review on saved model outputs with the network and process launches blocked."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import server
from creative_lab import connected as creative, full
from . import workflow as flow
from .workflow_report import preview_for


class Workflow(TestCase):
    def setUp(self):
        for target in ('models.ask', 'models.status', 'socket.socket.connect', 'subprocess.Popen',
                       'creative_lab.session.launch', 'server.workers.submit'):
            guard = patch(target, side_effect=AssertionError('Unexpected call to ' + target))
            guard.start()
            self.addCleanup(guard.stop)
        self.project = flow.read(flow.HOME / 'data/projects/shared.json')
        self.script = flow.load(flow.HOME / 'data/media/original-script.md')
        self.visuals = flow.read(flow.SOURCE / 'results.json')

    def direct(self, mode='replay'):
        director, reader = flow.replay_pair(flow.SOURCE)
        return flow.connect(self.script, self.project, flow.inputs()[0], flow.saved_brief(),
                            director=director, reader=reader, visual_run=lambda *_: self.visuals,
                            creative_mode=mode)

    def handoff(self):
        return flow.assign_creative(flow.read(flow.SOURCE / 'handoff.json'),
                                    flow.read(flow.SOURCE / 'research.json'), self.visuals,
                                    self.project, self.script, 'replay')

    def test_rebuild_from_raw_responses_only(self):
        original = Path.read_text
        paths = []
        def observe(path, *args, **kwargs):
            paths.append(path)
            self.assertNotIn(path.name, ('storyboard.json', 'handoff.json', 'research.json', 'review.json',
                                         'choices.json', 'audit.json', 'preview-test.json'))
            return original(path, *args, **kwargs)

        with patch.object(Path, 'read_text', observe):
            run = flow.run()
        self.assertEqual(sum(p.name == 'response.txt' for p in paths), 5)
        self.assertEqual(run['handoff'], flow.read(flow.SOURCE / 'handoff.json'))
        self.assertEqual(run['research'], flow.read(flow.SOURCE / 'research.json'))
        board, review = run['storyboard'], run['review']
        self.assertEqual(board, flow.read(full.DEST / 'storyboard.json'))
        self.assertEqual(review['route'], ['director', 'research', 'director', 'creative', 'director'])
        self.assertEqual(review['research']['priority'], [2])
        self.assertEqual(review['research']['covered'], 8)
        self.assertEqual(review['unverified'], [2, 5])
        self.assertEqual(len(review['pending_rights']), 8)
        self.assertFalse(review['execute'] or review['allow_generation'] or review['fallback'])
        self.assertEqual(sum(review[k] for k in ('provider_calls', 'renders', 'new_searches', 'shots_applied')), 0)
        self.assertEqual([(r['speaker'], r['speed']) for r in board['recordings']], [('Vimal', 1), ('Navnidhi', 1.3)])
        self.assertEqual([review['checks'][k] for k in ('word_count', 'seconds', 'shot_count', 'motion_cues',
                                                        'caption_count', 'available')], [175, 50.8, 23, 14, 43, 22])
        self.assertTrue(preview_for(review))
        self.assertIsNone(preview_for(dict(review, storyboard_id='different')))
        self.assertEqual(self.project, flow.read(flow.HOME / 'data/projects/shared.json'))

    def test_modified_script_and_pacing_stop_before_creative(self):
        with patch.object(creative, 'respond') as call:
            old = self.script
            self.script = old.replace('Agar', 'Jab')
            with self.assertRaises(ValueError):
                self.direct()
            self.script = old
            self.project['turns'][1]['speed'] = 1.1
            with self.assertRaises(ValueError):
                self.direct()
            call.assert_not_called()

    def test_unverified_video_stops_handoff(self):
        next(item for item in self.visuals['items'] if item['id'] == 'v6')['check']['played'] = False
        with patch.object(creative, 'respond') as call, self.assertRaises(ValueError):
            self.direct()
        call.assert_not_called()

    def test_missing_coverage_preserves_flags_and_timing(self):
        self.visuals['items'] = [i for i in self.visuals['items'] if i.get('match') != 'question']
        with patch('creative_lab.session.replay', side_effect=AssertionError):
            run = self.direct()
        self.assertEqual(run['review']['research']['missing'], ['question'])
        self.assertEqual(run['review']['unverified'], [2, 5])
        self.assertEqual(run['storyboard']['checks']['types'], {'presenter': 8})
        self.assertEqual(run['storyboard']['checks']['frames'], 1524)
        self.assertIsNone(preview_for(run['review']))

    def test_local_planner_uses_current_research(self):
        # A changed shortlist can drive local planning without borrowing the old decisions.
        self.visuals['items'] = [i for i in self.visuals['items'] if i['id'] != 'v5']
        with patch('creative_lab.session.replay', side_effect=AssertionError):
            run = self.direct('local')
        self.assertFalse(run['creative_passes'])
        replacement = run['research']['sections'][3]['cues'][0]['pick']
        self.assertIn('clip:' + replacement, run['storyboard']['assets'])
        self.assertNotIn('clip:v5', run['storyboard']['assets'])
        self.assertEqual(run['review']['checks']['available'], 21)
        with self.assertRaisesRegex(ValueError, 'Creative session does not match'):
            self.direct('replay')

    def test_missing_creative_receipt_has_no_retry(self):
        with patch('creative_lab.session.replay', side_effect=FileNotFoundError) as replay:
            run = self.direct()
        replay.assert_called_once()
        self.assertEqual(run['storyboard']['mode'], 'hosts')
        self.assertEqual(run['review']['fallback'], 'Missing Creative session files')

    def test_changed_response_not_silently_reused(self):
        original = Path.read_text
        for folder in (flow.SOURCE / 'director', flow.SOURCE / 'research', creative.motion.DEST / 'session'):
            def change(path, *args, **kwargs):
                text = original(path, *args, **kwargs)
                return text + ' ' if path == folder / 'response.txt' else text
            with self.subTest(folder=folder), patch.object(Path, 'read_text', change), self.assertRaises(ValueError):
                self.direct()

    def test_assignment_blocks_execution_or_missing_flags(self):
        order, data = self.handoff()
        for change in (dict(execute=True), dict(allow_generation=True), dict(mode='live'),
                       dict(unverified=[]), dict(research_id='unrelated'), dict(route='render')):
            with self.subTest(change=change), self.assertRaises(ValueError):
                creative.respond(dict(order, **change), data)

    def test_director_checks_return_even_with_updated_fingerprint(self):
        order, data = self.handoff()
        good = creative.respond(order, data)
        for edit in (
            lambda b: b.update(execute=True),
            lambda b: b.update(research_id='different'),
            lambda b: b['recordings'][1].update(speed=1),
            lambda b: b['review_flags'].pop(),
            lambda b: b['pending_assets'].pop(),
            lambda b: b['beats'][4].update(caution=''),
            lambda b: b['beats'][2]['shots'][1].update(asset='clip:v29'),
            lambda b: b['beats'][2]['shots'][1].update(fallback='host:v1'),
            lambda b: b['beats'][6]['cues'].pop(),
            lambda b: b['beats'][7]['captions'][0].update(text='New script'),
            lambda b: b['motion']['cues'][0].update(focus=999),
        ):
            response = deepcopy(good)
            edit(response['storyboard'])
            response['storyboard_id'] = flow.fingerprint(response['storyboard'])
            with self.subTest(line=edit.__code__.co_firstlineno), self.assertRaises(ValueError):
                flow.receive_creative(order, data, response)

    def test_studio_endpoint_accepts_only_replay(self):
        client = server.app.test_client()
        def post(**payload):
            return client.post('/api/agent-review', json=payload, base_url=server.ORIGIN,
                               headers={'Origin':server.ORIGIN, 'X-Studio':'1'})
        valid = dict(project='shared', mode='replay')
        response = post(**valid)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['review']['storyboard_id'], flow.fingerprint(response.json['storyboard']))
        for change in (dict(project='other'), dict(mode='live'), dict(confirmed=True),
                       dict(provider='codex'), dict(path='..'), dict(execute=True)):
            self.assertEqual(post(**dict(valid, **change)).status_code, 400)
        self.assertEqual(client.post('/api/agent-review', json=valid, base_url=server.ORIGIN).status_code, 403)

