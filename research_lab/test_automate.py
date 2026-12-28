"""Offline unit and result checks. No CLI, media services, payments or network."""
import unittest
from unittest.mock import patch
from . import discovery as d
from .free_sources import source_key, shortlistable

class Discovery(unittest.TestCase):
    def test_cues_from_dialogue(self):
        words=[('padhai',4.2),('pyaar',5.7)]
        beats=[dict(beat=1,start=4,end=6,dialogue='padhai pyaar')]
        p=d.plan(beats,words)
        self.assertEqual(set(p),{'study','affection'})
        self.assertEqual(p['study']['cue'],4.2)
        self.assertEqual(p['affection']['cue'],5.7)

    def test_ignore_untrusted_destinations(self):
        content=''.join('<a href="'+x+'">Link</a>' for x in [
          'http://127.0.0.1/a','https://notmixkit.co/free-stock-video/father-123/',
          'https://mixkit.co/free-stock-video/foo/', '/free-stock-video/father-123/',
          '/free-stock-video/father-123/', 'javascript:bad()'])
        with patch.object(d,'public_html',return_value=(200,content)):
            _,out=d.listing(('broll',d.MIX+'father/'))
            self.assertEqual([x['url'] for x in out],[d.MIX+'father-123/'])

    def test_news_requires_a_timed_player_and_topical_title(self):
        url='https://globalnews.ca/news/123/test-paternity-leave/'
        with patch.object(d,'public_html',return_value=(200,'<figure>Parenting</figure>')):
            self.assertFalse(d.global_reports([url],'public'))
        story='<figure data-displayinline="https://globalnews.ca/video/embed/123/"><time class="c-video__duration">1:54</time><span class="c-video__title">Parents and children</span></figure>'
        with patch.object(d,'public_html',return_value=(200,story)):
            self.assertEqual(d.global_reports([url],'public')[0]['video']['duration'],'PT1M54S')

    def test_safety_and_overlap(self):
        self.assertEqual(d.score('mom helping daughter get ready','attention'),0)
        self.assertEqual(d.score('child holding puzzle','question'),0)
        self.assertGreater(d.score('assembling puzzle pieces','question'),0)
        self.assertFalse(d.file_page('https://evil.example/wiki/File:X.jpg'))
        self.assertFalse(d.file_page('https://commons.wikimedia.org/wiki/File:a%2fb.jpg'))

    def test_uncertain_license_never_sent_to_browser(self):
        row=dict(url=d.MIX+'family-123/',kind='broll')
        page=dict(status=200,license='personal',preview='https://assets.mixkit.co/x')
        with patch.object(d,'check',return_value=page):
            self.assertIn('hold',d.inspect(row))
            self.assertNotIn('preview',d.inspect(row))


@unittest.skipUnless((d.OUT/'results.json').exists(),'Run the trial first')
class Evidence(unittest.TestCase):
    def test_sources_and_media(self):
        raw={d.normalize(s['url']) for s in d.seed_data()[1]}
        results=d.read('results.json')
        urls=set()
        for r in results['items']:
            key=source_key(r)
            self.assertNotIn(key,urls)
            urls.add(key)
            self.assertEqual(key in raw,r['origin']=='Saved Codex')
            if key not in raw:self.assertIn('found_on',r)
            if 'hold' in r:continue
            if r['kind']=='broll':
                self.assertTrue(r['check']['played'])
                self.assertEqual(len(r['sample_times']),5 if r.get('reel') else 3)
                self.assertIn(r['strongest_sample'],r['sample_times'])
                self.assertTrue(shortlistable(r))
                if r['match'] in ('question','time'):
                    self.assertEqual(r['target'],r['match'])
            if r['kind']=='news':
                self.assertTrue(r['check']['played'])
                self.assertNotIn('preview',r)
            if r['kind']=='photo':
                self.assertTrue(r['creator'] and r['license_url'])
                self.assertEqual(len(r['sample_times']),1)
            b=results['beats'][r['beat']-1]
            self.assertTrue(b['start']<=r['cue']<b['end'])
        self.assertTrue(raw.issubset(urls))

