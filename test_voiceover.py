"""Exercise the speech-only handoff with synthetic test audio and no network."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import media
import providers
import voiceover


class VoiceTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        folders=patch.multiple(media,DATA=self.root,JOBS=self.root,MEDIA=self.root)
        folders.start()
        self.addCleanup(folders.stop)
        self.host=dict(name='Vimal',voice='test-voice',speed=1,look='test')
        media.write(self.root/'hosts.json',{'V':self.host})
        self.turn=dict(speaker='Vimal',text='Hello.',voiceOnly=True)
        self.audio=media.ff(['-f','lavfi','-i','sine=duration=1','-f','wav','-'])
        for name in ('heygen','_heygen_asset','tool'):
            guard=patch.object(providers,name,side_effect=AssertionError('Unexpected avatar call'))
            guard.start()
            self.addCleanup(guard.stop)
        auth=patch.object(providers,'heygen_session',return_value={})
        auth.start()
        self.addCleanup(auth.stop)

    def test_only_speech_then_reuse(self):
        speech=dict(audio_url='test',word_timestamps=[dict(word='Hello',start=0,end=.88)])
        with patch.object(providers,'request',return_value=dict(data=speech)) as call, \
             patch.object(providers,'download',return_value=self.audio):
            first=voiceover.generate(self.turn,lambda msg:None)
            self.assertEqual(first,voiceover.generate(self.turn,lambda msg:None))
            self.assertEqual(call.call_count,1)
            url,payload,_=call.call_args.args
            self.assertEqual(url,'https://api.heygen.com/v3/voices/speech')
            self.assertEqual(payload,dict(voice_id='test-voice',text='Hello.',speed=1,**providers.SPEECH))
        self.assertEqual(first['words'],speech['word_timestamps'])
        info=media.probe(self.root/first['file'])
        self.assertEqual([s['codec_type'] for s in info['streams']],['audio'])
        changed=dict(self.turn,text='Hello again!')
        voiceover.reuse([changed],[])
        self.assertNotIn('file',changed)

    def test_unresolved_speech_cannot_be_sent_twice(self):
        with patch.object(providers,'request',side_effect=TimeoutError) as call:
            with self.assertRaises(TimeoutError):voiceover.generate(self.turn,lambda msg:None)
            with self.assertRaisesRegex(ValueError,'unresolved'):voiceover.generate(self.turn,lambda msg:None)
            self.assertEqual(call.call_count,1)

    def test_prior_avatar_requires_exact_identity_and_settings(self):
        key=providers.take_key(self.host,self.turn['text'])
        saved=dict(self.turn,takeKey=key,file=key+'.mp4',voiceOnly=False)
        media.ff(['-f','lavfi','-i','color=c=blue:s=90x160:d=1','-f','lavfi','-i','sine=duration=1',
                  '-c:v','libx264','-c:a','aac',self.root/saved['file']])
        for prior in (dict(saved,takeKey='unknown'),dict(saved,speaker='Navnidhi'),dict(saved,text='A')):
            voiceover.reuse([self.turn],[dict(turns=[prior])])
            self.assertNotIn('file',self.turn)
        voiceover.reuse([self.turn],[dict(turns=[saved])])
        self.assertEqual(self.turn['voiceSource'],'saved')
        info=media.probe(self.root/self.turn['file'])
        self.assertEqual([s['codec_type'] for s in info['streams']],['audio'])
        media.write(self.root/'hosts.json',{'V':dict(self.host,voice='another')})
        fresh=dict(speaker='Vimal',text='Hello.')
        voiceover.reuse([fresh],[dict(turns=[saved])])
        self.assertNotIn('file',fresh)
