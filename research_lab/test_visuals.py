"""Offline checks for the isolated visual trial. No CLI, providers or browser required."""
from unittest import TestCase, skipUnless
from unittest.mock import patch
import json
from . import gallery
from .verify_visuals import DIR, approved_page, normalize, read


class SourceChecks(TestCase):
    def test_public_pages_only(self):
        self.assertTrue(approved_page("https://mixkit.co/free-stock-video/reading-4542/"))
        for url in ("http://mixkit.co/free-stock-video/x", "https://mixkit.co/free-stock-video/",
                    "https://mixkit.co@localhost/free-stock-video/a", "https://mixkit.co/account/",
                    "https://mixkit.co/free-stock-video/%2e%2e/account", "https://example.com",
                    "https://mixkit.co/free-stock-video/file?query=x"):
            with self.subTest(url=url):
                self.assertFalse(approved_page(url))

    def test_duplicate_page(self):
        with self.assertRaises(ValueError):
            gallery.index([{'url':'https://www.pexels.com/photo/123/'},
                           {'url':'https://pexels.com/photo/123'}])


@skipUnless((DIR/'news-playback.json').exists(), 'Local Shared Parenting trial required')
class TrialChecks(TestCase):
    def setUp(self):
        self.edition = json.loads((gallery.HERE/'shared_visuals.json').read_text('utf8'))

    def test_comparison_and_origin(self):
        self.assertEqual((DIR/'brief.json').read_bytes(), (DIR.parent/'research-review/brief.json').read_bytes())
        data = gallery.assemble(self.edition)
        raw = {normalize(v['url']) for v in read('response.txt')['items']}
        found = {normalize(v['url']) for v in data['assets'] if v['origin']=='Codex CLI'}
        self.assertEqual(raw,found)
        self.assertEqual(len(raw),15)
        self.assertEqual(len(data['assets']),31)
        self.assertEqual({a['beat'] for a in data['assets']},set(range(1,9)))
        for item in data['assets']:
            if 'preview' in item:
                self.assertEqual(item['rights'],'Mixkit Free License')
                self.assertTrue(item['played'])
            if item['kind']=='news' or item['publisher'].startswith('UNICEF'):
                self.assertEqual(item['rights'],'Reference only')
                self.assertNotIn('preview',item)
                self.assertNotIn('image',item)

    def test_restricted_fails_closed(self):
        pages=read('page-checks.json')
        key=normalize(self.edition['items'][0]['url'])
        pages[key]['license']='personal'
        with patch.object(gallery,'read',side_effect=lambda name:pages if name=='page-checks.json' else read(name)):
            with self.assertRaisesRegex(ValueError,'license'):
                gallery.assemble(self.edition)

    def test_invalid_time(self):
        self.edition['items'][0]['cue']=58.5
        with self.assertRaisesRegex(ValueError,'position'):
            gallery.assemble(self.edition)

