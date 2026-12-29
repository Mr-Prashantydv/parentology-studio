"""No authenticated provider calls. All files are synthetic temporary fixtures."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import media
import providers as p
import studio_looks as looks


class StudioLooks(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        for mod, names in [(media, ('MEDIA',)), (p, ('MEDIA', 'DATA', 'JOBS'))]:
            for name in names:
                self.enterContext(patch.object(mod, name, self.root))
        for mod, name in [(p, 'request'), (p, 'tool'), (p, 'download'), (p.mcp, 'refresh'), (p, 'ff')]:
            self.enterContext(patch.object(mod, name, side_effect=AssertionError('External call')))
        self.enterContext(patch.object(p, 'describe', lambda f, _:
            dict(file=f.name, width=1080, height=1920, duration=2)))
        self.hosts = {who[0]: dict(name=who, voice='voice-'+who, look='legacy-'+who,
                       motion='At rest.', speed=1) for who in ('Vimal', 'Navnidhi')}
        media.write(self.root/'hosts.json', self.hosts)
        (self.root/'account.txt').write_text('fixture')
        hashes = {}
        for look in looks.LOOKS:
            for who in ('Vimal', 'Navnidhi'):
                name = f'studio-{look}-{who.lower()}.png'
                (self.root/name).write_bytes(name.encode())
                hashes[look, who] = hashlib.sha256(name.encode()).hexdigest()
        self.enterContext(patch.dict(looks._PORTRAITS, hashes, clear=True))

    def turn(self, name='Vimal', look='daylight'):
        return dict(speaker=name, text='Kya bolun?', studioLook=look, speed=1,
                    performance=dict(expression='auto'), cuts=[])

    def test_selection_validates_first_and_detaches_incompatible_takes(self):
        project = dict(turns=[dict(self.turn(name),file='other.mp4',takeKey='old',words=['old'])
                              for name in ('Vimal', 'Navnidhi')])
        for bad in ('', 'unapproved', '../midnight', ['daylight']):
            with self.assertRaises(ValueError):
                looks.apply_look(project, bad)
        looks.apply_look(project, 'midnight')
        self.assertEqual(project['studioLook'], 'midnight')
        for turn in project['turns']:
            self.assertFalse({'file', 'takeKey', 'words'} & turn.keys())
            self.assertEqual(turn['studioLook'], 'midnight')
            self.assertEqual(turn['performance'], dict(expression='curious', aspectRatio='9:16'))
            self.assertIn('Midnight', p.performance_label(turn))
        with self.assertRaises(ValueError):
            looks.filename('daylight', 'unknown')
        (self.root/'studio-daylight-navnidhi.png').unlink()
        with self.assertRaisesRegex(ValueError, 'Navnidhi'):
            looks.apply_look(project, 'daylight')
        self.assertEqual(project['studioLook'], 'midnight')
        self.assertTrue(all(t['studioLook']=='midnight' for t in project['turns']))

    def test_no_legacy_or_cross_studio_reuse(self):
        t = self.turn()
        host = self.hosts['V']
        plan = p.performance(t)
        key = p.take_key(host, t['text'], plan, 'daylight')
        legacy = p.take_key(host, t['text'], plan)
        self.assertEqual(3, len({legacy, key, p.take_key(host, t['text'], plan, 'midnight')}))
        original = dict(t, file=key+'.mp4', takeKey=key, duration=2)
        (self.root/original['file']).touch()
        old = dict(t, file=legacy+'.mp4', takeKey=legacy)
        old.pop('studioLook')
        (self.root/old['file']).touch()
        wrong = dict(t, file=old['file'], takeKey=key)
        other = self.turn(look='midnight')
        p.reuse_takes([t, other, wrong], [dict(turns=[old,original])], self.root)
        self.assertEqual(t['file'], original['file'])
        self.assertEqual(wrong['file'], original['file'])
        self.assertNotIn('file', other)
        looks._PORTRAITS['daylight','Vimal'] = '0'*64
        p.reuse_takes([t], [dict(turns=[original])], self.root)
        self.assertNotIn('file', t)

    def test_wrong_portrait_fails_before_voice_or_upload(self):
        (self.root/'studio-daylight-vimal.png').write_bytes(b'unapproved')
        with self.assertRaisesRegex(ValueError, 'Restore'):
            p.heygen(self.turn(), lambda msg: None)
        self.assertFalse(list(self.root.glob('*.receipt')))

    def test_attached_upload_survives_a_recut_but_is_not_lent_to_other_turns(self):
        for suffix in ('.mp4', '.webm'):
            with self.subTest(suffix=suffix):
                name = media.uid()+suffix
                (self.root/name).touch()
                attached = dict(self.turn(), file=name, duration=3.5, words=[{'word':'Kya'}])
                project = dict(studioLook='daylight', turns=[attached])
                looks.apply_look(project, None)
                p.reuse_takes(project['turns'], [], self.root)
                self.assertEqual((attached['file'], attached['duration']), (name, 3.5))
                self.assertEqual(attached['words'], [{'word':'Kya'}])
                fresh = [self.turn(), self.turn(look='midnight'), self.turn('Navnidhi')]
                p.reuse_takes(fresh, [project], self.root)
                self.assertTrue(all('file' not in turn for turn in fresh))
                looks.apply_look(project, 'midnight')
                p.reuse_takes(project['turns'], [], self.root)
                self.assertNotIn('file', attached)
                self.assertNotIn('words', attached)

    def test_missing_or_unverified_recording_does_not_count_as_an_upload(self):
        generated = 'a'*24+'.mp4'
        (self.root/generated).touch()
        turns = [dict(self.turn(), file=media.uid()+'.mp4'), dict(self.turn(), file=generated)]
        p.reuse_takes(turns, [], self.root)
        self.assertTrue(all('file' not in turn for turn in turns))

    def simulate(self, turn, timeout=False):
        submissions, assets, audio = [], {}, []
        def request(url, payload=None, headers=None, method=None, raw=False):
            if url.endswith('/me'):
                return dict(username='fixture', billing_type='subscription', subscription=dict(plan='pro'))
            if url.endswith('/speech'):
                audio.append(payload)
                return dict(audio_url='fixture')
            if url.endswith('/v3/videos'):
                submissions.append(payload)
                if timeout:
                    raise TimeoutError()
                return dict(data=dict(video_id='video'))
            self.assertEqual(method, 'PUT')
            assets[url] = payload
        def tool(provider, name, **args):
            self.assertEqual(provider, 'heygen')
            if name=='create_asset_upload':
                return dict(asset_id=args['contentType'], upload_url=args['contentType'])
            if name=='complete_asset_upload':
                self.assertEqual(args['checksumSha256'], hashlib.sha256(assets[args['assetId']]).hexdigest())
                return {}
            self.assertEqual((name, args['videoId']), ('get_video', 'video'))
            return dict(status='completed', video_url='local')
        with patch.object(p.mcp, 'refresh', return_value='fixture'), patch.object(p,'request', request), \
             patch.object(p,'download', return_value=b'fixture'), patch.object(p,'tool', tool), \
             patch.object(p,'ff', lambda args: args[-1].write_bytes(b'wav')):
            if timeout:
                with self.assertRaises(TimeoutError):
                    p.heygen(turn, lambda msg: None)
                with self.assertRaisesRegex(ValueError, 'unresolved'):
                    p.heygen(turn, lambda msg: None)
                self.assertEqual((len(submissions),len(audio)),(1,1))
                return
            first = p.heygen(turn, lambda msg: None)
        self.assertEqual(first, p.heygen(turn, lambda msg: None))
        self.assertEqual(first, p.cached_take(turn))
        self.assertEqual((len(submissions),len(audio)),(1,1))
        self.assertEqual(audio[0]['voice_id'], 'voice-'+turn['speaker'])
        self.assertEqual(audio[0]['engine'], 'elevenlabs')
        self.assertEqual(assets['image/png'], looks.filename(turn['studioLook'],turn['speaker']).encode())
        self.assertEqual(assets['audio/wav'], b'wav')
        paid = submissions[0]
        self.assertNotIn('avatar_id', paid)
        self.assertEqual((paid['type'],paid['aspect_ratio'],paid['service_tier']), ('image','9:16','default'))
        self.assertEqual(paid['engine'], dict(type='heygen-avatar-6'))
        self.assertEqual(paid['image'], dict(type='asset_id',asset_id='image/png'))
        self.assertEqual(paid['audio_asset_id'], 'audio/wav')
        self.assertIn('curiosity', paid['motion_prompt'])

    def test_each_look_sends_matching_host_and_exact_photo_only_once(self):
        for look, speaker in looks._PORTRAITS:
            with self.subTest(look=look, speaker=speaker):
                self.simulate(self.turn(speaker,look))
        self.assertEqual(len(list(self.root.glob('*.receipt'))), 14)

    def test_new_pair_has_distinct_keys_and_does_not_reuse_a_different_studio(self):
        for who in ('Vimal','Navnidhi'):
            keys = set()
            previous = []
            for look in looks.LOOKS:
                t = self.turn(who,look)
                p.reuse_takes([t], [dict(turns=previous)], self.root)
                self.assertNotIn('file', t)
                key = p.take_key(self.hosts[who[0]], t['text'], p.performance(t), look)
                self.assertNotIn(key,keys)
                keys.add(key)
                (self.root/(key+'.mp4')).touch()
                previous.append(dict(t, takeKey=key, file=key+'.mp4'))
            self.assertEqual(len(keys),7)
            for old in previous:
                t = self.turn(who, old['studioLook'])
                p.reuse_takes([t], [dict(turns=previous)], self.root)
                self.assertEqual(t['file'], old['file'])

    def test_ambiguous_video_submission_cannot_be_repeated(self):
        self.simulate(self.turn(), timeout=True)

    def test_new_script_and_recut_stop_for_the_selected_portrait(self):
        import production as flow
        from test_production import Queue

        def forbidden(*args, **kwargs):
            raise AssertionError('Unexpected paid step or render')
        for key in ('RUNS', 'PROJECTS', 'EXPORTS'):
            folder = self.root / key
            folder.mkdir()
            self.enterContext(patch.object(flow, key, folder))
        for mod in (flow, flow.researcher):
            self.enterContext(patch.object(mod, 'MEDIA', self.root))
        self.enterContext(patch.object(flow.researcher, 'DATA', self.root))
        self.enterContext(patch.object(flow.researcher, 'score_frames', lambda *args: {}))
        self.enterContext(patch.object(flow.models, 'agent_request', forbidden))
        self.enterContext(patch.object(p,'heygen', forbidden))
        queue = Queue()
        pipeline = flow.Production(queue, forbidden, lambda: [], forbidden)
        source = dict(script='Vimal: Kya bolun?\nNavnidhi: Main yahin hoon.')
        for look in looks.LOOKS:
            started = pipeline.start(dict(source, studioLook=look, discover=False))
            queue.drain()
            run = pipeline.get(started['id'])
            self.assertEqual((run['status'], run['stage']), ('waiting','presenter'), run.get('issue'))
            self.assertIn(looks.label(look), run['approval']['detail'])
            saved = media.read(flow.file_for(run['project'],flow.PROJECTS))
            self.assertEqual(saved['studioLook'], look)
            self.assertTrue(all(t['studioLook']==look and t['performance']['aspectRatio']=='9:16'
                                for t in saved['turns']))
            self.assertFalse(queue.jobs)
            pipeline.decide(run['id'], dict(action='cancel'))
            source = dict(project=run['project'])
