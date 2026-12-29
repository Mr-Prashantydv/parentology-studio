"""Local verification of the saved episode. The tests never invoke a real CLI or re-run Research."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from .episode import SOURCE as SAVED_EPISODE
from unittest.mock import patch
from . import session,run
from .episode import prepare,read_evidence,read,OUT
from .planner import return_to_director,validate_plan
from .report import check_media


@skipUnless((SAVED_EPISODE/'handoff.json').is_file(), 'Needs private Shared Parenting handoff and receipts')
class CreativeTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=prepare()
        cls.choices,cls.summary=session.replay(cls.data)
        cls.board=return_to_director(cls.data,cls.choices,'codex')

    def test_live_response_bound_to_saved_inputs(self):
        self.assertEqual(self.summary['items'],{'agent_message':1})
        self.assertFalse(self.summary['web'])
        self.assertEqual(self.summary['authentication'],'ChatGPT login')
        self.assertEqual(self.summary['provider'],'codex')
        self.assertEqual(self.summary['model'],session.PRIMARY)
        self.assertEqual(self.board['review_flags'][0]['beat'],2)
        self.assertEqual(self.board['review_flags'][1]['beat'],5)
        self.assertFalse(self.board['execute'])
        self.assertEqual(len(self.data['assets']),22)
        self.assertEqual(len(self.board['beats']),8)
        self.assertEqual(self.board['checks']['frames'],1524)
        self.assertEqual(self.board['checks']['word_count'],175)
        self.assertEqual(sum(len(b['cues']) for b in self.board['beats']),8)
        self.assertEqual(self.board['pending_assets'],['clip:v10','clip:v21','clip:v6'])
        self.assertEqual(self.board['checks']['types'],dict(presenter=10,graphic=1,cutaway=3))
        self.assertEqual([h['speed'] for h in self.board['recordings']],[1,1.3])
        visible=[a for b in self.board['beats'] for a in b['shots'] if a['kind']!='presenter']
        self.assertEqual([(a['start'],a['stop']) for a in visible],[(700,748),(793,846),(1076,1158),(1215,1304)])
        for a in visible:
            self.assertEqual(a['fallback'],'host:n1')
            if a['kind']=='cutaway':
                self.assertEqual(a['source_out']-a['source_in'],a['stop']-a['start'])
                self.assertLessEqual(a['source_out'],30*self.data['assets'][a['asset']]['seconds'])

    def test_no_media_or_source_links_in_model_input(self):
        text=session.prompt_for(self.data)
        for value in ('https://','../media/','.mp4','clip:v29','OPENAI_API_KEY','ANTHROPIC_API_KEY'):
            self.assertNotIn(value,text)
        self.assertNotIn('clip:v29',self.data['assets'])

    def test_read_only_replay_and_fallbacks(self):
        with TemporaryDirectory() as tmp,patch.object(run,'OUT',Path(tmp)/'board'), \
                patch('models.status',side_effect=AssertionError),patch('models.ask',side_effect=AssertionError), \
                patch.object(session.subprocess,'run',side_effect=AssertionError):
            for mode in ('local','hosts'):
                folder,audit=run.build(mode)
                self.assertEqual(audit['checks']['frames'],1524)
                self.assertIsNone(audit['creative_session'])
                self.assertFalse(read(folder/'storyboard.json')['execute'])
                self.assertTrue((folder/'index.html').exists())
                if mode=='hosts':self.assertEqual(audit['checks']['types'],{'presenter':8})
            session.replay(self.data)

    def test_missing_approval_or_duplicate_always_stops(self):
        with patch('models.status') as status,patch.object(session.subprocess,'run') as call:
            with self.assertRaisesRegex(ValueError,'approval'):run.build('live')
            for a in ('yes',False,None,1):
                with self.assertRaisesRegex(ValueError,'approval'):session.launch(self.data,approved=a)
            with self.assertRaisesRegex(ValueError,'already'):session.launch(self.data,approved=True,directory=OUT)
            call.assert_not_called()
            status.assert_not_called()

    def test_no_retries_or_provider_fallback(self):
        with TemporaryDirectory() as tmp,patch('models.status',return_value='ChatGPT login'), \
                patch('models.executable',return_value='mock-cli'),patch.object(session.subprocess,'run',return_value=SimpleNamespace(returncode=1)) as call:
            folder=Path(tmp)
            for _ in range(2):
                with self.assertRaises(ValueError):session.launch(self.data,approved=True,directory=folder)
            self.assertEqual(call.call_count,1)
            cmd=call.call_args.args[0]
            for flag in ('forced_login_method="chatgpt"','web_search="disabled"','--ephemeral','read-only','features.shell_tool=false'):
                self.assertIn(flag,cmd)
            self.assertNotIn('OPENAI_API_KEY',call.call_args.kwargs['env'])

    def test_no_login_no_request(self):
        with TemporaryDirectory() as tmp,patch('models.status',return_value='Sign in'),patch.object(session.subprocess,'run') as call:
            with self.assertRaisesRegex(ValueError,'login'):session.launch(self.data,approved=True,directory=Path(tmp))
            call.assert_not_called()

    def test_altered_input_or_response_fails(self):
        altered=copy.deepcopy(self.data)
        altered['payload']['brief']='Another episode'
        with self.assertRaises(ValueError):session.replay(altered)
        altered['words'][5]['word']='rewritten'
        with self.assertRaises(ValueError):read_evidence(altered)
        for change in [dict(execute=True),dict(request_id='wrong'),dict(review_flags=[2]),dict(cue_decisions=[]),
                       dict(beats=self.choices['beats'][1:]),dict(allow_generation=True)]:
            with self.subTest(keys=list(change)),self.assertRaises(ValueError):
                return_to_director(self.data,{**self.choices,**change},'test')

    def test_reject_unsafe_or_bad_inserts(self):
        cases=[(3,{'asset':'clip:v29'}),(3,{'asset':'host:v1'}),(3,{'asset':'clip:v10'}),
               (3,{'first_word':76}),(4,{'asset':'clip:v6'}),(4,{'last_word':96}),(6,{'last_word':150})]
        for k,change in cases:
            c=copy.deepcopy(self.choices)
            c['beats'][k]['inserts'][0].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):return_to_director(self.data,c,'test')
        for phrase in ['luxury','untrue']:
            c=copy.deepcopy(self.choices)
            c['beats'][-1]['emphasis']=phrase
            with self.assertRaises(ValueError):return_to_director(self.data,c,'test')
        c=copy.deepcopy(self.choices)
        c['beats'][1]['inserts']=[dict(c['beats'][3]['inserts'][0],first_word=40,last_word=47,asset='clip:v1')]
        with self.assertRaisesRegex(ValueError,'presenter'):return_to_director(self.data,c,'test')

    def test_missing_frames_or_changed_captions_fail(self):
        for track,change in [('captions',dict(text='changed')),('shots',dict(stop=218)),('shots',dict(host='host:n1'))]:
            panels=copy.deepcopy(self.board['beats'])
            panels[0][track][0].update(change)
            with self.assertRaises(ValueError):validate_plan(self.data,panels)

    def test_media_allowlist(self):
        for url in ('https://example.com/other','../media/../../secret.mp4','file:///secret','http://assets.mixkit.co/o.mp4'):
            with self.assertRaises(ValueError):check_media(url)
        for a in self.data['hosts'].values():check_media(a['preview'])

