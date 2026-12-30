"""Private composer and approval flow, isolated from real projects and providers."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import media
import production as flow
import server
import studio_looks


SCRIPT = ("[00:00] **VML:** Do you share the school run?\nEven on Mondays?\n"
          "नवनिधि — Yes, we take turns.\nNavneet: Could Dad help with dinner?")
LINES = ["Do you share the school run?\nEven on Mondays?", "Yes, we take turns.",
         "Could Dad help with dinner?"]


class Composer(TestCase):
    def replace(self, module, name, value):
        handle = patch.object(module, name, value)
        handle.start()
        self.addCleanup(handle.stop)
        return value

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for key in ('DATA','MEDIA','PROJECTS','RUNS','JOBS','EXPORTS'):
            sub = self.root / key
            sub.mkdir()
            for module in (server, media, flow, flow.models, flow.providers, flow.researcher):
                if hasattr(module, key):
                    self.replace(module, key, sub)
        portraits = {}
        for look in studio_looks.LOOKS:
            for speaker in flow.HOSTS:
                name = studio_looks.filename(look, speaker)
                blob = name.encode()
                (media.MEDIA / name).write_bytes(blob)
                portraits[look, speaker] = hashlib.sha256(blob).hexdigest()
        self.replace(studio_looks, '_PORTRAITS', portraits)
        self.forbidden = Mock(side_effect=AssertionError('Composer attempted external work'))
        self.addCleanup(self.forbidden.assert_not_called)
        for module, names in ((flow.providers, ('request','heygen','tool','stock','download')),
                              (flow.models, ('ask','request','runcli','status','direct')),
                              (server.workers, ('submit',))):
            for name in names:
                self.replace(module, name, self.forbidden)
        self.agent = self.replace(flow.models, 'agent_request', Mock(return_value=json.dumps(dict(
            hooks=[dict(turn=3, text=LINES[2]), dict(turn=1,text='Invented claim?')],
            turns=[dict(turn=i,query='school bus',beats=[dict(focus=5,query='school bus')] if i==1 else [])
                   for i in range(1,4)],
            sources=[dict(url='https://example.test/report', title='School report', kind='news',
                          finding='Survey', visualUrl='https://example.test/photo')]))))
        self.archive = self.replace(flow.providers, 'archive', Mock(return_value=[]))
        self.download = self.replace(flow.providers, 'import_asset', Mock())
        self.queue = []
        pool = Mock()
        pool.submit.side_effect = lambda fn, *args: self.queue.append((fn,args))
        self.replace(server, 'pipeline', flow.Production(pool, self.forbidden, lambda: [], lambda item: item))
        self.replace(server, 'library', lambda: [])
        self.replace(server.local_speech, 'installed', lambda: False)
        self.client = server.create_app().test_client()
        self.script = dict(script=SCRIPT, studioLook='midnight')

    def post(self, path, data, status=200):
        response = self.client.post('/api/'+path, json=data, base_url=server.ORIGIN,
                                    headers={'X-Studio':'1', 'Origin': server.ORIGIN})
        self.assertEqual(response.status_code, status, response.get_data(as_text=True))
        self.assertIn('no-store', response.headers['Cache-Control'])
        return response.json

    def drain(self, key):
        for _ in range(10):
            if not self.queue:
                return server.pipeline.get(key)
            fn,args = self.queue.pop(0)
            fn(*args)
        self.fail('Approval did not pause production')

    def test_preview_then_draft_preserves_spoken_lines_and_look(self):
        b = self.post('script-preview', self.script)
        self.assertEqual(b['counts'], dict(Vimal=1,Navnidhi=2))
        self.assertEqual([t['text'] for t in b['turns']], LINES)
        self.assertFalse(list(media.PROJECTS.iterdir()))
        draft = self.post('studio-drafts', self.script)
        self.assertEqual([t['text'] for t in draft['turns']], LINES)
        self.assertEqual(draft['openingHook'], 'Do you share the school run?')
        self.assertTrue(all(t['studioLook']=='midnight' and t['performance']['aspectRatio']=='9:16'
                            for t in draft['turns']))
        self.assertEqual(media.read(flow.file_for(draft['id'], media.PROJECTS)), draft)
        self.assertFalse(self.queue or list(flow.RUNS.iterdir()))
        self.agent.assert_not_called()
        self.archive.assert_not_called()

    def test_recording_only_storyboard_is_independent_of_approved_media(self):
        self.replace(studio_looks,'portrait',self.forbidden)
        self.replace(flow.signature,'reuse',self.forbidden)
        draft=self.post('studio-drafts',dict(script=SCRIPT,recordingsOnly=True))
        self.assertEqual([t['text'] for t in draft['turns']],LINES)
        self.assertNotIn('studioLook',draft)
        self.assertTrue(all(not t.get('file') for t in draft['turns']))
        self.post('studio-drafts',dict(self.script,recordingsOnly=True),400)
        self.assertFalse(self.queue)
        self.agent.assert_not_called()

    def test_solo_manual_and_disabled_hooks(self):
        solo = dict(host='Navnidhi', script='We can take turns.', studioLook='daylight')
        p = self.post('studio-drafts', solo)
        self.assertEqual(p['turns'][0]['speaker'], 'Navnidhi')
        self.assertNotIn('openingHook',p)
        p = self.post('studio-drafts', dict(self.script,hook=LINES[2]))
        self.assertEqual(p['openingHook'], LINES[2])
        self.assertNotIn('openingHook',self.post('studio-drafts',dict(self.script,hook='none')))
        p['turns'][2]['text'] = 'An updated reply.'
        self.post('save', p)
        self.assertNotIn('openingHook',media.read(flow.file_for(p['id'], media.PROJECTS)))
        p['turns'][2]['studioLook'] = 'daylight'
        self.post('save', p, 400)

    def test_reject_ambiguous_untrusted_or_unavailable_choices(self):
        for value in ({}, [], dict(script='Anonymous line'), dict(script='Guest: Line'),
                      dict(script='Vimal: First\nUnknown: Another')):
            self.post('script-preview', value, 400)
        for value in (dict(script=SCRIPT),dict(self.script,studioLook='../outside'),
                      dict(self.script,hook='An invented line?'),dict(self.script,host='Guest')):
            self.post('studio-drafts', value, 400)
        self.post('productions',dict(self.script,webResearch='false'),400)
        (media.MEDIA/studio_looks.filename('midnight','Navnidhi')).write_bytes(b'wrong portrait')
        self.post('studio-drafts',self.script,400)
        state = self.client.get('/api/state', base_url=server.ORIGIN).json
        self.assertEqual(state['studioLooks'],[k for k in studio_looks.LOOKS if k!='midnight'])
        self.assertFalse(list(media.PROJECTS.iterdir()) or list(flow.RUNS.iterdir()))
        self.agent.assert_not_called()

    def test_seven_studio_pairs_available_for_script_draft_and_reopen(self):
        expected = ['daylight','midnight','school-mornings','after-bedtime','ask-parentology',
                    'weekend-parenting','podcast-studio']
        state = self.client.get('/api/state', base_url=server.ORIGIN).json
        self.assertEqual(state['studioLooks'], expected)
        for look in expected:
            draft = self.post('studio-drafts', dict(self.script,studioLook=look))
            self.assertEqual(look,draft['studioLook'])
            self.assertEqual({t['studioLook'] for t in draft['turns']},{look})
            self.post('save',draft)
        (media.MEDIA/studio_looks.filename('weekend-parenting','Vimal')).unlink()
        state = self.client.get('/api/state', base_url=server.ORIGIN).json
        self.assertEqual(state['studioLooks'],[k for k in expected if k!='weekend-parenting'])
        self.post('studio-drafts',dict(self.script,studioLook='weekend-parenting'),400)
        self.post('studio-drafts',dict(self.script,studioLook=['bad']),400)
        self.assertFalse(self.queue)
        self.agent.assert_not_called()

    def test_legacy_and_wrong_direct_take_cannot_spend(self):
        self.post('jobs',dict(op='heygen',confirmed=True,
                  turn=dict(speaker='Vimal',text='Old take?')),400)
        project=self.post('studio-drafts', self.script)
        turn=dict(project['turns'][0],studioLook='daylight')
        self.post('jobs',dict(op='heygen',confirmed=True,project=project['id'],turn=turn),400)
        self.assertFalse(self.queue)
        self.agent.assert_not_called()

    def test_old_queued_approval_cannot_create_an_unlisted_avatar(self):
        item=self.post('productions',dict(script='Vimal: Why do we play?',discover=False))
        gate=self.drain(item['id'])
        self.assertEqual(gate['stage'],'presenter')
        self.post('productions/'+item['id']+'/decision',
                  dict(action='approve',token=gate['approval']['token'],confirmed=True),400)
        self.assertFalse(self.queue)
        self.agent.assert_not_called()

    def test_api_access_is_private(self):
        owner = Mock()
        client = server.create_app(owner, 'studio.example.test').test_client()
        origin = 'https://studio.example.test'
        for path in ('/api/script-preview','/api/studio-drafts'):
            self.assertEqual(self.client.post(path,json=self.script,base_url=server.ORIGIN).status_code,403)
            headers = {'Origin':origin,'X-Studio':'1'}
            owner.session.return_value = None
            self.assertEqual(client.post(path,json=self.script,base_url=origin,headers=headers).status_code,401)
            owner.session.return_value = 'test-csrf'
            self.assertEqual(client.post(path,json=self.script,base_url=origin,headers=headers).status_code,403)
            headers['X-Studio-CSRF']='test-csrf'
            self.assertEqual(client.post(path,json=self.script,base_url=origin,headers=headers).status_code,200)

    def approve_research(self, **options):
        run = self.post('productions',dict(self.script,webResearch=True,**options))
        key = run['id']
        run = self.drain(key)
        self.assertEqual((run['status'],run['stage']),('waiting','research'))
        self.assertIn('news',run['approval']['detail'])
        self.assertNotIn('draft',run)
        self.agent.assert_not_called()
        self.archive.assert_not_called()
        path = 'productions/'+key+'/decision'
        choice = dict(action='approve', token=run['approval']['token'])
        self.post(path,choice,400)
        self.post(path,dict(choice,confirmed=True))
        self.post(path,dict(choice,confirmed=True),400)
        gate = self.drain(key)
        self.assertEqual((gate['status'],gate['stage']), ('waiting','presenter'),gate.get('issue'))
        self.assertNotEqual(gate['approval']['token'],choice['token'])
        self.post(path,dict(choice,confirmed=True),400)
        self.agent.assert_called_once()
        self.assertTrue(self.agent.call_args.args[2])
        self.archive.assert_not_called()
        return media.read(flow.file_for(key))

    def test_research_single_approval_retains_dialogue_and_reorders_auto_hooks(self):
        run = self.approve_research()
        draft = media.read(flow.file_for(run['project'], media.PROJECTS))
        self.assertEqual([t['text'] for t in draft['turns']], LINES)
        self.assertEqual(draft['openingHook'], LINES[2])
        self.assertTrue(run['webVisuals'])
        self.assertTrue(draft['research']['sources'][0]['requiresRightsReview'])
        self.assertEqual([a['provider'] for a in run['route']], ['local','codex'])

    def test_web_never_overrides_user_hook(self):
        run = self.approve_research(hook='Even on Mondays?')
        self.assertEqual(run['draft']['openingHook'],'Even on Mondays?')

    def test_video_hook_survives_planning_without_reenabling_the_quote(self):
        asset=media.MEDIA/'hook-0123456789abcdef.mp4'
        asset.touch()
        hook=dict(file=asset.name,thumb=asset.with_suffix('.thumb.jpg').name,mode='intro',start=150,frames=90)
        media.write(asset.with_suffix('.json'),hook)
        run=self.approve_research(videoHook=hook)
        self.assertEqual(run['draft']['videoHook'],hook)
        self.assertNotIn('openingHook',run['draft'])
        self.assertEqual([t['text'] for t in run['draft']['turns']],LINES)

    def test_local_and_skip_do_not_trigger_research_or_commons(self):
        for web,discover in ((True,False),(False,False),(True,True),(False,True)):
            run = self.post('productions',dict(self.script,webResearch=web,discover=discover))
            key = run['id']
            gate = self.drain(key)
            if web:
                self.post('productions/'+key+'/decision',dict(action='skip',token=gate['approval']['token']))
                gate = self.drain(key)
            self.assertEqual(gate['stage'],'presenter')
            saved = media.read(flow.file_for(key))
            self.assertFalse(saved['webVisuals'])
            self.assertEqual(saved['allowDiscovery'], discover)
            self.visual(saved)
            self.assertNotIn('commonsQueries',saved)
            if not discover:
                self.assertEqual(saved['stage'],'visuals')
        self.agent.assert_not_called()
        self.archive.assert_not_called()
        self.download.assert_not_called()

    def visual(self, run):
        run.update(stage='visuals',shots=[dict(query='school bus',i=0,at=.4)],shotIndex=0)
        server.pipeline.visual(run, lambda _:None)

    def test_only_matching_public_domain_visual_imported_after_approval(self):
        run = self.approve_research()
        for source in ('Commons · CC0','Commons · Public domain','Commons · CC Zero'):
            sample = deepcopy(run)
            item = dict(source=source,title='Yellow school bus',id='ok',kind='image')
            self.archive.return_value = [dict(item,source='Commons · CC BY-SA'), item]
            self.download.return_value = dict(item,file='test.jpg',duration=4)
            self.visual(sample)
            self.download.assert_called_once_with(item)
            self.assertEqual(sample['draft']['turns'][0]['cuts'][0]['file'],'test.jpg')
            self.download.reset_mock()

    def test_approved_research_without_paid_stock_reaches_creative_and_commons(self):
        run = self.approve_research(discover=False)
        self.assertTrue(run['localOnly'])
        self.assertTrue(run['webVisuals'])
        # Use the actual Creative timing planner. A direct visual() fixture
        # alone would miss accidental filtering of every proposed lookup.
        shots = flow.creative.compile_edit(run,False)
        self.assertTrue(any(s['query']=='school bus' for s in shots))
        run.update(stage='visuals',shots=shots,shotIndex=0)
        candidate = dict(source='Commons · CC0',title='Yellow school bus',id='ok',kind='image')
        self.archive.return_value = [candidate]
        self.download.return_value = dict(candidate,file='cc0.jpg',duration=3)
        for _ in range(len(shots)+1):
            server.pipeline.visual(run, lambda _:None)
            self.assertIn(run['stage'], ('visuals','edit'))
        self.assertEqual(run['stage'],'edit')
        self.archive.assert_any_call('school bus')
        self.download.assert_called_once_with(candidate)
        self.assertEqual(run['draft']['turns'][0]['cuts'][0]['file'],'cc0.jpg')
        self.assertNotIn('stockQueries',run)

    def test_free_only_commons_miss_or_failure_never_proposes_paid_actions(self):
        run = self.approve_research(discover=False)
        for failure in (None,OSError('unavailable')):
            sample = deepcopy(run)
            self.archive.side_effect = failure
            self.visual(sample)
            self.assertEqual(sample['shotIndex'],1)
            self.assertEqual(sample['stage'],'visuals')
            self.assertNotIn('stockQueries',sample)
            self.assertEqual(sample['commonsQueries'],['school bus'])
            server.pipeline.visual(sample,lambda _:None)
            self.assertEqual(sample['stage'],'edit')
        self.download.assert_not_called()

    def test_unlicensed_or_unrelated_commons_result_requires_separate_stock_decision(self):
        run = self.approve_research()
        self.archive.return_value = [dict(source='Commons · CC BY',title='School bus'),
                                     dict(source='Commons · CC0',title='A red bicycle')]
        self.visual(run)
        self.assertEqual(run['stage'],'stock')
        self.download.assert_not_called()
        server.pipeline.next(run)
        self.assertEqual(run['status'],'waiting')
        self.assertIn('Magnific',run['approval']['title'])
        self.assertFalse(self.queue)
