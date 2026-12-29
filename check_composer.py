"""Exercise the built UI on loopback with private, temporary projects and no providers."""
import hashlib
import json
import subprocess
import tempfile
import threading
from pathlib import Path
from werkzeug.serving import make_server

import media
import models
import production
import providers
import server
import studio_looks


def verify():
    attempted = []

    def blocked(*args, **kwargs):
        attempted.append(True)
        raise AssertionError('The offline browser check attempted a provider request')

    # Independent process. No production queue, transcript, or provider cache is written.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in ('PROJECTS', 'RUNS', 'JOBS', 'EXPORTS','MEDIA'):
            target = root / name
            target.mkdir()
            for mod in (server, media, production, providers, production.researcher):
                if hasattr(mod, name):
                    setattr(mod, name, target)
        # A clean checkout must exercise all seven options without real presenter photos.
        fixture=media.ff(['-f','lavfi','-i','color=c=teal:s=36x64','-frames:v','1',
                          '-c:v','png','-f','image2pipe','-'])
        thumb=media.ff(['-f','lavfi','-i','color=c=teal:s=36x64','-frames:v','1',
                        '-c:v','mjpeg','-f','image2pipe','-'])
        for look in studio_looks.LOOKS:
            for host in production.HOSTS:
                image=media.MEDIA/studio_looks.filename(look,host)
                image.write_bytes(fixture)
                image.with_suffix('.thumb.jpg').write_bytes(thumb)
                studio_looks._PORTRAITS[look,host]=hashlib.sha256(fixture).hexdigest()
        for mod in (media, models, providers, server, production, production.researcher):
            mod.DATA = root
        media.write(root/'hosts.json',{n[0]:dict(name=n,voice='test',speed=1) for n in production.HOSTS})
        for mod, keys in [(models, ('agent_request','direct','request','ask','runcli','status')),
                          (providers, ('request','tool','heygen','stock','archive','download'))]:
            for key in keys:
                setattr(mod, key, blocked)
        server.library = server.pipeline.library = lambda: []
        site = make_server('127.0.0.1', 0, server.app, threaded=True)
        server.PORT = site.server_port
        server.ORIGIN = 'http://127.0.0.1:' + str(server.PORT)
        @server.app.before_request
        def guard():
            req = server.request
            if req.method == 'POST' and req.path.endswith('/decision'):
                if req.get_json().get('action') not in ('cancel', 'skip'):
                    server.abort(403)
            if req.path in ('/api/upload','/api/jobs','/api/providers'):
                server.abort(403)
        thread = threading.Thread(target=site.serve_forever, daemon=True)
        thread.start()
        try:
            subprocess.run([media.NODE, 'verify-composer.cjs', server.ORIGIN], check=True,
                           timeout=95, env=models.clean(), creationflags=media.HIDDEN)
            runs = [json.loads(p.read_text(encoding='utf-8')) for p in production.RUNS.glob('*.json')]
            assert len(runs) == 2 and all(r['status']=='cancelled' and not r['receipts'] for r in runs)
            voice=next(r for r in runs if r['voice']=='narration')
            assert voice['draft']['narrationOnly'] and 'studioLook' not in voice['draft']
            assert all(t['voiceOnly'] and 'studioLook' not in t for t in voice['draft']['turns'])
            r = next(r for r in runs if r['voice']=='presenter')
            assert [d['action'] for d in r['decisions']] == ['skip']
            assert r['draft']['studioLook']=='midnight'
            assert r['draft']['openingHook']=='Can I sit with you?'
            assert [t['speaker'] for t in r['draft']['turns']]==['Vimal','Navnidhi']
            assert all(t['studioLook']=='midnight' for t in r['draft']['turns'])
            assert not attempted and not r['receipts']
            print('Verified protected production handoff, zero provider calls and no project data written outside test storage.')
        finally:
            site.shutdown()
            site.server_close()
            thread.join()


if __name__=='__main__':
    verify()
