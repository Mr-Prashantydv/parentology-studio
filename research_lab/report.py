"""Assemble the isolated reading room. No service calls or write access to project data."""
from html import escape
import json,base64
from pathlib import Path
from .photographs import bykey,key,cc
OUT=Path(__file__).resolve().parents[1]/'data/research-review'
def load(name):
    return json.loads((OUT/name).read_text(encoding='utf8'))
def h(x):return escape(str(x),quote=True)
def pill(text):return '<span class="pill">'+h(text)+'</span>'
def clock(t):return '00:'+f'{t:04.1f}'
def a(url,text):
    assert url.startswith('https://')
    return f'<a href="{h(url)}" rel="noreferrer noopener" target="_blank">{h(text)} ↗</a>'

d=load('response.txt')
b=load('brief.json')
run=load('summary.json')
assert run['exit']==0
assert not set(run['items'])-{'agent_message','web_search'}
assert len(d['sources'])==6 and len(d['visuals'])==4
assert [x['beat'] for x in b['beats']]==[x['beat'] for x in d['shots']]==[x['beat'] for x in d['claims']]==list(range(1,9))
sources={s['id']:s for s in d['sources']}
pics={v['id']:bykey[key(v['url'])] for v in d['visuals']}
evidence_counts={k:sum(c['verdict']==k for c in d['claims']) for k in ['supported','partial','unverified','interpretation','question']}
def refs(ids):
    assert all(x in sources for x in ids)
    return ''.join(f'<a href="#{h(x)}" class="ref" title="{h(sources[x]["title"])}">{h(x)}</a>' for x in ids)
def photo(p):
    return '<a class="pic" target="_blank" rel="noreferrer noopener" href="'+h(p['url'])+'"><img referrerpolicy="no-referrer" src="'+h(p['img'])+'" alt="'+h(p['label'])+'"><span>View on Commons ↗</span></a>'
photos=''
for v in d['visuals']:
    p=pics[v['id']]
    rights='The Commons record flags personal rights and a later licensing change at the original source. Keep as reference only.' if v['id']=='W3' else ''
    photos+=f'''<article class="photo" id="{v['id']}">{photo(p)}<div class="inset"><small>{v['id']} &nbsp; / &nbsp; {a(cc[p['tag']],p['tag'])}</small><h3>{a(v['url'],p['label'])}</h3><p>{h(p['note'])}</p><div class="credit">{h(p['file'].replace('_',' '))}<br>Photo by {h(p['credit'])} via Wikimedia Commons</div>{'<p class="warning">'+rights+'</p>' if rights else ''}</div></article>'''
short=['The comparison','One caregiver, full attention?','Who handles the routine?','What the child might wonder','The leap to self-blame','Beyond gender roles','Everyday care as connection','What “luxury” means']
directions=['Vimal · on camera','Navnidhi · on camera','Two caregivers and four routine icons','A storybook and an empty cushion','A question with several possible answers','Shoulder ride','Homework, feeding and carrying','Navnidhi · on camera']
beats=''
for i,(line,cl,sh) in enumerate(zip(b['beats'],d['claims'],d['shots'])):
    choice=sh['choice']
    assert choice in ('HOST','GRAPHIC',*pics)
    media=('Concept only' if choice=='GRAPHIC' else 'Presenter' if choice=='HOST' else 'Reference '+choice)
    thumb=f'<a class="piclink" href="#{choice}">Inspect reference {choice} ↓</a>' if choice in pics else ''
    beats+=f'''<details class="beat" id="beat{i+1}" {'open' if i in (1,4) else ''}><summary><time>{clock(line['start'])}</time><strong>{h(short[i])}</strong><span class="tag {cl['verdict']}">{h(cl['verdict'])}</span><span class="plus"></span></summary><div class="read"><small>{h(line['speaker'])} &nbsp; · &nbsp; {clock(line['start'])} – {clock(line['end'])}</small><blockquote>{h(line['dialogue'])}</blockquote><div class="columns"><div><b>Evidence</b> {refs(cl['sources'])}<p>{h(cl['evidence'])}</p><p class="note">{h(cl['caution'])}</p></div><div class="shot"><small>{media}</small><h3>{directions[i]}</h3><p>{h(sh['direction'])}</p><p class="note">{h(sh['why'])}</p>{thumb}</div></div></div></details>'''
papers=''
links={'S3':('https://www.econstor.eu/bitstream/10419/208386/1/Full-text-article-Strazdins-et-al-Long-hours-and.pdf','Open author manuscript'),'S6':('https://www.who.int/publications/i/item/97892400020986','WHO overview')}
for k,s in sources.items():
    extra=a(*links[k]) if k in links else ''
    papers+=f'''<article id="{k}" class="paper"><small>{k} &nbsp; / &nbsp; {h(s['year'])} &nbsp; / &nbsp; {h(s['read'])}</small><h3>{a(s['url'],s['title'])}</h3><div class="credit">{h(s['by'])}</div><p>{h(s['finding'])}</p><p class="note">{h(s['limit'])}</p>{extra}</article>'''
clips=''
use=['The two people look at each other and share a smile. Try under the lines about spending time together.','Two figures interact outdoors. A warm alternative for the ending if you choose to cut away from Navnidhi.','An adult guides a child through a practical task. The clearest local example of care and attention happening together.','A man prepares food alone. This shows work at home but gives no evidence of interaction with a child.']
archive=load('../library.json')
for i,v in enumerate(b['local_clips']):
    clip=next(x for x in archive if x['title']==v['title'])
    path=OUT.parent/'media'/clip['thumb']
    poster='data:image/jpeg;base64,'+base64.b64encode(path.read_bytes()).decode()
    clips+=f'''<article><video muted controls playsinline preload="none" poster="{poster}" src="../media/{h(clip['file'])}"></video><small>{v['id']} &nbsp; / &nbsp; {v['seconds']:g} s</small><h3>{h(v['title'])}</h3><p>{use[i]}</p></article>'''
style=Path(__file__).with_name('report.css').read_text(encoding='utf8')
page=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><title>Shared parenting · Research review</title><style>{style}</style></head>
<body id="top"><header><div class="bar"><div class="brand"><i>III</i> Parentology <span>Studio</span></div><nav><a href="#photos">Photographs</a><a href="#script">Script</a><a href="#sources">Studies</a><a href="#archive">Local clips</a></nav></div></header>
<main>
<section class="lead"><small>Research Agent &nbsp; / &nbsp; Standalone trial</small><h1>Shared parenting</h1>
<p class="dek">Children can want more time with a parent. That does not tell us why the parent is away or what the child believes about themselves. {refs(['S2','S3','S4'])}</p>
<div class="meta">{pill('50.8 s · 175 words')}{pill('8 script sections')}{pill('6 sources')}{pill('4 web photographs')}</div></section>
<section id="photos"><h2>Visual references</h2><p class="sub">Codex located these four file pages. I checked the displayed thumbnails against the captions. Tap a photograph to inspect the original and its credit. Web previews need an internet connection.</p>
<div class="photos">{photos}</div><p class="sub">These photographs are unmodified reference previews. Personal releases are unverified. No photo has been cleared for the final reel.</p></section>
<section class="key"><small>Editorial review &nbsp; / &nbsp; Two claims to check</small><div class="columns"><div><a href="#beat2"><b>00:07.6 &nbsp; Undivided attention →</b></a><p>The study of solo mothers assessed relationships and adjustment. It did not ask whether a child knew they had a caregiver’s undivided attention. {refs(['S1'])}</p></div><div><a href="#beat5"><b>00:26.4 &nbsp; Self-blame →</b></a><p>The closest study involved 11–12-year-olds exposed to conflict between parents. Avoid using it to predict a young child’s thoughts from an uneven division of tasks. {refs(['S4'])}</p></div></div></section>
<section id="script"><div class="row"><h2>Script and shot notes</h2><button id="expand">Open all</button></div><p class="sub">Vimal at 1×, Navnidhi at 1.3×. The original dialogue is unchanged. Each row opens the evidence, limits and suggested visual. Times come from the saved word timings, rounded to 0.1 s.</p>
<div class="group">{beats}</div></section>
<section id="sources"><h2>Evidence and limits</h2><p class="sub">Coverage labels reflect what Codex reported reading. Each finding includes its scope. The reference numbers link back here from the script.</p>
<div class="papers">{papers}</div></section>
<section id="archive"><h2>Existing Parentology clips</h2><p class="sub">Separate archive review. Codex received titles and durations only. The following suggestions come from inspecting the local previews. Play the files here on this computer. Confirm reuse permissions before publishing.</p><div class="photos archive">{clips}</div></section>
<section class="method"><h2>What this test covered</h2><p>One Codex CLI research session with live web search, completed in {run['seconds']:.0f} seconds. The session used no Director context, external agent, account API key or media generation. The Research Agent read captions and file metadata. I verified the links and inspected the web previews separately. The graphic directions are suggestions only.</p><p>All eight dialogue sections have a research assessment and a visual direction. The two unverified claims deserve editorial review. No source here shows that children must receive precisely equal time from each parent.</p>
<details><summary>Research gaps</summary><ul>{''.join('<li>'+h(x)+'</li>' for x in d['gaps'][:4])}</ul></details>
<details><summary>Research prompt</summary><pre>{h(Path(__file__).with_name('research.md').read_text(encoding='utf8'))}</pre></details>
<div class="row"><a href="response.txt" target="_blank">Raw agent response ↗</a><a href="#top">Back to top ↑</a></div></section></main>
<script>
const list=[...document.querySelectorAll('details.beat')],expand=document.getElementById('expand');
function setLabel(){{expand.textContent=list.every(x=>x.open)?'Collapse all':'Open all'}}
expand.onclick=()=>{{let open=!list.every(x=>x.open);list.forEach(x=>x.open=open);setLabel()}};
list.forEach(x=>x.ontoggle=setLabel);
function jump(){{let target=document.getElementById(location.hash.slice(1));if(target?.classList.contains('beat'))target.open=true}}
window.addEventListener('hashchange',jump);jump();
document.querySelectorAll('video').forEach(v=>v.onplay=()=>document.querySelectorAll('video').forEach(o=>{{if(o!==v)o.pause()}}));
document.querySelectorAll('img').forEach(img=>{{const fail=()=>{{img.hidden=true;img.parentElement.classList.add('offline')}};img.onerror=fail;if(img.complete&&!img.naturalWidth)fail()}});
</script></body></html>'''
(OUT/'index.html').write_text(page,encoding='utf8')
print(evidence_counts)

