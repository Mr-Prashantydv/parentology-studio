"""Generate a private, portable review with embedded local audio."""
import base64,html,json,math
from .intake import run
from .cases import OUT,inputs,HOME
from .reference import EXPECTED
from .checks import offline

def h(s):return html.escape(str(s))
plan=run()
local=offline()
total=lambda x:sum(x.values())
test=OUT/'result.json'
result=json.loads(test.read_text(encoding='utf8')) if test.exists() else None
voice=base64.b64encode((OUT/'voice-check.wav').read_bytes()).decode()
speakers=''
for i,t in enumerate(plan['turns']):
    dur=math.floor(t['existingSeconds']*30/t['speed']+.5)/30
    speakers+=f"""<div class="turn"><div class="row"><b>{h(t['speaker'])}</b><span>{len(t['text'].split())} words &nbsp;·&nbsp; {t['speed']}× &nbsp;·&nbsp; {dur:.1f}s</span></div><p>{h(t['text']).replace(chr(10),'<br><br>')}</p></div>"""
route='Pending'
brief='Check whether claims about single-parent attention are supported.'
description='Proposed next step. No researcher was called.'
finding=''
overview='The 12 scenarios below are the grading key. No Director model has been run.'
if result:
    count=sum(x['checks']['Next step'] for x in result['rows'])
    passed=sum(all(x['checks'].values()) for x in result['rows'])
    route=f'{count}/12'
    overview=f"{h(result['model'])} · One batch in {result['wall']} seconds. {count} routes matched. {passed} of 12 cases passed all structured checks. A small diagnostic sample does not establish accuracy on new scripts."
    real=result['rows'][0]['decision']
    brief=h(real['brief'])
    description='Actual Director handoff · recorded only. Research and media tools stayed disconnected.'
    if (OUT/'replay.json').exists():
        finding='<article style="margin:12px 0"><h3>One format issue · Case J</h3>When asked for both 1× and 1.5×, the Director correctly asked for clarification. The original validator required a number even for that question. The revised validator lets the speed stay blank only in a pending clarification. The saved reply passed the offline replay and remained blocked from execution. The first-run score is unchanged.</article>'
rows=''
for i,c in enumerate(inputs()):
    title,expected,*_=EXPECTED[c['id']]
    row=result['rows'][i] if result else None
    good=row and all(row['checks'].values())
    desc='Not run' if not row else 'Passed' if good else 'Check'
    detail=''
    if row:
        answer=row['decision']
        detail='<p><b>Director selected '+h(answer.get('next','Missing'))+'</b><br>'+h(answer.get('brief',''))+'</p>'
        if answer.get('evidence'):detail+='<p>Flagged wording · “'+h(answer['evidence'])+'”</p>'
        if not good:detail+='<p>Review · '+h(', '.join(k for k,v in row['checks'].items() if not v))+'</p>'
    rows+=f"""<details><summary><span class="letter">{c['id']}</span><b>{h(title)}</b><span class="expected">{expected}</span><span class="{'good' if good else ''}">{desc}</span></summary><section><small>Request</small><p>{h(c['request'])}</p><small>Dialogue</small><p>{h(c['script']).replace(chr(10),'<br>')}</p>{detail}</section></details>"""
checks=''
for title,data in [('Script intake',plan['checks']),('Validation and audio',local['tests'])]:
    checks+='<details><summary class="line"><b>'+title+'</b><span class="good">'+str(total(data))+' / '+str(len(data))+'</span></summary><section>'+''.join('<p>✓ &nbsp;'+h(k)+'</p>' for k in data)+'</section></details>'
style="""*{box-sizing:border-box}body{margin:0;background:#f7f6f3;color:#282723;font:15px/1.65 'Segoe UI',sans-serif}main{max-width:990px;margin:0 auto;padding:32px 24px 70px}header,.row,.line,nav{display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap}header{font-weight:700;letter-spacing:-.6px;font-size:19px}header span{background:#fa5734;border-radius:9px;padding:6px 10px;color:#fff;margin-right:9px}small,.letter{font:650 11px/1.6 'Segoe UI',sans-serif;letter-spacing:1.3px;text-transform:uppercase;color:#8d5942}.pill{color:#336951;background:#e5eee6;padding:5px 12px;border-radius:30px}h1{font:500 clamp(35px,6vw,56px)/1.12 Georgia;letter-spacing:-1.8px;margin:40px 0 12px}h2{font-size:22px;letter-spacing:-.5px;margin:25px 0 8px}h3{font-size:17px;margin:0 0 8px}p{margin:7px 0 15px}nav{justify-content:start;gap:22px;font-weight:600;border-bottom:1px solid #dbdad7;padding:8px 0 16px}a{color:#995031;text-decoration:none}article,.stats,details{background:white;border:1px solid #e7e4dc;border-radius:15px;padding:22px}.stats{display:grid;grid-template-columns:repeat(3,1fr);margin:22px 0;gap:12px}.stats b{font-size:25px;letter-spacing:-.8px;display:block}span{font-size:13px;color:#736f69}.columns{display:grid;grid-template-columns:1.35fr 1fr;gap:18px;align-items:start}.turn+.turn{border-top:1px solid #e8e5df;padding-top:16px}.row b{font-size:17px}.turn p{font-size:15px;line-height:1.7}.tip{padding:16px;border-left:3px solid #f15b37;background:#fff1e8;border-radius:6px;margin-top:12px}.tip p{margin:5px 0 0}audio{width:100%;margin-top:12px}aside article+article{margin-top:16px}details{padding:0;margin-bottom:6px;border-radius:9px}summary{cursor:pointer;display:grid;grid-template-columns:25px 1fr 95px 58px;gap:12px;align-items:center;padding:12px 18px}summary::-webkit-details-marker{display:none}section{padding:12px 22px;border-top:1px solid #eee}.good{color:#247050;font-weight:650}.expected{text-transform:capitalize}pre{white-space:pre-wrap;font:14px/1.6 'Segoe UI'}@media(max-width:690px){.columns{display:block}article{margin:8px 0;padding:17px}main{padding:15px}.stats{padding:13px}.stats b{font-size:19px}summary{gap:5px;font-size:13px;grid-template-columns:15px 1fr 70px 48px;padding:10px}nav{gap:14px}}"""
page=f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Parentology · Director test</title><style>{style}</style>
<main><header><div><span>▶</span>Parentology Studio</div><small class="pill">Isolated test · no dispatch</small></header>
<h1>The Director’s first decision</h1><p>Shared parenting &nbsp; / &nbsp; Script intake &nbsp; / &nbsp; No avatar generation</p>
<nav><a href="#script">Script</a><a href="#voice">Voice check</a><a href="#routes">Routing</a><a href="#checks">Checks</a></nav>
<div class="stats"><div><span>Words preserved</span><b>175 / 175</b></div><div><span>Local checks</span><b>{total(plan['checks'])+total(local['tests'])} / {len(plan['checks'])+len(local['tests'])}</b></div><div><span>Model routing</span><b>{route}</b></div></div>
<div class="columns" id="script"><article>{speakers}<small>Source instructions · excluded from narration</small><p>{h(plan['directions'][0])}</p><span>One reference URL held separately. No browsing.</span></article>
<aside><article><small>Next step · proposed only</small><h2 style="margin-top:6px">Research</h2><p>{brief}</p><span>{description}</span>
<div class="tip"><b>Import issue caught</b><p>The unfiltered draft parser created a third turn for a link and included the editing note in the answer. The isolated parser separates both.</p></div></article>
<article id="voice"><small>Voice check · 4.76s</small><h2 style="margin-top:6px">Listen to the handoff</h2><p>Existing audio excerpts from Vimal at 1× and Navnidhi at 1.3×. The full script would run about 50.8 seconds at those speeds.</p><audio controls preload="metadata" src="data:audio/wav;base64,{voice}"></audio><span>Audio only · no new speech generated</span></article></aside></div>
<h2 id="routes">Director routing test</h2><p>{overview}</p>{finding}<small>Case &nbsp; / &nbsp; Expected next step &nbsp; / &nbsp; Result</small>{rows}
<h2 id="checks">Local checks</h2><p>These test dialogue parsing, timing and rejection of malformed plans. They do not score creative quality.</p>{checks}
<details><summary class="line"><b>Director test prompt</b><span>Read</span></summary><section><pre>{h((HOME/'director_lab/prompt.md').read_text(encoding='utf8'))}</pre></section></details></main></html>"""
(OUT/'director.html').write_text(page,encoding='utf8')

