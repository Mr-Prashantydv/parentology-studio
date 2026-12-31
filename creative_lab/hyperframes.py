"""Bounded, local-only HyperFrames inserts shared by playback and export."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

from media import HIDDEN, NODE, MEDIA, ROOT, uid, describe, probe, check

HERE = Path(__file__).resolve().parent


def render(scene):
    payload = json.dumps(scene, sort_keys=True, ensure_ascii=False).encode()
    digest = hashlib.sha256(payload)
    for path in (HERE/'cards.mjs', HERE/'render_cards.mjs', ROOT/'node_modules/@hyperframes/core/package.json'):
        digest.update(path.read_bytes())
    key = 'hf-' + digest.hexdigest()[:24]
    dest = MEDIA/(key+'.mp4')
    if not dest.is_file():
        tmp = MEDIA/('hf-'+uid()+'.mp4')
        try:
            env = {k:v for k,v in os.environ.items() if k.upper() in {
                'PATH','CHROME_PATH','TEMP','TMP','TMPDIR','SYSTEMROOT','LOCALAPPDATA',
                'USERPROFILE','WINDIR','PATHEXT','COMSPEC','HOME','LANG','LC_ALL'}}
            subprocess.run([NODE,HERE/'render_cards.mjs',tmp.name],input=payload,env=env,
                           stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True,
                           creationflags=HIDDEN,timeout=180)
            tracks = probe(tmp)['streams']
            check(len(tracks)==1 and tracks[0]['codec_type']=='video' and
                  (tracks[0]['width'],tracks[0]['height'])==(1080,1920) and
                  int(tracks[0]['nb_frames'])==scene['frames'], 'Unexpected graphic duration.')
            tmp.replace(dest)
        finally:
            tmp.unlink(missing_ok=True)
    return describe(dest)
