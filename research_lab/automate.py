"""Run public discovery, playback, local scoring and reporting. No provider client or CLI."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from .discovery import discover, OUT, ROOT, save, read, plan, seed_data
from .reel_search import search as portrait_search, apply_care_context
from .free_sources import RESULTS as REELS, add_sources, shortlistable
from .local_vision import verify, BACKENDS, WEIGHTS

HERE=Path(__file__).parent


def enrich(data):
    add_sources(data,data['intents'])
    for n,row in enumerate(data['items'],1):
        row['id']='v'+str(n)
        if row.get('reel') and 'hold' not in row:
            if not shortlistable(row):
                row['hold']='Rights or source unavailable'
            elif 'care' in data['intents']:
                apply_care_context(row)
    return data


def check_models():
    if not any(all((folder/f).is_file() for f in WEIGHTS) for _,folder in BACKENDS):
        raise FileNotFoundError('No complete local vision model pair. No online fallback.')


def check_media(data, directory):
    jobs=[a for a in data['items'] if 'hold' not in a]
    with TemporaryDirectory(prefix='source-review-',dir=directory) as tmp:
        folder=Path(tmp)
        (folder/'jobs.json').write_text(json.dumps(jobs),encoding='utf8')
        from media import NODE
        subprocess.run([str(NODE),str(HERE/'sample.cjs'),tmp],
                       cwd=ROOT,check=True,timeout=360,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        checks=json.loads((folder/'checks.json').read_text(encoding='utf8'))
        if {a['id'] for a in checks}!={a['id'] for a in jobs}:
            raise ValueError('Missing browser check')
        data['items']=verify(data,checks,folder)

def reels():
    beats,_,words=seed_data()
    return portrait_run(beats,words,REELS)


def portrait_run(beats,words,directory):
    """Search and verify against the caller's timed episode, without reading a default script."""
    started=datetime.now(timezone.utc)
    check_models()
    intents=plan(beats,words)
    data=portrait_search(intents)
    data.update(beats=beats,intents=intents)
    enrich(data)
    directory.mkdir(parents=True,exist_ok=True)
    (directory/'discovery.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
    check_media(data,directory)
    data.update(started=started.isoformat(),ended=datetime.now(timezone.utc).isoformat(),
                mode='Native 9:16 search and independent playback checks',
                shortlisted=sum('hold' not in a for a in data['items']))
    (directory/'results.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
    print('Verified portrait clips:',data['shortlisted'],flush=True)
    return data

def pipeline():
    started=datetime.now(timezone.utc)
    check_models()
    discover()
    data=enrich(read('discovery.json'))
    save('discovery.json',data)
    check_media(data,OUT)
    data.update(started=started.isoformat(),ended=datetime.now(timezone.utc).isoformat(),
                mode='Saved Codex results + public search + local '+data['vision_model'],
                shortlisted=dict(Counter(r['kind'] for r in data['items'] if 'hold' not in r)))
    save('results.json',data)
    print('Shortlisted:',data['shortlisted'],flush=True)
    from .auto_report import build
    build(data)
    print(OUT/'index.html')


if __name__=='__main__':
    pipeline()

