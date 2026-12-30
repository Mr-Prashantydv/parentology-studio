"""Offline fixtures for public metadata, source limits and timeline integrity."""
from io import BytesIO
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
