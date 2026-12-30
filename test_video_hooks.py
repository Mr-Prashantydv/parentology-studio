"""Offline fixtures for public metadata, source limits and timeline integrity."""
from io import BytesIO
import json
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

import media
import production
import reel_links as links
import video_hooks as hooks


def response(body, kind='video/mp4', status=200, **headers):
    r=BytesIO(body)
    r.status=status
    r.getheader={'Content-Type':kind,**headers}.get
    return Mock(),r


class ReelLinks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest=Path(tmp.name)/'input.bin'

    def manifest(self, *tracks):
        return ('<MPD xmlns="urn:mpeg:dash:schema:mpd:2011"><Period>'
            '<AdaptationSet contentType="audio"><Representation mimeType="audio/mp4">'
            '<BaseURL>https://audio.cdninstagram.com/music.mp4</BaseURL></Representation></AdaptationSet>'
            '<AdaptationSet contentType="video">' + ''.join(
                f'<Representation width="{width}" height="1280" codecs="avc1.64001f" mimeType="video/mp4">'
                f'<BaseURL>{url}</BaseURL></Representation>' for width,url in tracks)
            + '</AdaptationSet></Period></MPD>')

    def feed(self,*posts):
        data={'require':[['ScheduledServerJS','handle',None,[{'__bbox':{'result':{'data':posts}}}]]]}
        return ('<script type="application/json">'+json.dumps(data)+'</script>').encode()

    def test_reels_path_matches_only_requested_video_and_preserves_signature(self):
        manifest=self.manifest((360,'https://a.cdninstagram.com/small.mp4'),
            (720,'https://b.cdninstagram.com/high.mp4?a=foo%2Bbar&amp;b=2'))
        other=self.manifest((1080,'https://c.cdninstagram.com/unrelated.mp4'))
        page=self.feed(dict(code='Other',video_dash_manifest=other),
                       dict(code='Ex_am-Ple',video_dash_manifest=manifest,has_audio=True))
        with patch.object(links,'_request',side_effect=[response(page,'text/html'),response(b'silent')]) as get:
            links.download('https://www.instagram.com/reels/Ex_am-Ple/?igsh=tracking',self.dest)
            self.assertEqual([c.args[0] for c in get.call_args_list],[
                'https://www.instagram.com/reel/Ex_am-Ple/',
                'https://b.cdninstagram.com/high.mp4?a=foo%2Bbar&b=2'])
        self.assertEqual(self.dest.read_bytes(),b'silent')

    def test_second_resolution_if_first_unavailable(self):
        page=self.feed(dict(shortcode='Demo',video_dash_manifest=self.manifest(
            (720,'https://a.fbcdn.net/hd.mp4'),(360,'https://a.fbcdn.net/sd.mp4'))))
        with patch.object(links,'_request',side_effect=[response(page,'text/html'),
                response(b'',status=404),response(b'sd')]) as get:
            links.download('https://www.instagram.com/reel/Demo/',self.dest)
            self.assertEqual(get.call_args.args[0],'https://a.fbcdn.net/sd.mp4')
        self.assertEqual(self.dest.read_bytes(),b'sd')

    def with_voice(self,**clip_options):
        manifest=self.manifest((720,'https://video.cdninstagram.com/1.mp4')).replace(
            'mimeType="audio/mp4"','mimeType="audio/mp4" codecs="mp4a.40.5" bandwidth="66000"'
        ).replace('music.mp4','voice.mp4')
        clip=dict(music_info=None,original_sound_info=dict(should_mute_audio=False))
        return dict(code='Demo',video_dash_manifest=manifest,clips_metadata={**clip,**clip_options})

    def test_original_voice_for_selected_post_only(self):
        post=self.with_voice()
        other=dict(post,code='Other',video_dash_manifest=post['video_dash_manifest'].replace('voice.mp4','other.mp4'))
        voice=self.dest.with_suffix('.m4a')
        page=self.feed(other,post)
        with patch.object(links,'_request',side_effect=[response(page,'text/html'),
                response(b'video'),response(b'voice','audio/mp4')]) as get:
            embedded=links.download('https://www.instagram.com/reel/Demo/',self.dest,voice_dest=voice)
            self.assertFalse(embedded)
            self.assertEqual(get.call_args.args[0],'https://audio.cdninstagram.com/voice.mp4')
        self.assertEqual(voice.read_bytes(),b'voice')
        self.assertEqual(self.dest.read_bytes(),b'video')
        with patch.object(links,'_request',side_effect=[response(page,'text/html'),response(b'video')]) as get:
            links.download('https://www.instagram.com/reel/Demo/',self.dest)
            self.assertEqual(get.call_count,2)

    def test_no_music_unverified_or_muted_audio(self):
        for options in (dict(music_info={'track':1}),dict(original_sound_info=None),
                        dict(original_sound_info={'should_mute_audio':True}),
                        dict(original_sound_info={'should_mute_audio':False,'is_reuse_disabled':True}),
                        dict(audio_type='licensed_music')):
            voices={}
            video=links._instagram_tracks([json.dumps(self.with_voice(**options))],'Demo',voices)
            self.assertEqual(video,['https://video.cdninstagram.com/1.mp4'])
            self.assertEqual(voices,{})

    def test_optional_voice_failure_preserves_video(self):
        for failed in (response(b'',status=403),response(b'',status=302,Location='https://other.test/sound'),
                       response(b'x','audio/mp4',**{'Content-Length':str(links.MAX_VOICE+1)})):
            with patch.object(links,'_request',side_effect=[response(self.feed(self.with_voice()),'text/html'),
                    response(b'video'),failed]) as get:
                voice=self.dest.with_suffix('.m4a')
                links.download('https://www.instagram.com/reel/Demo/',self.dest,voice_dest=voice)
                self.assertEqual(get.call_count,3)
                self.assertFalse(voice.exists())
                self.assertEqual(self.dest.read_bytes(),b'video')

    def test_plural_public_page_fallback(self):
        page=self.feed(dict(code='Demo',video_dash_manifest=self.manifest((720,'https://s.fbcdn.net/file'))))
        with patch.object(links,'_request',side_effect=[response(b'<html/>','text/html'),
                response(b'<html/>','text/html'),response(page,'text/html'),response(b'silent')]) as get:
            links.download('https://www.instagram.com/reels/Demo/',self.dest)
            self.assertEqual(get.call_args_list[-2].args[0],'https://www.instagram.com/reels/Demo/')
        self.assertEqual(self.dest.read_bytes(),b'silent')

    def test_no_feed_guessing_audio_private_external_or_protected_streams(self):
        valid=self.manifest((720,'https://a.fbcdn.net/1.mp4'))
        for item in (dict(code='Other',video_dash_manifest=valid),
                     dict(code='Demo',video_dash_manifest=valid,user={'is_private':True}),
                     dict(code='Demo',video_dash_manifest=self.manifest()),
                     dict(code='Demo',video_dash_manifest=self.manifest((720,'https://other.test/1.mp4'))),
                     dict(code='Demo',video_dash_manifest=valid.replace('<Period>','<Period><ContentProtection/>')),
                     dict(code='Demo',video_dash_manifest='<!DOCTYPE MPD>'+valid),
                     dict(code='Demo',video_dash_manifest='<MPD')):
            with self.subTest(code=item['code']):
                page=self.feed(item,dict(video_url='https://a.fbcdn.net/suggested.mp4'))
                self.assertEqual(links._instagram_tracks([json.dumps(item)],'Demo'),[])
                self.assertEqual(list(links.public_sources(page.decode(),'https://instagram.com/reel/Demo/','Demo')),[])

    def test_reel_redirect_cannot_switch_posts_or_cdn(self):
        page=self.feed(dict(code='Demo',video_dash_manifest=self.manifest((720,'https://s.fbcdn.net/file'))))
        for first,next_url in [([], 'https://www.instagram.com/reel/Other/'),
                               ([response(page,'text/html')], 'https://other.test/1.mp4')]:
            with patch.object(links,'_request',side_effect=first+[
                    response(b'',status=302,Location=next_url),response(b'',status=403)]) as get:
                with self.assertRaises(ValueError):
                    links.download('https://www.instagram.com/reel/Demo/',self.dest)
                self.assertNotIn(next_url,[c.args[0] for c in get.call_args_list])

    def test_public_reel_and_direct_file(self):
        page=b'<meta property="og:video" content="https://cdn.cdninstagram.com/media.mp4?a=1&amp;b=2">'
        replies=[response(page,'text/html'),response(b'video')]
        with patch.object(links,'_request',side_effect=replies) as get:
            links.download('https://instagram.com/reel/abcdefgh/?igsh=private',self.dest)
            self.assertEqual([a.args[0] for a in get.call_args_list],[
                'https://www.instagram.com/reel/abcdefgh/',
                'https://cdn.cdninstagram.com/media.mp4?a=1&b=2'])
        self.assertEqual(self.dest.read_bytes(),b'video')
        with patch.object(links,'_request',return_value=response(b'direct')):
            links.download('https://media.test/video.mov',self.dest)
        self.assertEqual(self.dest.read_bytes(),b'direct')

    def test_public_embed_fallback_and_restricted_page(self):
        html=br'<script>{"video_url":"https:\/\/a.cdninstagram.com\/video.mp4"}</script>'
        with patch.object(links,'_request',side_effect=[
                response(b'<html></html>','text/html'),response(html,'text/html'),response(b'embedded')]):
            links.download('https://www.instagram.com/reel/ABCD/',self.dest)
        self.assertEqual(self.dest.read_bytes(),b'embedded')
        with patch.object(links,'_request',return_value=response(b'',status=403)) as request:
            with self.assertRaisesRegex(ValueError,'Upload'):
                links.download('https://facebook.com/reel/12345',self.dest)
            self.assertEqual(request.call_count,1)

    def test_skip_unrelated_sources(self):
        for text in ['<meta property="og:video" content="https://fbcdn.net.unrelated.test/a.mp4">',
                     '<video src="https://a.fbcdn.net/1"></video><video src="https://b.fbcdn.net/2"></video>']:
            self.assertEqual(list(links.public_sources(text,'https://facebook.com/reel/12345')),[])

    def test_local_or_mixed_address_fails_before_connect(self):
        for url in ['http://example.com','https://host.test:3000/x','https://me:pw@host.test/',
                    'file:///tmp/clip','https://[::1]/','https://host.test\\@localhost/']:
            with self.assertRaises(ValueError):
                links._parse(url)
        for address in ['127.0.0.1','10.1.2.3','169.254.169.254','192.168.1.1','224.0.0.1']:
            rows=[(None,None,None,None,(a,443)) for a in ('8.8.8.8',address)]
            with patch.object(links.socket,'getaddrinfo',return_value=rows), \
                    patch.object(links.socket,'create_connection') as connect:
                with self.assertRaisesRegex(ValueError,'Only public'):
                    links._request('https://site.test/movie')
                connect.assert_not_called()

    def test_redirect_and_size_limits(self):
        with patch.object(links,'_request',return_value=response(b'',status=302,Location='file:///tmp/file')):
            with self.assertRaises(ValueError):
                links.download('https://host.test/v.mp4',self.dest)
        with patch.object(links,'_request',return_value=response(b'1234')),patch.object(links,'MAX_BYTES',3):
            with self.assertRaisesRegex(ValueError,'under 120'):
                links.download('https://host.test/v.mp4',self.dest)


class VideoHooks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        for module,name,path in [(media,'DATA',root),(media,'MEDIA',root),(production,'PROJECTS',root/'projects')]:
            mock=patch.object(module,name,path)
            mock.start()
            self.addCleanup(mock.stop)
        self.key=media.uid()
        self.folder=hooks.directory(self.key)
        self.folder.mkdir(parents=True)
        media.write(self.folder/'state.json',dict(status='ready',audio=False,total=300))

    def test_match_depends_on_script_and_avoids_blanks(self):
        times=list(range(0,360,15))
        scores=[[.31 if i<120 else .16,.33 if i>=240 else .14] for i in times]
        def picks(q,light):
            return hooks.rank_windows(times,[[s[q]] for s in scores],light,[32]*24,[6]*24,360,['topic'])
        first,last=picks(0,[100]*24),picks(1,[100]*24)
        self.assertLess(first[0]['start'],30)
        self.assertGreaterEqual(last[0]['start'],240)
        self.assertEqual(len(first),3)
        self.assertTrue(all(30<=p['frames']<=150 and p['start']+p['frames']<=360 for p in last))
        self.assertIn('crying little child in tears',hooks.prompts([{'text':'Bachcha ro raha hai.'}]))

    def test_require_one_source_and_permission(self):
        pool=Mock()
        for args,upload in [({},None),({'permission':'yes'},None),
                            ({'permission':'yes','url':'https://host.test'},Mock())]:
            with self.assertRaises(ValueError):
                hooks.begin(args,upload,pool)
        pool.submit.assert_not_called()

    def test_validate_timing_and_audio(self):
        for start,size,mode in [(-1,60,'cover'),(290,90,'cover'),(1,156,'cover'),(1,29,'cover'),
                                (True,90,'cover'),(0,90,'intro'),(0,90,'unknown')]:
            with self.assertRaises(ValueError):
                hooks.clip(self.key,dict(start=start,frames=size,mode=mode))

    def test_voice_is_preview_only_for_link(self):
        def download(url,dest,voice_dest):
            dest.touch()
            voice_dest.touch()
            return False
        with patch.object(links,'download',side_effect=download), \
                patch.object(hooks,'_finish'),patch.object(hooks,'_convert',return_value=(300,False)), \
                patch.object(hooks,'_with_voice',return_value=True),patch.object(hooks,'match',return_value=[]):
            hooks._analyze(self.key,'https://www.instagram.com/reel/Demo/',[],True)
        result=hooks.state(self.key)
        self.assertTrue(result['previewAudio'])
        self.assertFalse(result['audio'])
        self.assertFalse((self.folder/'original.m4a').exists())
        with self.assertRaisesRegex(ValueError,'narration'):
            hooks.clip(self.key,dict(start=0,frames=90,mode='intro'))

    def test_project_keeps_verified_excerpt_after_expiry(self):
        file='hook-'+self.key+'.mp4'
        path=media.MEDIA/file
        path.touch()
        hook=dict(file=file,frames=90,start=30,mode='intro',thumb=path.with_suffix('.thumb.jpg').name)
        media.write(path.with_suffix('.json'),hook)
        os.utime(self.folder,(1,1))
        hooks.cleanup()
        self.assertFalse(self.folder.exists())
        p=production.new_project(dict(videoHook=hook,script='Vimal: Where do I start?',
            recordingsOnly=True,editStyle='signature'))
        self.assertEqual(p['videoHook'],hook)
        self.assertNotIn('openingHook',p)
        self.assertEqual(hooks.intro_frames(p),90)
        for bad in [dict(hook,start=55),dict(hook,file='../source.mp4'),dict(hook,mode='cover')]:
            with self.assertRaises(ValueError):
                hooks.validate(bad)
        with self.assertRaises(ValueError):
            hooks.preview('../data')
