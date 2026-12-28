"""Prepare a text-only view of an incoming or saved Director review. Never run Research here."""
import math
from pathlib import Path
from director_lab.connected import HOME,read,load,receive,fingerprint
from research_lab.handoff import require
from research_lab.reel_report import rows

SOURCE=HOME/'data/director-research-live'
OUT=HOME/'data/creative-storyboard'
HERE=Path(__file__).parent
FPS=30


def frame(seconds):
    # Match Math.round on the nonnegative times in src/Reel.jsx.
    return math.floor(seconds*FPS+.5)


def read_episode(directory=SOURCE):
    request,result,visuals,review=[read(directory/f) for f in ('handoff.json','research.json','results.json','review.json')]
    return checked_episode(request,result,visuals,review,read(HOME/'data/projects/shared.json'),
                           load(HOME/'data/media/original-script.md'),directory)


def checked_episode(request,result,visuals,review,project,raw,directory=SOURCE):
    require(review['result_id']==fingerprint(result) and review['visual_id']==fingerprint(visuals),
            'Review fingerprints do not match the saved research')
    require(all(review[k]==value for k,value in receive(request,result).items()),'Incomplete Director review')
    require(request['project']=='shared' and request['allow_generation'] is False and review['execute'] is False,
            'Expected a review-only Shared Parenting handoff')
    require(fingerprint(raw)==request['script'],'Original script changed')
    require(project['id']==request['project'] and len(project['turns'])==len(request['turns']),'Project differs from handoff')
    require(visuals['beats']==request['episode']['beats'],'Visual research for another script')
    hosts={}
    words=[]
    timeline=0
    for t,s in zip(project['turns'],request['turns']):
        require(t['text'].split()==s['text'].split() and all(t[k]==s[k] for k in ('speaker','duration','speed','words')),
                'Changed voice, timing or wording')
        file=Path(t['file'])
        key='host:'+s['recording']
        require(t['file']==file.name and file.stem.lower()==s['recording'] and file.suffix=='.mp4'
                and (HOME/'data/media'/file).is_file(),'Recording mismatch')
        require(t['thumb']==file.stem+'.thumb.jpg' and (HOME/'data/media'/t['thumb']).is_file(),'Missing host thumbnail')
        end=timeline+frame(t['duration']/t['speed'])
        hosts[key]=dict(id=key,speaker=s['speaker'],speed=s['speed'],start=timeline,stop=end,
                        preview='../media/'+t['file'],poster='../media/'+t['thumb'],duration=t['duration'])
        for w in s['words']:
            start=timeline+frame(w['start']/s['speed'])
            require((not words or start>words[-1]['at']) and start<end,'Invalid word boundary')
            words.append(dict(id=len(words)+1,word=w['word'],at=start,host=key))
        timeline=end
    require(words[0]['at']==0 and len(words)==review['word_count'] and timeline==frame(review['seconds']),
            'Incomplete original transcript')
    return dict(project=project,request=request,result=result,visuals=visuals,review=review,
                hosts=hosts,words=words,total=timeline,source=directory)


def get_visual_options(data):
    clips,_=rows(data['visuals'])
    by_id={a['id']:a for a in clips}
    options={}
    for section in data['result']['sections']:
        for cue in section['cues']:
            for ref in cue['options']:
                r=by_id.get(ref)
                require(r and r['match']==cue['key'] and r['beat']==section['beat'] and r['cue']==cue['cue']
                        and r['strongest_sample'] in r['sample_times'] and r['check']['seconds']>0,
                        'Invalid or held asset in shortlist')
                key='clip:'+ref
                options[key]=dict(id=key,beat=r['beat'],cue=cue['key'],title=r['title'].strip(),publisher=r['publisher'],
                                  seconds=r['check']['seconds'],sample=r['strongest_sample'],preferred=ref==cue['pick'],
                                  rights=r['rights'],poster=r['poster'],preview=r['preview'],url=r['url'],
                                  acquisition='verify archive rights' if r['preview'].startswith('../') else 'check rights and obtain source')
    require(len(options)==len(clips)==data['result']['clip_count'],'Inconsistent candidate list')
    return options


def read_evidence(data):
    cursor=0
    beats=[]
    words=data['words']
    for s in data['result']['sections']:
        count=len(s['dialogue'].split())
        part=words[cursor:cursor+count]
        cursor+=count
        stop=words[cursor]['at'] if cursor<len(words) else data['total']
        require(part and s['dialogue'].split()==[w['word'] for w in part] and len({w['host'] for w in part})==1,
                'Mismatched section transcript')
        host=data['hosts'][part[0]['host']]
        require(host['speaker']==s['speaker'] and abs(part[0]['at']-frame(s['start']))<=1 and abs(stop-frame(s['end']))<=1,
                'Research no longer aligns with recording')
        cues=[dict(key=c['key'],label=c['label'],at=c['cue']) for c in s['cues']]
        beats.append(dict(beat=s['beat'],speaker=s['speaker'],host=host['id'],first_word=part[0]['id'],last_word=part[-1]['id'],
                          start=part[0]['at'],stop=stop,dialogue=s['dialogue'],cues=cues,verdict=s['claim']['verdict'],
                          caution=s['claim']['caution'],sources=s['claim']['sources'],direction=s['shot']['direction'],
                          host_only=s['shot']['choice']=='HOST',sensitive=s['claim']['verdict']=='unverified'))
    require(cursor==len(words),'Unassigned words in episode')
    return beats


def get_edit_notes(project):
    notes=[]
    for n in project.get('notes',[]):
        if n.get('done') or not n.get('text'):continue
        for i,t in enumerate(project['turns']):
            if t['id']==n.get('turn'):
                notes.append(dict(turn=i+1,at_source_second=n.get('at'),note=n['text'][:400]))
    return notes


def read_style_history(project):
    # Only use manually recorded preferences for this project. No inferred engagement.
    keys=('rate','style','motion','accent')
    recent=[{k:m[k] for k in keys if k in m} for m in project.get('metrics',[])
            if type(m.get('rate')) in (int,float) and 0<=m['rate']<=100]
    return dict(current={k:project.get(k) for k in ('style','motion','accent')},past=recent[-5:])


def prepare(directory=SOURCE):
    return creative_input(read_episode(directory))


def creative_input(d):
    d['assets']=get_visual_options(d)
    d['beats']=read_evidence(d)
    result=d['result']
    payload=dict(fps=FPS,frames=d['total'],format='9:16',brief=d['request']['brief'],summary=result['summary'],
                 review_flags=d['review']['unverified'],style=read_style_history(d['project']),
                 notes=get_edit_notes(d['project']),beats=[],available_clips=[])
    for b in d['beats']:
        words=d['words'][b['first_word']-1:b['last_word']]
        payload['beats'].append({**{k:v for k,v in b.items() if k!='dialogue'},
                'numbered_words':' '.join(str(w['id'])+'='+w['word'] for w in words),
                'word_start_frames':[w['at'] for w in words],
                'speed':d['hosts'][b['host']]['speed']})
    for a in d['assets'].values():
        payload['available_clips'].append({k:a[k] for k in ('id','beat','cue','title','seconds','preferred','acquisition')})
    payload['held_titles']=[a['title'] for a in d['visuals']['items'] if 'hold' in a and a.get('publisher')=='Parentology archive']
    payload['request_id']=fingerprint([d['review']['request_id'],d['review']['result_id'],d['review']['visual_id'],payload])[:20]
    d['payload']=payload
    return d

