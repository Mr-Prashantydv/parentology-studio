"""Read-only Research entry point for Director requests. No provider clients."""
import json
import math
import re
from urllib.parse import urlsplit
from .discovery import ROOT, load, plan
from .reel_report import rows

SAVED=ROOT/'data/research-review'
VERDICTS={'supported','partial','unverified','interpretation','question'}


def require(ok,reason):
    if not ok:raise ValueError(reason)


def saved_brief():
    return json.loads(load(SAVED/'brief.json'))


def align(turns,sections):
    """Rebuild the episode timeline from the Director's recordings, preserving section boundaries."""
    words=[]
    total=0
    for turn in turns:
        stamps=turn['words']
        require(turn['text'].split()==[w['word'] for w in stamps],'Timed dialogue mismatch')
        speed=turn['speed']
        require(.5<=speed<=2 and math.isfinite(turn['duration']) and turn['duration']>0,'Invalid recording timing')
        previous=-1
        for w in stamps:
            require(0<=w['start']<w['end']<=turn['duration']+.01 and w['start']>=previous,'Invalid word timing')
            previous=w['start']
            words.append((w['word'],round(total+w['start']/speed,2),turn['speaker']))
        total+=round(turn['duration']*30/speed)/30
    beats=[]
    cursor=0
    for number,section in enumerate(sections,1):
        end=cursor+len(section['dialogue'].split())
        part=words[cursor:end]
        require(part and len(part)==end-cursor and len({w[2] for w in part})==1,'Section crosses speakers')
        beats.append(dict(beat=number,speaker=part[0][2],start=part[0][1],
                          end=words[end][1] if end<len(words) else round(total,2),
                          dialogue=' '.join(w[0] for w in part)))
        cursor=end
    require(cursor==len(words) and beats==sections,'Saved research does not match the script, speakers or timing')
    return beats,[(w,t) for w,t,_ in words]


def public_link(url):
    if not isinstance(url,str) or any(c.isspace() for c in url):return False
    p=urlsplit(url)
    return p.scheme=='https' and bool(p.hostname) and not p.username and not p.password


def validate_dossier(dossier,beats,local_clips):
    ids=[r['id'] for r in dossier['sources']]
    require(ids and len(ids)==len(set(ids)) and all(re.fullmatch('S[0-9]+',s) for s in ids),'Invalid source IDs')
    for row in dossier['sources']+dossier['visuals']:
        require(public_link(row['url']),'Unsafe reference URL')
    options={'HOST','GRAPHIC'}|{x['id'] for x in dossier['visuals']+local_clips}
    numbers=[b['beat'] for b in beats]
    for key in ('claims','shots'):
        require([v['beat'] for v in dossier[key]]==numbers,'Missing or repeated '+key)
    for c,s in zip(dossier['claims'],dossier['shots']):
        require(c['verdict'] in VERDICTS and set(c['sources'])<=set(ids),'Invalid verdict or source reference')
        require(c['verdict'] not in ('supported','partial') or c['sources'],'Evidence missing for claim')
        require(s['choice'] in options,'Unknown shot reference')


def saved_research(request,brief):
    summary=json.loads(load(SAVED/'summary.json'))
    require(summary['exit']==0 and not set(summary['items'])-{'web_search','agent_message'},'Invalid saved research run')
    require(brief==saved_brief(),'Saved research belongs to a different episode')
    return json.loads(load(SAVED/'response.txt'))


def research(request,directory,*,reader=saved_research,visual_run=None):
    require(request['route']=='research' and request['allow_generation'] is False,'Invalid research request')
    brief=request['episode']
    beats,words=align(request['turns'],brief['beats'])
    # A verbatim quote can span adjacent beats. Resolve offsets before consulting sources.
    quote=' '.join(request['quote'].split())
    speech=' '.join(b['dialogue'] for b in beats)
    start=speech.find(quote)
    require(quote and start>=0 and speech.count(quote)==1,'Director quote missing or ambiguous')
    priority=[]
    offset=0
    for b in beats:
        end=offset+len(b['dialogue'])
        if offset<start+len(quote) and end>start:priority.append(b['beat'])
        offset=end+1
    dossier=reader(request,brief)
    validate_dossier(dossier,beats,brief['local_clips'])
    if visual_run is None:
        from .automate import portrait_run
        visual_run=portrait_run
    visuals=visual_run(beats,words,directory)
    intents=plan(beats,words)
    require(visuals['beats']==beats and visuals['intents']==intents,'Visual results belong to a different timeline')
    clips,picks=rows(visuals)
    require(len({r['url'] for r in clips})==len(clips),'Duplicate source in shortlist')
    require(len({r['id'] for r in clips})==len(clips),'Duplicate clip ID')
    for r in clips:
        require(r['match'] in intents and all(r[k]==v for k,v in intents[r['match']].items()),'Clip outside its cue')
    sections=[]
    for b,claim,shot in zip(beats,dossier['claims'],dossier['shots']):
        cues=[]
        for key,info in intents.items():
            if info['beat']!=b['beat']:continue
            matches=[r for r in clips if r['match']==key]
            best=next((r['id'] for r in matches if r['id'] in picks),None)
            cues.append(dict(key=key,**info,pick=best,options=[r['id'] for r in matches]))
        sections.append(dict(**b,priority=b['beat'] in priority,claim=claim,shot=shot,cues=cues))
    return dict(request_id=request['id'],brief=request['brief'],quote=quote,priority=priority,
                sections=sections,summary=dossier['summary'],sources=dossier['sources'],
                references=dossier['visuals'],gaps=dossier['gaps'],vision=visuals['vision_model'],
                model_attempts=visuals['model_attempts'],clip_count=len(clips),
                frames=sum(len(r.get('sample_times',[])) for r in visuals['items'])),visuals

