"""Render the automated research review from the saved measurements, without network I/O."""
from pathlib import Path
from html import escape
from .discovery import OUT, read
from .gallery import link, stamp, h
from .reel_search import aspect
from .reel_report import source as source_link, top_picks
from .free_sources import ARCHIVE, WIKI

HERE=Path(__file__).parent

def source(r):
    links=source_link(r)
    if r['publisher']==ARCHIVE:
        links+=' · Check rights before use'
    if r['kind']=='broll' and r['publisher']==WIKI:
        links+=' · '+h(r['creator'])
    if r.get('license_url') and r['kind']!='news':
        links+=' · '+link(r['license_url'],r['rights'])
    if r['publisher']=='Global News':
        links+=' · '+link(r['found_on'],'Story')
    return links

def card(r):
    title=h(r['title'])
    stats=r['check']
    pos=f'<a class="cue" href="#line{r["beat"]}">{stamp(r["cue"])}</a>'
    status=''
    media=''
    attrs=''
    if r['kind']=='broll':
        shape=aspect(r)
        attrs=f'data-shape="{shape}"'
        media=f'''<div class="media"><video aria-label="{title}" controls muted playsinline preload="none"
          controlsList="nodownload" poster="{h(r["poster"])}" src="{h(r["preview"])}"></video>
          <span class="fail" hidden>Open the clip at its source below.</span></div>'''
        status=f'{shape} · {stats["seconds"]:.1f}s'
        detail=f'<button class="jump" data-time="{r["strongest_sample"]}">▶ Play from {r["strongest_sample"]:.1f}s</button>'
    elif r['kind']=='photo':
        media=f'''<a class="still" href="{h(r["url"])}" rel="noopener noreferrer" target="_blank"><img src="{h(r["image"])}" alt="{title}"></a>'''
        detail=f'Photo by {h(r["creator"])}'
        status='India · Commons'
    else:
        minutes,seconds=divmod(round(stats['seconds']),60)
        status=f'{h(r["publisher"])} · {minutes}:{seconds:02d}'
        detail='<span class="verified">Publisher playback checked</span>'
    return f'''<article class="asset" id="{r["id"]}" {attrs}>{media}<div class="copy">
    <div class="meta">{pos} {status}</div><h3>{title}</h3>
    <div class="details">{detail}</div><p class="source">{source(r)}</p>
    <div class="base"><small>{h(r["label"])}</small><span>{h(r["origin"])}</span></div></div></article>'''

def build(data):
    assets=data['items']
    selected=[r for r in assets if 'hold' not in r]
    held=[r for r in assets if 'hold' in r]
    clips=sorted((r for r in selected if r['kind']=='broll'),key=lambda r:r['cue'])
    groups={}
    for r in clips:
        groups.setdefault(r['match'],[]).append(r)
    picks=top_picks(groups)
    picks.sort(key=lambda r:r['cue'])
    clips=picks+[r for r in clips if r not in picks]
    clips.sort(key=lambda r:aspect(r)!='9:16')
    photos=[r for r in selected if r['kind']=='photo']
    news=[r for r in selected if r['kind']=='news']
    vertical=sum(aspect(a)=='9:16' for a in clips)
    played=sum(a['kind']=='broll' and a.get('check',{}).get('played',False) for a in assets)
    frames=sum(len(a.get('sample_times',[])) for a in assets if a['kind']=='broll')
    extra=sum(r['origin']!='Saved Codex' for r in selected)
    raw=sum(r['origin']=='Saved Codex' for r in assets)
    lines=''
    for b in data['beats']:
        refs=''.join(f'<a href="#{r["id"]}">{h(r["label"])} · {h(r["id"])} ↑</a>'
                    for r in clips+news+photos if r['beat']==b['beat'])
        lines+=f'''<article class="beat" id="line{b["beat"]}"><div><b>{h(b["speaker"])}</b>
        <time>{stamp(b["start"])} – {stamp(b["end"])}</time></div><div><blockquote>{h(b["dialogue"])}</blockquote>
        <div class="refs">{refs or 'Keep the speaker on camera.'}</div></div></article>'''
    def grid(rows):
        return ''.join(card(r) for r in rows) or '<p>No matches cleared this check.</p>'
    rejected=''.join(f'<li>{source_link(r,r["title"])} <span>{h(r["hold"])}</span></li>' for r in held)
    styles=(HERE/'gallery.css').read_text(encoding='utf8')
    js=(HERE/'gallery.js').read_text(encoding='utf8')
    page=f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file: https://thumb.wikimedia.org https://upload.wikimedia.org https://assets.mixkit.co; media-src file: https://assets.mixkit.co https://upload.wikimedia.org; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
    <title>Shared parenting · Automatic visual research</title><style>{styles}
    .details{{font-size:14px;color:#555;margin:8px 0}}.jump{{background:#e8f4ec;color:#235538;padding:8px 12px;border-radius:6px}}
    .jump:hover{{background:#d6ebda}}.source{{font-size:13px!important;line-height:1.8}}.base span{{color:#63665c;font-size:12px}}
    summary{{font-weight:600;cursor:pointer}}li{{padding:6px 0;font-size:14px}}li span{{color:var(--soft)}}li a{{margin-right:8px}}
    .beat .refs{{font-size:14px}}.stills .still img{{background:#eeece6}}
    </style></head><body><header><nav><a class="brand" href="#top"><i></i>Parentology</a><div>
    <a href="#motion">B-roll</a><a href="#news">News</a><a href="#photos">Photos</a><a href="#script">Script</a></div></nav></header>
    <main id="top"><div class="intro"><div><small>Research agent &nbsp; / &nbsp; Automated test 03</small>
    <h1>Shared parenting</h1><p>Vimal &amp; Navnidhi &nbsp; · &nbsp; {data['beats'][-1]['end']:.1f} seconds &nbsp; · &nbsp; <a href="#results">View test results ↓</a></p></div>
    <div class="totals"><a href="#motion"><b>{len(clips)}</b>B-roll clips</a><a href="#news"><b>{len(news)}</b>News videos</a><a href="#photos"><b>{len(photos)}</b>Photos</a></div></div>
    <section id="motion"><div class="bar"><h2>Matched B-roll</h2><div class="filter" role="group" aria-label="Clip format">
    <button data-filter="all" aria-pressed="true">All {len(clips)}</button>
    <button data-filter="9:16" aria-pressed="false">Vertical {vertical}</button>
    <button data-filter="16:9" aria-pressed="false">Wide {sum(aspect(a)=='16:9' for a in clips)}</button></div></div>
    <p>The orange time opens the script line. The green button plays the clip from the strongest sampled frame. Native 9:16 clips appear first.</p>
    <div class="grid clips-grid">{grid(clips)}</div></section>
    <section id="news"><h2>News &amp; interviews</h2><p>Open each report on the publisher’s site. The agent checked motion and runtime. Relevance comes from the publisher’s description. Reference only, reuse requires permission.</p>
    <div class="grid">{grid(news)}</div></section>
    <section id="photos"><h2>Photographs from India</h2><p>Each image has a creator and license link. Check attribution, release requirements and any share-alike terms before use.</p>
    <div class="grid stills">{grid(photos)}</div></section>
    <section id="script"><h2>Script matches</h2><p>The script is unchanged. Source matches are suggestions for review.</p>{lines}</section>
    <footer id="results"><h2>How the test ran</h2>
    <p>The agent started with {raw} saved Codex results. It logged {len(data["searches"])} searches, found {data["catalogue_size"]} distinct links and checked {len(assets)-raw} additional candidates, including {data["fallbacks"]} fallback choices. Of {len(selected)} shortlisted sources, {extra} came from the new search.</p>
    <p>{played} stock videos played. Local CLIP compared {frames} frames with scene descriptions and checked the stills. The agent suggested footage for {len(groups)} of {len(data["intents"])} visual cues. It also checked frame changes and screened for duplicates. These are automated estimates. Check the full clip and its rights before publishing.</p>
    <details><summary>Held for review or excluded ({len(held)})</summary><ul>{rejected}</ul></details>
    <p><a href="results.json">Measurements and source links</a> · <a href="#top">Back to top ↑</a></p>
    </footer></main><script>{js}
    for(const button of document.querySelectorAll('.jump'))button.addEventListener('click',async()=>{{
      const video=button.closest('article').querySelector('video')
      try{{
        if(!video.readyState){{video.preload='auto';await new Promise((resolve,reject)=>{{video.addEventListener('loadedmetadata',resolve,{{once:true}});video.addEventListener('error',reject,{{once:true}});video.load()}})}}
        video.currentTime=Number(button.dataset.time);await video.play()
      }}catch{{button.textContent='Use player controls'}}
    }})
    </script></body></html>'''
    (OUT/'index.html').write_text(page,encoding='utf-8')

if __name__=='__main__':
    build(read('results.json'))

