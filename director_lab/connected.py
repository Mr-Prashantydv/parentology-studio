"""Director → Research → Director review. This runner cannot dispatch production."""
from datetime import datetime,timezone
from pathlib import Path
import json
from .cases import HOME, OUT, fingerprint, inputs
from .checks import dialogue, review
from .intake import intake
from research_lab.handoff import align, require, research, saved_brief, saved_research, validate_dossier
from research_lab.discovery import load, plan

DIRECTORY=HOME/'data/director-research'


def read(path):
    return json.loads(load(path))


def write(path,obj):
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')
    temp.replace(path)


def saved_director(case):
    trial=read(OUT/'result.json')
    require(trial['script']==fingerprint(inputs()) and trial['prompt']==fingerprint(load(Path(__file__).with_name('prompt.md'))),
            'Saved Director inputs or prompt changed')
    rows=[r for r in trial['rows'] if r['case']==case]
    decisions=[d for d in read(OUT/'response.txt')['decisions'] if d['id']==case['id']]
    require(len(rows)==1 and decisions==[rows[0]['decision']],'Missing or inconsistent Director response')
    return decisions[0]


def prepare(raw,project,case,episode,*,director=saved_director):
    parsed=intake(raw)
    require(parsed['next']=='research' and not parsed['clarifications'],'Clarify the script before routing')
    turns=parsed['turns']
    require([(t['speaker'],t['text'].split()) for t in turns]==[(s,text.split()) for s,text in dialogue(case['script'])],
            'Director case differs from submitted dialogue')
    require(len(turns)==len(project['turns']),'Changed recording count')
    timed=[]
    for given,t in zip(turns,project['turns']):
        require((given['speaker'],given['speed'],given['text'].split())==(t['speaker'],t['speed'],t['text'].split()),
                'Recording, speaker or pacing changed')
        file=Path(t['file'])
        require(file.name==t['file'] and (HOME/'data/media'/file).is_file(),'Missing presenter recording')
        timed.append(dict(speaker=given['speaker'],text=given['text'],speed=given['speed'],
                          recording=file.stem.lower(),duration=t['duration'],words=t['words']))
    align(timed,episode['beats'])
    d=director(case)
    validation=review(case,d)
    require(validation['status']=='plan only' and d['next']=='research','Director did not release a valid research plan')
    require(d['speeds']==[t['speed'] for t in timed] and d['speakers']==[t['speaker'] for t in timed],
            'Director changed delivery')
    require(sorted(d['reuse'])==sorted(t['recording'] for t in timed),'Director changed recording selection')
    payload=dict(project=project['id'],script=parsed['script'],route=d['next'],brief=d['brief'],quote=d['evidence'],
                 reuse=d['reuse'],turns=timed,episode=episode,allow_generation=False)
    return dict(id=fingerprint(payload),**payload)


def receive(request,result):
    require(request['id']==fingerprint({k:v for k,v in request.items() if k!='id'}),'Director request was modified')
    require(result['request_id']==request['id'] and result['brief']==request['brief'] and
            result['quote']==' '.join(request['quote'].split()),'Research response does not match Director request')
    beats,words=align(request['turns'],request['episode']['beats'])
    sections=result['sections']
    require([{k:s[k] for k in ('beat','dialogue','speaker','start','end')} for s in sections]==beats,
            'Research changed the timed script')
    require(result['priority'] and [s['beat'] for s in sections if s['priority']]==result['priority'] and
            result['quote'] in ' '.join(s['dialogue'] for s in sections if s['priority']),'Research missed Director quote')
    validate_dossier(dict(sources=result['sources'],visuals=result['references'],claims=[s['claim'] for s in sections],
                          shots=[s['shot'] for s in sections]),beats,request['episode']['local_clips'])
    for s in sections:
        require(s['claim']['beat']==s['beat']==s['shot']['beat'],'Research claim or shot out of order')
        for c in s['cues']:
            require(c['beat']==s['beat'] and (c['pick'] in c['options'] if c['options'] else c['pick'] is None),
                    'Unexpected cue or clip assignment')
    cues=[c for s in sections for c in s['cues']]
    options=[clip for c in cues for clip in c['options']]
    require(len(set(options))==len(options)==result['clip_count'],'Duplicated or missing clip')
    require(len(cues)==len(set(c['key'] for c in cues)) and
            {c['key']:{k:c[k] for k in ('label','beat','cue')} for c in cues}==plan(beats,words),
            'Research omitted or changed a cue')
    flags=[s['beat'] for s in sections if s['claim']['verdict']=='unverified']
    missing=[c['key'] for c in cues if not c['pick']]
    return dict(request_id=request['id'],status='editorial review' if flags or missing else 'review ready',
                priority=result['priority'],unverified=flags,missing=missing,covered=len(cues)-len(missing),
                cue_count=len(cues),word_count=len(words),seconds=beats[-1]['end'],recordings=request['reuse'],
                shots_applied=0,execute=False)


def connect(raw,project,case,episode,directory,*,director,reader,visual_run=None):
    started=datetime.now(timezone.utc)
    request=prepare(raw,project,case,episode,director=director)
    directory.mkdir(parents=True,exist_ok=True)
    write(directory/'handoff.json',request)
    print('Director routed to research. Recordings:',request['reuse'],flush=True)
    result,visuals=research(request,directory,reader=reader,visual_run=visual_run)
    note=receive(request,result)
    note.update(started=started.isoformat(),ended=datetime.now(timezone.utc).isoformat(),
                result_id=fingerprint(result),visual_id=fingerprint(visuals),
                director_mode='saved' if director is saved_director else 'fresh',
                research_mode='saved' if reader is saved_research else 'fresh')
    write(directory/'research.json',result)
    write(directory/'review.json',note)
    print('Director received research:',note,flush=True)
    return request,result,visuals,note


def run(directory=DIRECTORY,*,director=saved_director,reader=saved_research,visual_run=None):
    project=read(HOME/'data/projects/shared.json')
    raw=load(HOME/'data/media/original-script.md')
    require(project['id']=='shared','Unexpected episode')
    return connect(raw,project,inputs()[0],saved_brief(),directory,
                   director=director,reader=reader,visual_run=visual_run)


def report(directory=DIRECTORY):
    from research_lab.reel_report import build
    from .connected_report import render
    request,result,visuals,note=[read(directory/name) for name in ('handoff.json','research.json','results.json','review.json')]
    require(note['result_id']==fingerprint(result) and note['visual_id']==fingerprint(visuals) and
            all(note[k]==v for k,v in receive(request,result).items()),'Review no longer matches results')
    build(visuals,directory,connected=True)
    render(directory,request,result,visuals,note)


if __name__=='__main__':
    run()
    report()

