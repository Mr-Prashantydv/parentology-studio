import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import stock_archive as stock


class StockArchiveTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / 'broll'
        self.media = Path(tmp.name) / 'studio'
        self.media.mkdir()
        self.source = self.folder / 'media' / 'broll-hug.mp4'
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b'mock footage')
        self.picks = self.folder / 'picks.json'
        self.picks.write_text(json.dumps({'hug': {'id': 42, 'title': 'A hug'}}))
        self.notes = {'42': dict(title='Mother comforts daughter', tags=['hug'], focusX=.45, inPoint=1.2)}
        self.manifest = self.media / 'test.json'
        self.enterContext(patch.multiple(stock, MANIFEST=self.manifest, MEDIA=self.media))
        info = dict(streams=[dict(codec_type='video', width=1080, height=1920)], format={'duration': '5.1'})
        self.enterContext(patch.object(stock, 'probe', return_value=info))
        self.ff = self.enterContext(patch.object(stock, 'ff', side_effect=lambda args: args[-1].write_bytes(b'jpg')))

    def test_reuse_and_repair(self):
        self.assertEqual(stock.entries(), [])
        row, = stock.ingest(self.folder, self.notes)
        self.assertEqual((row['source'], row['stockId'], row['inPoint']), ('Magnific', '42', 1.2))
        self.assertEqual((row['focusX'], row['focusY'], row['tags']), (.45, .5, ['hug']))
        self.assertEqual(row['sha256'], stock.digest(self.media / row['file']))
        self.assertEqual(stock.ingest(self.folder), [row])
        self.ff.assert_called_once()
        (self.media / row['thumb']).unlink()
        self.assertEqual(stock.entries(), [])
        self.assertEqual(stock.ingest(self.folder), [row])
        self.assertEqual(self.ff.call_count, 2)

    def test_source_update_preserves_previous_exports(self):
        old, = stock.ingest(self.folder)
        self.source.write_bytes(b'updated footage')
        new, = stock.ingest(self.folder)
        self.assertEqual(new['id'], old['id'])
        self.assertNotEqual(new['file'], old['file'])
        self.assertEqual((self.media / old['file']).read_bytes(), b'mock footage')
        self.assertEqual(stock.entries(), [new])

    def test_stop_on_conflicting_provenance_or_invalid_path(self):
        proof = self.folder / 'pairs.txt'
        proof.write_text('hug=43')
        with self.assertRaisesRegex(ValueError, 'Stock IDs'):
            stock.ingest(self.folder)
        proof.unlink()
        self.picks.write_text(json.dumps({'../../outside': {'id': 42}}))
        with self.assertRaisesRegex(ValueError, 'clip name'):
            stock.ingest(self.folder)
        self.assertFalse(self.manifest.exists())
        self.ff.assert_not_called()

    def test_invalid_timing_leaves_original_intact(self):
        first = stock.ingest(self.folder)
        for bad in ({'inPoint': 5.5}, {'focusY': -1}, {'focusX': float('nan')}):
            with self.assertRaises(ValueError):
                stock.ingest(self.folder, {'42': bad})
        self.assertEqual(stock.entries(), first)
