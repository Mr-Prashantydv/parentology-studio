"""Offline storyboard review with existing reference frames and the revised shot decisions."""
from pathlib import Path
from html import escape
from string import Template
from director_lab.live_report import STILLS, clock, link
from .visual_revision import DEST, FPS, read, require, fingerprint, run

FRAMES = dict(STILLS)
FRAMES.update({'host:v1':'media/V1.thumb.jpg','host:n1':'media/N1.thumb.jpg',
    'clip:v27':'media/positive-bonding-3511108-4to6-1080x1920-silent.thumb.jpg'})
COVERS = ['creative-storyboard-v3/frames/test-62.jpg','creative-storyboard-v3/frames/test-284.jpg',
          FRAMES['clip:v12'], FRAMES['clip:v6'],'creative-storyboard-v4/frames/frame-831.jpg',
          FRAMES['clip:v27'], FRAMES['clip:v21'],'creative-storyboard-v4/frames/frame-1443.jpg']


def build(directory=DEST):
    report = run(directory=directory)
    b = read(directory/'storyboard.json')
    require(fingerprint(b)==report['storyboard_id'], 'Storyboard changed')
    before, after = report['before'], report['after']
    motion = {m['key']:m for m in b['motion']['cues']}
    tiles, panels = [], []
    for beat, cover in zip(b['beats'], COVERS):
        n = beat['beat']
        shots = beat['shots']
        cuts = [s for s in shots if s['kind']=='cutaway']
        active = [s for s in shots if s.get('motion_key')]
        tag = '<i>Review</i>' if beat['sensitive'] else ''
        title = escape(beat['title'])
        clips = f'{len(cuts)} B-roll' if cuts else escape(beat['speaker'])
        count = f' · {len(active)} motion' if active else ''
        require((directory.parent / cover).exists(), 'Missing reference still')
        tiles.append(f"""<button data-panel="{n}" aria-controls="beat{n}">
            <div class="cover"><img alt="" src="../{cover}"><span>{n:02d}</span>{tag}</div>
            <div class="cap"><time>{clock(beat['start'])}</time><b>{title}</b><small>{clips}{count}</small></div>
            </button>""")
        rows=[]
        for s in shots:
            asset = s['asset']
            frame = FRAMES.get(asset)
            picture = f'<img alt="" src="../{frame}">' if frame else ''
            text, labels = [], []
            if s['kind']=='cutaway':
                item=b['assets'][asset]
                name=escape(item['title']) if item['url'].startswith('../media/') else link(item['url'],item['title'])
                labels.append('New B-roll' if asset not in before['assets'] else 'B-roll')
                text.append(escape(s['purpose']))
            else:
                name = escape(beat['speaker'])
            if s.get('motion_key'):
                cue=motion[s['motion_key']]
                labels.append(('New motion' if cue['key'] not in before['motion'] else 'Motion')+' · '+clock(cue['focus']))
                name+=' · '+escape(cue['title'])
                text.append(escape(cue['reason']))
            if not labels:
                labels.append(s.get('view','natural').title())
                words=beat['dialogue'].split()
                text.append('“'+escape(' '.join(words[s['first_word']-beat['first_word']:s['last_word']-beat['first_word']+1]))+'”')
            label=' / '.join(labels)
            rows.append(f"""<li><time>{clock(s['start'])}</time>{picture}<div>
            <small class="{'added' if 'New' in label else ''}">{label}</small><b>{name}</b>
            <p>{' '.join(text)}</p></div></li>""")
        caution = f'<p class="flag">{escape(beat["caution"])}</p>' if beat['sensitive'] else ''
        panels.append(f"""<article id="beat{n}" hidden><div class="copy">
         <small>Scene {n:02d} &nbsp; {clock(beat['start'])} – {clock(beat['stop'])}</small>
         <h2>{title}</h2><blockquote>{escape(beat['dialogue'])}</blockquote>
         <p>{escape(beat['treatment'])}</p>{caution}</div>
         <ol>{''.join(rows)}</ol></article>""")
    def metric(key):
        return ' → '.join(str(len(v[key])) for v in (before,after))
    doc=Template(Path(__file__).with_name('visual_review.html').read_text(encoding='utf8'))
    page=doc.substitute(cuts=metric('assets'),motion=metric('motion'),duration=report['checks']['seconds'],
        time=' → '.join(f"{v['broll_frames']/FPS:.1f}s" for v in (before,after)),
        tiles=''.join(tiles),panels=''.join(panels))
    (directory/'index.html').write_text(page,encoding='utf8')


if __name__=='__main__':
    build()

