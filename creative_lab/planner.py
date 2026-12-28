"""Convert model choices to a frame-accurate review, without applying any edits."""
from collections import Counter
import re
from .episode import FPS,require,fingerprint
from .session import SCHEMA


def check_structure(value,schema=SCHEMA):
    kind=schema['type']
    if kind=='object':
        require(type(value)==dict and value.keys()==schema['properties'].keys(),'Unexpected or missing response fields')
        for key,child in schema['properties'].items():check_structure(value[key],child)
    elif kind=='array':
        require(type(value)==list,'Expected a list')
        for child in value:check_structure(child,schema['items'])
    else:
        require(type(value)=={'string':str,'boolean':bool,'integer':int}[kind],'Incorrect response type')
        if 'enum' in schema:require(value in schema['enum'],'Invalid choice or execution request')
        if kind=='string':require(len(value)<=800 and '\x00' not in value,'Invalid text in plan')


def plan_captions(words,shots,emphasis):
    """Prefer phrase breaks, readable durations and intact highlights, using original timings."""
    text=[w['word'] for w in words]
    marks=emphasis.split()
    hot=set()
    for i in range(len(words)):
        if marks and [t.rstrip('.,?!:') for t in text[i:i+len(marks)]]==[t.rstrip('.,?!:') for t in marks]:
            hot.update(range(i,i+len(marks)))
    require(not marks or hot,'Highlight must consist of complete words')
    times=[w['at'] for w in words]+[shots[-1]['stop']]
    cuts={s['stop'] for s in shots}
    join_right={'uski','uske','uska','ek','mera','apni','aur','mere','aapki','apne','yeh','woh','sirf',
                'sab','chhoti','toh','wahan','jawab','bahut','ise','dhoondhne'}
    join_left={'ko','ka','ke','mein','pe','hoon','raha','karte','hi'}
    best={len(words):(0,[])}
    for i in reversed(range(len(words))):
        options=[]
        for j in range(i+1,min(i+7,len(words))+1):
            phrase=' '.join(text[i:j])
            if j>i+1 and len(phrase)>32:break
            delta=times[j]-times[i]
            score=1+abs(delta-40)/20+max(0,22-delta)*.5+abs(len(phrase)-22)/18
            if j in hot and j-1 in hot:score+=20
            if j<len(words) and text[j-1].lower() in join_right:score+=2.6
            if j<len(words) and text[j].lower().rstrip('.,:?!') in join_left:score+=1.6
            if j<len(words) and text[j].lower().rstrip('.,:?!') in ('hai','hain'):score+=4
            if j<len(words) and text[j].lower() in ('wahan','toh','ya','aur') and text[j-1].endswith(','):score-=2
            if j-1 in hot and j not in hot and j<len(words) and text[j].lower()=='ek':score-=3
            for k in range(i+1,j):
                if times[k] in cuts or text[k-1].endswith(('?',':','.','!','।')):score+=6
                elif text[k-1].endswith(','):score+=.55
            if text[j-1].endswith(','):score-=.35
            group=dict(first_word=words[i]['id'],last_word=words[j-1]['id'],start=times[i],stop=times[j],
                       text=phrase,highlight=[k-i for k in range(i,j) if k in hot])
            cost,tail=best[j]
            options.append((score+cost,[group,*tail]))
        best[i]=min(options,key=lambda p:p[0])
    return best[0][1]


def plan_explainer(insert):
    require(not insert['asset'] and insert['concept'].strip(),'Graphic needs a nonverbal concept without a source asset')
    return dict(kind='graphic',concept=insert['concept'],rights='Concept only',asset=None)


def source_window(asset,frames):
    # Sample near the strongest verified moment. Cutaway playback is native speed.
    available=int(asset['seconds']*FPS)
    require(frames<=available,'Cutaway longer than the original clip')
    start=min(available-frames,max(0,round(asset['sample']*FPS)-frames//2))
    return start,start+frames


def boundary(data,word_id):
    if word_id==len(data['words'])+1:return data['total']
    return data['words'][word_id-1]['at']


def span(data,beat,first,last):
    return dict(beat=beat['beat'],host=beat['host'],first_word=first,last_word=last,
                start=boundary(data,first),stop=boundary(data,last+1))


def build_shot_plan(data,beat,choice,used):
    plan=[]
    host=data['hosts'][beat['host']]
    cursor=beat['first_word']
    def presenter(last):
        if cursor<=last:
            plan.append(dict(**span(data,beat,cursor,last),kind='presenter',asset=beat['host'],
                             purpose=choice['direction'],rights='Existing presenter'))
    require(not beat['host_only'] or not choice['inserts'],'Research requires presenter for this line')
    for cut in choice['inserts']:
        first,last=cut['first_word'],cut['last_word']
        require(cursor<=first<=last<=beat['last_word'],'Overlapping, missing or out-of-section word reference')
        presenter(first-1)
        shot=span(data,beat,first,last)
        length=shot['stop']-shot['start']
        require(shot['start']>=host['start']+2*FPS,'Opening two seconds of a turn must stay clear')
        require(length>=FPS and cut['purpose'].strip(),'Insert too short or missing purpose')
        shot.update(purpose=cut['purpose'],fallback=beat['host'])
        if cut['kind']=='graphic':
            shot.update(plan_explainer(cut))
        else:
            asset=data['assets'].get(cut['asset'])
            require(asset and asset['beat']==beat['beat'] and not cut['concept'],'Unknown, held or misplaced clip')
            require(asset['id'] not in used,'Repeated stock asset')
            require(not beat['sensitive'] or asset['cue'] in ('time','question'),'Sensitive quote cannot illustrate a child')
            used.add(asset['id'])
            start,end=source_window(asset,length)
            shot.update(kind='cutaway',asset=asset['id'],source_in=start,source_out=end,rights=asset['acquisition'])
        plan.append(shot)
        cursor=last+1
    presenter(beat['last_word'])
    return plan


def validate_plan(data,panels):
    shots=[s for b in panels for s in b['shots']]
    captions=[c for b in panels for c in b['captions']]
    require([p['beat'] for p in panels]==[b['beat'] for b in data['beats']],'Incomplete storyboard')
    for seq in (shots,captions):
        frame=0
        word=1
        for item in seq:
            require(item['start']==frame and item['stop']>frame and item['first_word']==word
                    and item['last_word']>=word and item['stop']==boundary(data,item['last_word']+1),
                    'Gaps, overlap or retiming in the visual or caption track')
            word=item['last_word']+1
            frame=item['stop']
        require(frame==data['total'] and word==len(data['words'])+1,'Wrong duration or word count')
    require(' '.join(c['text'] for c in captions).split()==[w['word'] for w in data['words']],'Caption transcript changed')
    require(shots[0]['kind']==shots[-1]['kind']=='presenter','Open and close on the speakers')
    for s in shots:
        base=data['beats'][s['beat']-1]
        require(s['host']==base['host'] and base['start']<=s['start']<s['stop']<=base['stop'],'Speaker or beat mismatch')
    return dict(shot_count=len(shots),types=dict(Counter(s['kind'] for s in shots)),caption_count=len(captions),
                word_count=len(data['words']),frames=data['total'],fps=FPS)


def return_to_director(data,choices,mode):
    check_structure(choices)
    sent=data['payload']
    require(choices['execute'] is False and choices['request_id']==sent['request_id'],'Wrong request or attempted execution')
    require(sorted(choices['review_flags'])==sorted(sent['review_flags']),'Missing or altered editorial flag')
    require([x['beat'] for x in choices['beats']]==[x['beat'] for x in data['beats']],'Incomplete or reordered beat list')
    reasons={x['cue']:x['reason'] for x in choices['cue_decisions']}
    keys=[c['key'] for b in data['beats'] for c in b['cues']]
    require(len(reasons)==len(choices['cue_decisions'])==len(keys) and set(reasons)==set(keys)
            and all(x.strip() for x in reasons.values()),'Missing, duplicated or unsupported cue decision')
    used=set()
    panels=[]
    for beat,choice in zip(data['beats'],choices['beats']):
        require(all(choice[k].strip() for k in ('title','reason','direction')),'Incomplete editorial decision')
        emphasis=choice['emphasis'].strip()
        require(not emphasis or (emphasis in beat['dialogue'] and not re.search(r'\b(luxury|irritating)\b',emphasis,re.I)),
                'Invented or inappropriate caption emphasis')
        shots=build_shot_plan(data,beat,choice,used)
        caps=plan_captions(data['words'][beat['first_word']-1:beat['last_word']],shots,emphasis)
        decisions=[]
        for q in beat['cues']:
            pick=next((s['asset'] for s in shots if s['kind']=='cutaway' and data['assets'][s['asset']]['cue']==q['key']),None)
            decisions.append(dict(**q,selected=pick,reason=reasons[q['key']]))
        panels.append(dict(**{k:v for k,v in beat.items() if k!='cues'},title=choice['title'],reason=choice['reason'],
                           treatment=choice['direction'],emphasis=emphasis,shots=shots,captions=caps,cues=decisions))
    checks=validate_plan(data,panels)
    warnings=[dict(beat=q['beat'],message=q['caution'],sources=q['sources']) for q in panels if q['sensitive']]
    return dict(request_id=sent['request_id'],director_request_id=data['request']['id'],
                research_id=data['review']['result_id'],visual_id=data['review']['visual_id'],
                decision_id=fingerprint(choices),mode=mode,execute=False,status='editorial review',
                checks=checks,beats=panels,review_flags=warnings,gaps=choices['gaps'],pending_assets=sorted(used),
                recordings=[{k:h[k] for k in ('id','speaker','speed','start','stop')} for h in data['hosts'].values()])

