"""Offline Director / Research integration tests. No search, model login or provider use."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock,patch
from . import connected as flow
from .model_bridge import adapters
from research_lab.handoff import saved_brief, saved_research, research
from research_lab.free_sources import RESULTS


class HandoffTests(TestCase):
    def setUp(self):
        self.raw=flow.load(flow.HOME/'data/media/original-script.md')
        self.project=flow.read(flow.HOME/'data/projects/shared.json')
        self.case=flow.inputs()[0]
        self.episode=saved_brief()
        self.request=flow.prepare(self.raw,self.project,self.case,self.episode)
        self.visuals=flow.read(RESULTS/'results.json')
        self.search=Mock(return_value=self.visuals)

    def reply(self):
        return research(self.request,None,visual_run=self.search)[0]

    def test_integrated_replay_no_provider(self):
        with TemporaryDirectory() as tmp,patch('models.ask',side_effect=AssertionError('Unexpected provider')):
            request,reply,clips,note=flow.run(Path(tmp),visual_run=self.search)
            self.assertEqual(request,self.request)
            self.assertEqual(note['covered'],8)
            self.assertEqual(note['unverified'],[2,5])
            self.assertEqual(note['priority'],[2])
            self.assertEqual(note['word_count'],175)
            self.assertEqual(note['recordings'],['v1','n1'])
            self.assertEqual(note['seconds'],50.8)
            self.assertFalse(note['execute'])
            self.assertEqual(len(reply['sources']),6)
            self.assertEqual(reply['sections'][1]['dialogue'],request['quote'])
            self.assertEqual(len(self.search.call_args.args[1]),175)
            self.assertEqual(note['visual_id'],flow.fingerprint(clips))

    def test_wrong_script_or_speeds_stop_before_model(self):
        model=Mock()
        for text in (self.raw.replace('Agar','Or'),self.raw.replace('1.3x','1.6x'),'Unknown: Hi'):
            with self.assertRaises(ValueError):
                flow.prepare(text,self.project,self.case,self.episode,director=model)
        model.assert_not_called()

    def test_refuse_execution_and_nonresearch_routes(self):
        for change in (dict(execute=True),dict(next='production',evidence=''),dict(reuse=[]),
                       dict(evidence='not in this episode'),dict(speeds=[1,1]),dict(next='hold',evidence='')):
            bad=dict(flow.saved_director(self.case),**change)
            with self.assertRaises(ValueError):
                flow.prepare(self.raw,self.project,self.case,self.episode,director=lambda _:bad)

    def test_changed_timings_stop_before_research(self):
        self.request['turns'][1]['words'][0]['start']=.1
        with self.assertRaises(ValueError):self.reply()
        self.search.assert_not_called()

    def test_invalid_dossier_never_advances(self):
        for change in ('incomplete','invented','unsafe','duplicate'):
            d=saved_research(self.request,self.episode)
            if change=='incomplete':d['claims'].pop()
            if change=='invented':d['claims'][0]['sources']=['S999']
            if change=='unsafe':d['sources'][0]['url']='javascript:alert(1)'
            if change=='duplicate':d['shots'][4]['beat']=2
            with self.assertRaises(ValueError):
                research(self.request,None,reader=lambda *_:d,visual_run=self.search)
        self.search.assert_not_called()

    def test_priority_follows_director_quote(self):
        decision=dict(flow.saved_director(self.case),evidence=self.episode['beats'][4]['dialogue'].strip())
        self.request=flow.prepare(self.raw,self.project,self.case,self.episode,director=lambda _:decision)
        self.assertEqual(self.reply()['priority'],[5])

    def test_missing_clip_is_reported(self):
        for r in self.visuals['items']:
            if r.get('match')=='care':r['hold']='Unavailable'
        note=flow.receive(self.request,self.reply())
        self.assertEqual((note['covered'],note['missing']),(7,['care']))
        self.assertFalse(note['execute'])

    def test_cross_run_and_altered_outputs_rejected(self):
        for change in ('wrong_id','changed_text','missing_cue','bad_pick','source'):
            result=self.reply()
            if change=='wrong_id':result['request_id']='another episode'
            if change=='changed_text':result['sections'][0]['dialogue']='Different'
            if change=='missing_cue':result['sections'][1]['cues']=[]
            if change=='bad_pick':result['sections'][1]['cues'][0]['pick']='v990'
            if change=='source':result['sections'][1]['claim']['sources']=['S999']
            with self.assertRaises(ValueError):flow.receive(self.request,result)

    def test_wrong_visual_timeline_rejected(self):
        self.visuals['beats'][2]['start']+=.1
        with self.assertRaises(ValueError):self.reply()

    def test_two_model_prompts_with_simulated_responses(self):
        with patch('models.ask') as ask,TemporaryDirectory() as folder:
            for flag in (False,'yes',1):
                with self.assertRaises(ValueError):adapters('codex',approved=flag)
            ask.assert_not_called()
            d=flow.saved_director(self.case)
            ask.side_effect=[json.dumps(dict(decisions=[d])),json.dumps(saved_research(self.request,self.episode))]
            director,reader=adapters('codex',approved=True)
            flow.run(Path(folder),director=director,reader=reader,visual_run=self.search)
            self.assertEqual([c.kwargs['web'] for c in ask.call_args_list],[False,True])
            prompt=ask.call_args_list[1].args[1]
            self.assertIn(d['brief'],prompt)
            self.assertIn(d['evidence'],prompt)
            self.assertNotIn('V1.mp4',prompt)
            self.assertNotIn('instagram.com',prompt)
            with self.assertRaises(ValueError):reader(self.request,self.episode)
            self.assertEqual(ask.call_count,2)

    def test_failure_does_not_retry_or_approve_next_stage(self):
        with patch('models.ask',side_effect=TimeoutError) as ask:
            director,reader=adapters('codex',approved=True)
            with self.assertRaises(TimeoutError):director(self.case)
            with self.assertRaises(ValueError):director(self.case)
            with self.assertRaises(ValueError):reader(self.request,self.episode)
            self.assertEqual(ask.call_count,1)

