"""Disposable text fixtures only. Never renders, contacts a provider or opens real media."""
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import export_store
from media import read, write
import server


FIRST, SECOND = 'a' * 16, 'b' * 16
CONFIRM = dict(project='episode', confirmed=True)


class ExportTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.jobs = {}
        self.projects, self.exports, self.runs = (self.root / name for name in ('projects', 'exports', 'production'))
        for path in (self.projects, self.exports, self.runs):
            path.mkdir()
        self.enterContext(patch.multiple(server, PROJECTS=self.projects, EXPORTS=self.exports, jobs=self.jobs))
        self.enterContext(patch.object(server.production, 'RUNS', self.runs))
        self.enterContext(patch.object(server.workers, 'submit', side_effect=AssertionError('Dispatch')))
        self.client = server.create_app().test_client()
        self.path = self.projects / 'episode.json'
        self.run = self.runs / 'run.json'
        self.video = self.exports / (FIRST + '.mp4')
        self.project = dict(id='episode', title='Example', notes=['keep'],
                            turns=[dict(speaker='Vimal', duration=7, speed=1, cuts=[], text='Sample')])
        self.first = self.make(FIRST, 10)
        write(self.path, dict(self.project, exports=[self.first]))

    def make(self, identifier, created):
        base = '/exports/' + identifier
        for ext in ('mp4', 'srt', 'csv'):
            (self.exports / (identifier + '.' + ext)).write_bytes(ext.encode())
        return dict(id=identifier, quality='1080', duration=7.2, url=base+'.mp4',
                    subtitles=base+'.srt', shots=base+'.csv', created=created)

    def listing(self):
        response = self.client.get('/api/exports', base_url=server.ORIGIN)
        self.assertEqual(response.status_code, 200)
        return response.json

    def post(self, path, payload):
        return self.client.post(path, json=payload, base_url=server.ORIGIN,
                                headers={'X-Studio': '1', 'Origin': server.ORIGIN})

    def remove(self, identifier=FIRST, body=CONFIRM):
        return self.post('/api/exports/' + identifier + '/delete', body)

    def test_list_order_and_remove_only_one_bundle(self):
        second = self.make(SECOND, 15)
        write(self.path, dict(self.project, exports=[self.first, second]))
        self.jobs[FIRST] = dict(op='export', project='episode', status='done', result=self.first)
        untouched = [self.exports / ('c'*16 + '.mp4'), self.exports / (FIRST+'.log'),
                     self.root / (FIRST+'.mp4'), self.root / 'voice.m4a']
        for path in untouched:
            path.write_bytes(b'keep')
        listing = self.listing()
        self.assertEqual(listing['bytes'], 18)
        self.assertEqual([i['id'] for i in listing['items']], [SECOND, FIRST])
        self.assertEqual(listing['items'][1], dict(id=FIRST, project='episode', title='Example',
                         duration=7.2, quality='1080', created=10, opening='', bytes=9, files=['mp4','srt','csv'], locked=False))
        self.assertEqual(self.remove().json, dict(deleted=FIRST, freed=9))
        self.assertFalse(self.jobs)
        self.assertEqual(read(self.path), dict(self.project, exports=[second]))
        for ext in ('.mp4', '.srt', '.csv'):
            self.assertFalse((self.exports / (FIRST + ext)).exists())
            self.assertTrue((self.exports / (SECOND + ext)).is_file())
        for path in untouched:
            self.assertEqual(path.read_bytes(), b'keep')
        self.assertEqual(self.remove().status_code, 400)
        self.assertEqual(self.listing()['bytes'], 9)

    def test_reject_forged_claims_and_no_confirmation(self):
        for body in ({}, True, dict(CONFIRM, confirmed=1), dict(CONFIRM, project='other'),
                     dict(CONFIRM, file=FIRST+'.mp4'), dict(CONFIRM, project='../episode')):
            with self.subTest(body=body):
                self.assertEqual(self.remove(body=body).status_code, 400)
        for identifier in (FIRST.upper(), 'bad', FIRST+'.mp4', 'd'*16):
            self.assertEqual(self.remove(identifier).status_code, 400)
        url = '/api/exports/' + FIRST + '/delete'
        self.assertEqual(self.client.post(url, json=CONFIRM, base_url=server.ORIGIN).status_code, 403)
        self.assertEqual(self.client.get(url, base_url=server.ORIGIN).status_code, 405)
        write(self.path, dict(self.project, exports=[dict(self.first, shots='/media/other.csv')]))
        self.assertEqual(self.remove().status_code, 400)
        self.assertTrue(self.video.is_file())

    def test_no_shared_or_active_delete(self):
        for status in ('waiting', 'working', 'failed'):
            write(self.run, dict(id='run', project='episode', status=status, output=None, outputs=None))
            self.assertTrue(self.listing()['items'][0]['locked'])
            self.assertEqual(self.remove().status_code, 400)
        self.run.unlink()
        self.jobs[SECOND] = dict(op='export', project='episode', status='busy')
        self.assertTrue(self.listing()['items'][0]['locked'])
        self.assertEqual(self.remove().status_code, 400)
        self.jobs.clear()
        other = self.projects / 'other.json'
        write(other, dict(id='other', exports=[self.first]))
        self.assertEqual(self.remove().status_code, 400)
        write(other, dict(id='other', exports=[dict(self.first, id=SECOND)]))
        self.assertEqual(self.remove().status_code, 400)
        other.unlink()
        write(self.run, dict(id='run', project='other', status='done', output=self.first))
        self.assertEqual(self.remove().status_code, 400)
        self.assertTrue(self.video.is_file())

    def test_paired_export_promotes_survivor_preserves_history(self):
        first = dict(self.first, pair='pair', opening='Vimal first', openerSeconds=1.1)
        second = dict(self.make(SECOND, 11), opening='Child first', insights=[dict(hours=24, reach=2, saves=1)])
        both = [first, dict(second, pair='pair', openerSeconds=1.1)]
        saved = dict(self.project, exports=both)
        write(self.path, saved)
        write(self.run, dict(id='run', project='episode', status='done', outputs=both, output=first,
                             compareOpenings=True, version=FIRST, draft=saved, receipts=['keep']))
        self.assertEqual(self.remove().status_code, 200)
        run = read(self.run)
        self.assertEqual(run['output'], second)
        self.assertEqual(run['version'], SECOND)
        self.assertEqual(run['draft'], dict(self.project, exports=[second]))
        self.assertFalse(run['compareOpenings'])
        self.assertNotIn('outputs', run)
        self.assertEqual(self.post('/api/save', saved).status_code, 200)
        self.assertEqual(read(self.path), run['draft'])
        self.assertEqual(self.remove(SECOND).status_code, 200)
        run = read(self.run)
        self.assertEqual(run['status'], 'cancelled')
        self.assertEqual(run['receipts'], ['keep'])
        self.assertEqual(run['draft']['exports'], [])
        self.assertFalse({'version', 'output', 'outputs'}.intersection(run))
        self.assertEqual(read(self.path), dict(self.project, exports=[]))

    def test_manual_export_cannot_be_forged_lost_or_resurrected_by_undo(self):
        result = self.make(SECOND, 30)
        submitted = dict(self.project, exports=[result])
        self.assertEqual(self.post('/api/save', submitted).status_code, 200)
        self.assertEqual(self.remove(SECOND).status_code, 400)
        self.jobs[SECOND] = dict(project='episode', op='export', status='busy')
        with patch.object(server, 'render', return_value=result):
            server.execute(dict(op='export', project='episode'), SECOND)
        self.assertEqual(self.jobs[SECOND]['status'], 'done')
        self.assertEqual(self.listing()['items'][0]['id'], SECOND)
        metrics = [dict(hours=24, reach=100, shares=2)]
        stale = dict(self.project, exports=[dict(result, url='fake', insights=metrics)])
        self.assertEqual(self.post('/api/save', stale).status_code, 200)
        self.assertEqual(read(self.path)['exports'], [dict(result, insights=metrics), self.first])
        self.assertEqual(self.remove(SECOND).status_code, 200)
        self.assertEqual(self.post('/api/save', stale).status_code, 200)
        self.assertEqual(read(self.path)['exports'], [self.first])
        self.assertEqual(self.post('/api/save', dict(submitted, id='new')).status_code, 200)
        self.assertEqual(read(self.projects/'new.json')['exports'], [])

    def test_refuse_file_links(self):
        linked = self.root / 'private.txt'
        linked.write_bytes(b'private')
        self.video.unlink()
        self.video.hardlink_to(linked)
        self.assertEqual(self.remove().status_code, 400)
        self.assertEqual(self.listing()['items'], [])
        self.assertFalse(export_store.downloadable(self.exports, self.video.name))
        self.video.unlink()
        try:
            self.video.symlink_to(linked)
        except OSError:  # Windows without permission to create symlinks.
            return
        self.assertEqual(self.remove().status_code, 400)
        self.assertTrue(self.video.is_symlink())
        self.assertEqual(linked.read_bytes(), b'private')

    def test_refuse_redirected_roots_and_sidecars_even_without_symlink_permissions(self):
        self.assertTrue(export_store.downloadable(self.exports, self.video.name))
        self.assertFalse(export_store.downloadable(self.exports, '../' + self.video.name))
        real = Path.lstat
        for target in (self.exports, self.projects, self.runs, self.video, self.video.with_suffix('.srt'), self.path):
            def redirect(path):
                return SimpleNamespace(st_mode=stat.S_IFLNK) if path == target else real(path)
            with self.subTest(target=target.name), patch.object(Path, 'lstat', redirect):
                self.assertEqual(self.remove().status_code, 400)
                if target in (self.exports, self.video):
                    self.assertFalse(export_store.downloadable(self.exports, self.video.name))
        self.assertEqual(self.listing()['bytes'], 9)

    def test_older_test_render_without_sidecars_or_created_time(self):
        for ext in ('.srt', '.csv'):
            self.video.with_suffix(ext).unlink()
        write(self.path, dict(self.project, exports=[dict(id=FIRST, url=self.first['url'], quality='test')]))
        row = self.listing()['items'][0]
        self.assertEqual(row['files'], ['mp4'])
        self.assertEqual(row['created'], self.video.stat().st_mtime)
        self.assertEqual(self.remove().json, dict(deleted=FIRST, freed=3))

    def test_rollback_on_locked_video_or_failed_metadata_write(self):
        write(self.run, dict(id='run', project='episode', status='done', version=FIRST, output=self.first))
        original = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        unlink = Path.unlink
        def block_video(path, *args, **kwargs):
            if path == self.video:
                raise PermissionError
            return unlink(path, *args, **kwargs)
        def block_run(path, data):
            if path == self.run:
                raise OSError
            write(path, data)
        for failure in (patch.object(Path, 'unlink', block_video), patch.object(export_store, 'write', block_run)):
            with failure:
                self.assertEqual(self.remove().status_code, 400)
            self.assertEqual(original, {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()})
