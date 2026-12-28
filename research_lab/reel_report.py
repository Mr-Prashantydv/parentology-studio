"""Source-linked, native-aspect portrait gallery for the isolated Research Agent."""
from pathlib import Path
import json
import re
from .discovery import ROOT, load
from .free_sources import RESULTS, ARCHIVE, WIKI, PEXELS, shortlistable, local_asset
from .gallery import h, link, stamp
from .reel_search import aspect, full_hd

HERE=Path(__file__).parent
DIR=RESULTS


def ranking(r):
    # Prefer footage showing the family in action over a product shot.
    title=r['title'].casefold()
    prop=any(term in title for term in ['display','supplies','backpack','sneakers']) and 'mom' not in title
    seasonal=any(term in title for term in ['christmas','halloween','santa'])
    hands_on=r['match']=='care' and any(x in r.get('description','').lower() for x in ('asleep on','soothing','comforting','rocking'))
    return (aspect(r)=='9:16', r['publisher']!=ARCHIVE, hands_on, not seasonal, not prop, r['margin'])


def top_picks(groups):
    # Shared parenting. Break close ties using variety in the publisher's captions.
    # Do not infer roles from faces, cross formats or promote held footage.
    def roles(row):
        text=row['title']+' '+row.get('description','')
        return {role for role,rx in [('mother',r'\b(?:mom|mum|mother)\b'),('father',r'\b(?:dad|father)\b')]
                if re.search(rx,text,re.I)}
    picks=[max(group,key=ranking) for group in groups.values()]
    for i,pick in enumerate(picks):
        others=set().union(*(roles(r) for r in picks if r is not pick))
        if not roles(pick) or roles(pick)-others:continue
        similar=[r for r in groups[pick['match']] if ranking(r)[:-1]==ranking(pick)[:-1]
                 and pick['margin']-r['margin']<=.005 and roles(r)-others]
        if similar:picks[i]=max(similar,key=ranking)
    return picks


def rows(data):
    accepted=[r for r in data['items'] if 'hold' not in r]
    for r in accepted:
        if not (r.get('reel') and r['check']['played'] and aspect(r)=='9:16' and full_hd(r['formats'])
                and shortlistable(r) and not r.get('context_only') and len(set(r['sample_times']))==5):
            raise ValueError('Unverified footage cannot appear in the portrait shortlist')
    groups={}
    for r in accepted:
        groups.setdefault(r['match'],[]).append(r)
    picks=top_picks(groups)
    return sorted(accepted,key=lambda a:(a not in picks,a['cue'])),{a['id'] for a in picks}


def source(r,label=None):
    if r.get('publisher')==ARCHIVE and local_asset(r['url']):
        return f'<a class="ext" rel="noopener" target="_blank" href="{h(r["url"])}">{h(label or "Archive")} ↗</a>'
    return link(r['url'],label or r['publisher'])


def card(r,pick,extra=False,*,anchor=None):
    sec=r['strongest_sample']
    w,height=r['listed_size']
    name=h(r['title'])
    target=anchor or 'cue-'+r['match']
    meta=(f'<a class="cue" href="#{h(target)}">{stamp(r["cue"])}</a>{h(r["label"])}'
          if not extra else 'Infant cutaway')
    rights=''
    if r['publisher']==WIKI:
        rights=f'<p>{h(r["creator"])} · {link(r["license_url"],r["rights"])}</p>'
    elif r['publisher']==ARCHIVE:
        rights='<p>Existing copy · Check rights before use</p>'
    return f'''<article id="{r['id']}" class="asset" data-pick="{int(pick)}" data-match="{r['match']}">
    <div class="media"><video aria-label="{name}" muted controls controlsList="nodownload" playsinline preload="none"
    poster="{h(r['poster'])}" src="{h(r['preview'])}"></video><span class="fail" hidden>Preview offline. Use the source link below.</span></div>
    <div class="copy"><div class="meta">{meta}</div>
    <h3>{name}</h3>
    <p>{w} × {height} listed &nbsp; · &nbsp; {r['check']['seconds']:.1f} s</p>{rights}
    <div class="actions"><button class="jump" data-time="{sec}" aria-label="Play {name} from {sec} seconds">▶ &nbsp;Play at {sec:.1f}s</button>
    {source(r)}</div></div></article>'''


def build(data,directory=DIR,*,connected=False):
    selected,picks=rows(data)
    extras=[r for r in data['items'] if r.get('supplement') and shortlistable(r)]
    leads=[r for r in data['items'] if r.get('publisher')==PEXELS and 'hold' in r]
    rejected=[r for r in data['items'] if 'hold' in r and r not in extras+leads]
    other=''
    if extras:
        other+='<p>Wikimedia Commons · These clips show infants without a visible caregiver. They are outside the cue count.</p>'
        other+='<div class="grid reels extras">'+''.join(card(a,False,True) for a in extras)+'</div>'
    if leads:
        other+=f'<details><summary>Pexels source links ({len(leads)})</summary><p>Indexed titles only. Confirm playback, framing and license on Pexels.</p><ul>'
        other+=''.join(f'<li>{source(a,a["title"])} <span>{h(a["creator"])}</span></li>' for a in leads)+'</ul></details>'
    if other:other='<section id="extra"><h2>Additional sources</h2>'+other+'</section>'
    by_cue={key:[r for r in selected if r['match']==key] for key in data['intents']}
    coverage=[]
    previous=ROOT/'data/visual-reels/results.json'
    old=json.loads(load(previous)) if previous.is_file() else {}
    same=old.get('beats')==data['beats']
    baseline=[a for a in old.get('items',[]) if same and 'hold' not in a and a.get('kind')=='broll']
    old_count=sum(aspect(a)=='9:16' for a in baseline)
    for key,info in data['intents'].items():
        matches=by_cue[key]
        beat=data['beats'][info['beat']-1]
        refs=''.join(f'''<a href="#{m['id']}">{h(m['title'])} ↑</a>''' for m in matches)
        if not matches:
            refs='Keep the speaker visible. No verified vertical fit.'
            wide=next((r for r in baseline if r.get('match')==key and aspect(r)=='16:9'),None)
            if wide:
                refs+=' '+link(wide['url'],'Earlier wide alternative')
        coverage.append(f'''<article id="cue-{key}" class="beat"><div><b>{h(info['label'])}</b>
        <time>{stamp(info['cue'])} · {h(beat['speaker'])}</time></div><div><blockquote>{h(beat['dialogue'])}</blockquote>
        <div class="refs">{refs}</div></div></article>''')
    comparison=f'Previously {len({a["match"] for a in baseline})} cues with {old_count} clips' if same else 'Portrait footage'
    limited=sum(a.get('status')==429 for a in rejected)
    gaps=[data['intents'][key]['label'].lower() for key,items in by_cue.items() if not items]
    missing='No native 9:16 match passed for '+', '.join(gaps)+'.' if gaps else 'Every cue has at least one native 9:16 match.'
    limits=f' The publisher rate limit left {limited} candidates unverified.' if limited else ''
    def reason(a):
        return 'Preview timed out during playback checks' if 'Seek timeout' in a['hold'] else a['hold']
    blocked=''.join(f'<li>{source(a,a["title"])} <span>{h(reason(a))}</span></li>' for a in rejected)
    publishers=', '.join(f'{sum(m["publisher"]==site for m in selected)} from {h(site)}' for site in sorted({m['publisher'] for m in selected}))
    recovery='<a href="recovery-test.json">Separate fallback test</a> · ' if (directory/'recovery-test.json').is_file() else ''
    edition='<a href="index.html">← Director review</a>' if connected else 'Research test 05'
    buttons=''.join(f'<option value="{k}">{h(data["intents"][k]["label"])} ({len(items)})</option>' for k,items in by_cue.items() if items)
    styles=load(HERE/'gallery.css')+load(HERE/'reels.css')
    script=load(HERE/'reels.js')+'\n'+load(HERE/'players.js')
    count=sum(a.get('check',{}).get('played',False) and aspect(a)=='9:16' for a in data['items'])
    tested=sum(len(a.get('sample_times',[])) for a in data['items'])
    page=f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file: https://assets.mixkit.co https://thumb.wikimedia.org https://upload.wikimedia.org; media-src file: https://assets.mixkit.co https://upload.wikimedia.org; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
    <title>Shared parenting · Vertical B-roll</title><style>{styles}</style></head>
    <body><header><nav><a class="brand" href="#top"><i></i>Parentology</a><div><a href="#clips">Clips</a>
    <a href="#script">Script</a><a href="#results">Test results</a></div></nav></header>
    <main id="top"><div class="intro"><div><small>Parentology reels &nbsp; / &nbsp; {edition}</small>
    <h1>Shared parenting</h1><p>Vimal &amp; Navnidhi &nbsp; · &nbsp; {data['beats'][-1]['end']:.1f} seconds &nbsp; · &nbsp; {comparison}</p></div>
    <div class="totals"><a href="#clips"><b>{len(selected)}</b>9:16 clips</a><a href="#script"><b>{len(picks)}/{len(by_cue)}</b>Visual cues</a>
    <a href="#results"><b>{tested}</b>Frames checked</a></div></div>
    <section id="clips"><div class="bar"><h2>Vertical B-roll</h2><div class="chooser"><div class="filter">
    <button data-filter="all" aria-pressed="true">All {len(selected)}</button>
    <button data-filter="best" aria-pressed="false">Top picks {len(picks)}</button></div>
    <select aria-label="Filter by script cue"><option value="all">All script cues</option>{buttons}</select></div></div>
    <p>Top picks appear first. The orange time opens the script line. The green button plays the best of five sampled moments.</p>
    <div class="grid reels matches">{''.join(card(a,a["id"] in picks) for a in selected) or '<p>No clips cleared every check.</p>'}</div></section>
    {other}
    <section id="script"><h2>Script coverage</h2><p>{h(missing)} Select a title to see its footage.
    Time and self-doubt use visual metaphors. School supplies illustrate learning.</p>
    {''.join(coverage)}</section>
    <footer id="results"><h2>How the clips were checked</h2>
    <p>Of {len(data['items'])} candidates, {count} played at an exact 9:16 ratio. {len(selected)} passed the cue and duplicate checks ({publishers}).{limits}</p>
    <p>Every shortlisted clip has a listed 1080 × 1920 or larger 9:16 option. Online previews can be smaller.
    Local {h(data['vision_model'])} checked five moments per clip using the whole frame and its centre. Matches are suggestions for review.
    Check the {link('https://mixkit.co/license/','Mixkit Free License')} and individual releases before publication.</p>
    <details><summary>Held for review ({len(rejected)})</summary><ul>{blocked}</ul></details>
    <p><a href="results.json">Source links and measurements</a> · {recovery}<a href="../visual-reels/index.html">Previous test</a> · <a href="#top">Back to top ↑</a></p>
    </footer></main><script>{script}</script></body></html>'''
    target=directory/('clips.html' if connected else 'index.html')
    target.write_text(page,encoding='utf8')
    print(target)


if __name__=='__main__':
    build(json.loads(load(DIR/'results.json')))

