"""Build a local Director review from one completed handoff."""
import json
from research_lab.discovery import ROOT,load
from research_lab.gallery import h,link,stamp
from research_lab.reel_report import rows,card
from research_lab.free_sources import ARCHIVE
from research_lab.handoff import require

HERE=ROOT/'research_lab'

ALTERNATE_READINGS={
    'https://openresearch-repository.anu.edu.au/bitstream/1885/242587/8/Long%20hours%20and%20longings%20revised.pdf':
        ('https://www.econstor.eu/bitstream/10419/208386/1/Full-text-article-Strazdins-et-al-Long-hours-and.pdf','Read the paper at EconStor'),
    'https://academic.oup.com/chidev/article-abstract/74/4/1176/8276321':
        ('https://orca.cardiff.ac.uk/id/eprint/3314/','Read the abstract at Cardiff University'),
}

def reading_link(s):
    alternate=ALTERNATE_READINGS.get(s['url'])
    return f'<p class="limit">{link(*alternate)}</p>' if alternate else ''


def render(directory,request,result,visuals,note):
    sections=result['sections']
    clips,picks=rows(visuals)
    chosen={r['id']:r for r in clips if r['id'] in picks}
    require(set(chosen)=={c['pick'] for s in sections for c in s['cues'] if c['pick']},'Review and clip picks differ')
    require(visuals['beats']==request['episode']['beats'],'Different clip timeline')
    styles=load(HERE/'gallery.css')+load(HERE/'reels.css')+load(ROOT/'director_lab/connected.css')
    sources=''.join(f"""<article id="{h(s['id'])}"><small>{h(s['id'])} · {h(s['year'])} · {h(s['read'])}</small>
        <h3>{link(s['url'],s['title'])}</h3><p>{h(s['finding'])}</p><p class="limit">{h(s['limit'])}</p>{reading_link(s)}</article>"""
        for s in result['sources'])
    def refs(claim):
        return ''.join(f'<a href="#{h(s)}">{h(s)}</a>' for s in claim['sources'])
    flags=''
    evidence=''
    local={clip['id']:clip for clip in request['episode']['local_clips']}
    for s in sections:
        c=s['claim']
        n=s['beat']
        if n in note['unverified']:
            tag='Director’s question' if s['priority'] else 'Research flag'
            flags+=f"""<article><small>{tag} · {stamp(s['start'])}</small>
            <h3><a href="#line-{n}">“{h(s['dialogue'])}” ↓</a></h3>
            <p>{h(c['caution'])}</p><div class="refs">{refs(c)}</div></article>"""
        related=''.join(f'<a href="#{h(q["pick"])}">{h(q["label"])} · {stamp(q["cue"])}</a>'
                         for q in s['cues'] if q['pick'])
        caution=''
        asset=local.get(s['shot']['choice'])
        if asset:
            matches=[a for a in visuals['items'] if a.get('publisher')==ARCHIVE and a['title']==asset['title']]
            if len(matches)!=1 or 'hold' in matches[0] or matches[0].get('beat')!=n:
                reason=matches[0].get('hold') if len(matches)==1 else ''
                caution=f'<p class="limit"><b>Held for review · {h(asset["title"])}</b> — {h(reason or "No verified match for this section")}.</p>'
        evidence+=f"""<article class="beat" id="line-{n}"><div><b>{h(s['speaker'])}</b>
        <time>{stamp(s['start'])} – {stamp(s['end'])}</time><span class="verdict {c['verdict']}">{h(c['verdict'])}</span></div>
        <div><blockquote>{h(s['dialogue'])}</blockquote><p>{h(c['evidence'])}</p><p class="limit">{h(c['caution'])}</p>
        {caution}<div class="refs">{refs(c)}{related}</div>
        <details><summary>Suggested visual direction · {h(s['shot']['choice'])}</summary><p>{h(s['shot']['direction'])}</p><p class="limit">{h(s['shot']['why'])}</p></details></div></article>"""
    media=''.join(card(r,True,anchor='line-'+str(r['beat']))
                  for r in chosen.values())
    pacing=' &nbsp; · &nbsp; '.join(f"{h(t['speaker'])} {t['speed']:g}×" for t in request['turns'])
    mode='Saved Codex responses' if note['director_mode']==note['research_mode']=='saved' else 'New Codex responses'
    receipt=''
    if note['director_mode']==note['research_mode']=='fresh' and (directory/'audit.json').is_file():
        audit=json.loads(load(directory/'audit.json'))
        require(all(item['passed'] for item in audit['checks']),'Review live session checks')
        director,research=audit['sessions']
        mode='Live Codex CLI'
        receipt=f"""<p>Director {director['seconds']:.1f}s · Research {research['seconds']:.1f}s · {audit['web_actions']} web actions.
        The Director passed its brief and priority quote to Research. Python checked the reply against the timed script.
        <a href="audit.json">View the session checks</a></p>"""
    focus=' · '.join(f'<a href="#line-{i}">Section {i}</a>' for i in result['priority'])
    stills=''.join(f'<li>{h(v["id"])} · {link(v["url"],v["title"])} · {h(v["creator"])} · {h(v["rights"])}<p>{h(v["depiction"])} {h(v["basis"])}</p></li>' for v in result['references'])
    extras=f'<details><summary>Image references ({len(result["references"])})</summary><ul>{stills}</ul></details>' if stills else ''
    if result['gaps']:
        extras+='<details><summary>Research gaps and limitations</summary><ul>'+''.join(f'<li>{h(g)}</li>' for g in result['gaps'])+'</ul></details>'
    context=''
    if (ROOT/'data/visual-auto/index.html').exists():
        context='<a href="../visual-auto/index.html#news">Earlier news references</a> · '
    page=f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file: https://assets.mixkit.co https://thumb.wikimedia.org https://upload.wikimedia.org; media-src file: https://assets.mixkit.co https://upload.wikimedia.org; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
    <title>Shared parenting · Director review</title><style>{styles}</style></head>
    <body id="top"><header><nav><a class="brand" href="#top"><i></i>Parentology</a>
    <div><a href="#review">Review</a><a href="#clips">Clips</a><a href="#script">Script</a><a href="#sources">Sources</a></div></nav></header>
    <main><div class="intro"><div><small>Director → Research → Director review</small>
    <h1>Shared parenting</h1><p>{pacing} &nbsp; · &nbsp; {note['seconds']:.1f}s &nbsp; · &nbsp; {note['word_count']} words</p></div>
    <div class="totals"><a href="#review"><b>{len(note['unverified'])}</b>Unverified claims</a>
    <a href="#sources"><b>{len(result['sources'])}</b>Sources</a>
    <a href="#clips"><b>{note['covered']}/{note['cue_count']}</b>Visual cues</a></div></div>
    <section id="review"><div class="bar"><h2>Director’s brief</h2><small>{mode} · Local visual check</small></div>
    <p class="brief">{h(request['brief'])}</p>
    <div class="flags">{flags}</div>
    <details><summary>View the handoff and research summary</summary><div class="question">
    <small>Priority quote · {focus}</small><blockquote>{h(result['quote'])}</blockquote>
    <p>{h(result['summary'])}</p></div></details></section>
    <section id="clips"><div class="bar"><h2>Vertical B-roll</h2><a class="all" href="clips.html">Browse all {len(clips)} clips ↗</a></div>
    <p>One pick per covered cue. Use the timestamp to see its line. These are options for review. No cuts have been applied.</p>
    <div class="grid reels">{media}</div></section>
    <section id="script"><h2>Dialogue and evidence</h2><p>The original wording and speed are preserved. Each section includes its source limits and suggested treatment.</p>
    {evidence}</section><section id="sources"><h2>Research sources</h2>
    <p>Reading notes from the {note['research_mode']} research session. Footage and illustrations are separate from evidence.</p>
    <div class="papers">{sources}</div>{extras}</section>
    <footer><h2>Run details</h2>{receipt}<p>{mode}. {h(result['vision'])} checked {result['frames']} sampled frames.
    Both recordings remain unchanged. The workflow stopped at review. Check reuse rights before publication.</p>
    <p>{context}<a href="handoff.json">Director request</a> · <a href="research.json">Research reply</a> ·
    <a href="review.json">Director review</a> · <a href="#top">Back to top ↑</a></p></footer></main>
    <script>{load(HERE/'players.js')}</script></body></html>"""
    (directory/'index.html').write_text(page,encoding='utf8')
    print(directory/'index.html')

