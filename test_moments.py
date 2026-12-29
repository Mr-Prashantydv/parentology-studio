"""Offline tests of local cut selection and stock preview ranking."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from creative_lab import beats as editor
from research_lab import beats, studio


class VisualBeats(TestCase):
    def test_hug_offered_is_not_already_accepted(self):
        for text in ("Ek hug chahiye, ya bas paas baithun?", "Would you like a hug?",
                     "गले लगना है या बस पास बैठूँ?"):
            cues=beats.find_beats(text,{},[])
            beats.rank_beats(cues,[],{}, {})
            self.assertTrue(any(b.get('holdPresenter') for b in cues))
            self.assertFalse(any(b['query'] or b['candidates'] for b in cues))
        described=beats.find_beats("She gave her child a hug.",{},[])
        self.assertIn('hugging',described[0]['query'])

    def test_mood_and_age_rules_apply_to_nearby_shots_only(self):
        self.assertTrue(beats.mood_conflict('crying toddler','smiling toddler'))
        self.assertFalse(beats.mood_conflict('crying toddler','child in tears'))
        school=dict(duration=8,age=beats.age_group('girl at school'))
        media={'a':dict(duration=5,age=beats.age_group('a toddler')),'b':school}
        cue=dict(focus=2,query='sad child',candidates=['b'])
        def choose(elapsed):
            return editor.windows([0,1.7,3],5,[cue],media,{'a':[1]},elapsed,False,set(),False)
        self.assertFalse(choose(3))
        self.assertEqual(choose(10)[0]['assetId'],'b')

    def test_times_flow_from_research_to_source_and_repeat_changes_moment(self):
        library=[dict(id='a',portrait=True,video=True,keywords={'crying','distress','tears'})]
        cues=beats.find_beats('Bachcha ro raha hai.',{},library)
        scores=studio.FrameScores()
        scores['a']=[.30]
        scores.windows['a']=[[1,.12],[2.5,.285],[6,.30]]
        beats.rank_beats(cues,library,scores,{'crying child':0})
        chosen=editor.source_start(cues[0],'a',dict(duration=9),2,lead=1.1)
        self.assertEqual(chosen,5)
        alternate=editor.source_start(cues[0],'a',dict(duration=9),2,previous=chosen)
        self.assertEqual(alternate,1.5)
        self.assertEqual(editor.source_start({},'a',dict(duration=9),2,lead=1.1),1.1)

    def test_samples_cover_tail_and_bound_long_file_work(self):
        for duration in (1,6.7,20,900):
            samples=studio.windows_for(duration)
            self.assertLessEqual(sum(n for _,_,n in samples),12)
            self.assertAlmostEqual(samples[-1][0]+samples[-1][1],duration)
            self.assertGreaterEqual(samples[0][0],0)


class VisionTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        models=self.root/'runtime/vision/models'
        models.mkdir(parents=True)
        for file in ('text_model_quantized.onnx','vision_model_quantized.onnx','tokenizer.json'):
            (models/file).touch()
        self.enterContext(patch.multiple(studio,ROOT=self.root,DATA=self.root,MEDIA=self.root))

    def test_more_than_24_and_timestamps_survive_cache(self):
        assets=[]
        for i in range(27):
            file=f'{i}.mp4'
            (self.root/file).touch()
            assets.append(dict(id=str(i),file=file,duration=7))
        def vision(payload):
            return dict(scores={a['id']:[.27] for a in payload['assets']},
                        windows={a['id']:[[2.25,.27]] for a in payload['assets']})
        with patch.object(studio,'run_vision',side_effect=vision) as run:
            for _ in range(2):
                scores=studio.score_frames(assets,['test'])
                self.assertEqual(len(scores),27)
                self.assertEqual(scores.windows['26'],[[2.25,.27]])
            self.assertEqual(run.call_count,2)

    def test_invalid_timing_is_discarded_without_losing_valid_clips(self):
        payload=dict(assets=[dict(id='a',duration=4),dict(id='b',duration=4)],queries=['test'])
        data=dict(scores={'a':[.24],'b':[.22]},windows={'a':[[4.3,.24]],'b':[[2,.22]]})
        self.assertIsNone(studio.checked_table(data,payload))
        self.assertEqual([a['id'] for a,_,_ in studio.valid_rows(data,payload)],['b'])

    def test_local_previews_have_to_beat_control_and_drop_local_paths(self):
        items=[]
        for i in range(2):
            file=self.root/f'{i}.mp4'
            file.write_bytes(b'mock')
            items.append(dict(id=str(i),previewPath=str(file),title='child crying' if not i else 'toddler'))
        info=dict(streams=[dict(codec_type='video',width=720,height=1280)],format=dict(duration=9))
        results=dict(scores={'0':[.26,.25],'1':[.30,.15]},
                     windows={'0':[[2,.26,.25]],'1':[[5,.3,.15]]})
        with patch.object(studio,'preview_probe',return_value=info),patch.object(studio,'run_vision',return_value=results):
            best=studio.rank_previews('crying child',items)
            self.assertEqual(best,dict(id='1',title='toddler',inPoint=3.9))
            self.assertIsNone(studio.rank_previews('crying child',[dict(id='unknown',previewPath='https://example.org/a')]))
            results['windows']['0'][0][2]=.29
            self.assertIsNone(studio.rank_previews('crying child',items[:1]))
