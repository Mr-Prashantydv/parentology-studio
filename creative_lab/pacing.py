"""Creative revision on the checked Shared Parenting episode. Never modify the first run."""
from copy import deepcopy
from .episode import prepare,OUT,FPS,read,fingerprint,require
from .planner import boundary,check_structure,span,plan_captions,source_window,validate_plan
from .session import TEXT,NUMBER,obj,many,replay
from . import session

DEST=OUT.with_name(OUT.name+'-v2')
VIEWS=['natural','close','push','release']
def one_of(values):
    return dict(type='string',enum=values)

SHOT=obj(first_word=NUMBER,view=one_of(VIEWS+['detail']),overlay=one_of(['none','name','question','pair']),
         asset=TEXT,purpose=TEXT)
SECTION=obj(beat=NUMBER,title=TEXT,direction=TEXT,reason=TEXT,emphasis=TEXT,shots=many(SHOT))
LATER=obj(first_word=NUMBER,view=one_of(VIEWS),purpose=TEXT)
SCHEMA=obj(request_id=TEXT,execute={'type':'boolean'},opening=many(SECTION),
           cue_decisions=many(session.DECISION),later_views=many(LATER))

# Editorial review of previously verified source previews. Keep the original classification and time.
ROUTINES={'clip:v16':('study','Hands gathering a notebook among school supplies next to a backpack. No faces.'),
          'clip:v12':('school','A girl and adult hands packing an orange school bag. The child looks down at the bag.'),
          'clip:v11':('school','A parent straightens a collar and touches a smiling girl’s cheeks.')}
# Explicit candidate phrase starts for this exact saved script. The model chooses a subset.
STARTS=[[1,7,11,16],[27,36,41],[50,56,62,67,74]]


def prepare_revision():
    d=prepare()
    initial,info=replay(d,OUT)
    original=read(OUT/'storyboard.json')
    a=read(OUT/'audit.json')
    require(original['decision_id']==fingerprint(initial) and a['storyboard_id']==fingerprint(original)
            and a['creative_session']==info and original['execute'] is False
            and original['request_id']==d['payload']['request_id'],'Expected the original checked Creative pass')
    return pacing_input(d,initial,original)


def pacing_input(d,initial,original):
    d=d.copy()
    baseline=fingerprint(original)
    require(original['decision_id']==fingerprint(initial) and original['request_id']==d['payload']['request_id']
            and original['execute'] is False,'Invalid input to the pacing pass')
    require(len(original['beats'])==8 and d['total']==1524 and len(d['words'])==175,'Unexpected source episode')
    routines=[]
    for key,(cue,detail) in ROUTINES.items():
        asset=d['assets'][key]
        check=next(x['check'] for x in d['visuals']['items'] if 'clip:'+x['id']==key)
        require(asset['cue']==cue and asset['beat']==7 and check['played'] and check['width']*16==check['height']*9
                and key not in original['pending_assets'],'Changed, repeated or unavailable routine preview')
        routines.append(dict(id=key,original_cue=cue,original_beat=asset['beat'],eligible_cue='care',
                             title=asset['title'],observed=detail,seconds=asset['seconds']))
    openings=[]
    for b,starts in zip(d['beats'][:3],STARTS):
        words=d['words'][b['first_word']-1:b['last_word']]
        openings.append(dict(beat=b['beat'],speaker=b['speaker'],dialogue=b['dialogue'],caution=b['caution'],
                cues=[c['key'] for c in b['cues']],stop=round(b['stop']/FPS,3),
                allowed_starts=[dict(first_word=n,at=round(boundary(d,n)/FPS,3),
                                     text=' '.join(w['word'] for w in words if n<=w['id']<end))
                                for n,end in zip(starts,starts[1:]+[b['last_word']+1])]))
    later=[]
    for b in original['beats'][3:]:
        for s in b['shots']:
            if s['kind']=='presenter':
                later.append(dict(first_word=s['first_word'],beat=b['beat'],seconds=round((s['stop']-s['start'])/FPS,2),
                    spoken=' '.join(w['word'] for w in d['words'][s['first_word']-1:s['last_word']]),
                    context=b['treatment']))
    payload=dict(brief=d['request']['brief'],fps=FPS,review_flags=d['review']['unverified'],opening=openings,
                 routine_options=routines,later_presenter_shots=later,initial_decisions=initial['beats'][:3],
                 initial_opening_seconds=round(original['beats'][2]['stop']/FPS,2))
    payload['request_id']=fingerprint([baseline,payload])[:20]
    d.update(stage='pacing',schema=SCHEMA,payload=payload,original=original,baseline_id=baseline)
    return d

def summarize(beats):
    shots=[s for b in beats for s in b['shots']]
    stop=beats[2]['stop']
    early=[s for s in shots if s['start']<stop]
    first=next(s['start'] for s in shots if s['kind']=='cutaway')
    return dict(opening_stop=stop,opening_shots=len(early),first_cutaway_frame=first,
                longest_opening_shot_frames=max(s['stop']-s['start'] for s in early),
                opening_overlays=[s['overlay'] for s in early if s.get('overlay','none')!='none'],
                stock_frames=sum(s['stop']-s['start'] for s in shots if s['kind']=='cutaway'))


def opening_shots(d,b,plan,starts):
    n=b['beat']
    choices=plan['shots']
    order=[c['first_word'] for c in choices]
    require(order and order[0]==b['first_word'] and order==sorted(set(order)) and set(order)<=set(starts),
            'Invalid phrase boundaries in the opening')
    limits=[(2,3),(1,2),(3,4)][n-1]
    require(limits[0]<=len(order)<=limits[1],'Unexpected opening shot count')
    shots=[]
    for c,first,end in zip(choices,order,order[1:]+[b['last_word']+1]):
        shot=span(d,b,first,end-1)
        length=shot['stop']-shot['start']
        view,overlay=c['view'],c['overlay']
        require(length>=39 and c['purpose'].strip(),'Flash cut or missing editorial purpose')
        require(overlay=='none' or (overlay=='question' and first==11) or
                (overlay=='pair' and first==50) or (overlay=='name' and first in (1,27)),
                'Unexpected or misplaced illustration')
        shot.update(view=view,overlay=overlay,purpose=c['purpose'])
        if view=='detail':
            key=c['asset']
            require(key in ROUTINES and first==62 and n==3 and end in (67,74) and overlay=='none'
                    and not b['host_only'] and not b['sensitive'],'Unexpected cutaway or unreviewed source')
            asset=d['assets'][key]
            x,y=source_window(asset,length)
            shot.update(kind='cutaway',asset=key,fallback=b['host'],source_in=x,source_out=y,
                        rights=asset['acquisition'],usage_cue='care',original_cue=asset['cue'],
                        original_beat=asset['beat'],observed=ROUTINES[key][1])
        else:
            require(not c['asset'],'Unexpected asset on the presenter')
            shot.update(kind='presenter',asset=b['host'],rights='Existing presenter')
        shots.append(shot)
    require(sum(s['kind']=='cutaway' for s in shots)==int(n==3),'Missing or extra routine insert')
    return shots

def assemble(d,choices):
    check_structure(choices,SCHEMA)
    require(choices['request_id']==d['payload']['request_id'] and choices['execute'] is False,
            'Mismatched or executable storyboard revision')
    require([p['beat'] for p in choices['opening']]==[1,2,3],'Missing or reordered opening')
    decisions={q['cue']:q['reason'] for q in choices['cue_decisions']}
    require(len(choices['cue_decisions'])==len(decisions)==2 and set(decisions)=={'care','attention'}
            and all(x.strip() for x in decisions.values()),'Missing opening cue rationale')
    board=deepcopy(d['original'])
    beats=board['beats']
    for b,plan,starts in zip(beats[:3],choices['opening'],STARTS):
        require(all(plan[k].strip() for k in ('title','direction','reason')),'Incomplete scene')
        em=plan['emphasis'].strip()
        require(not em or (not b['sensitive'] and em in b['dialogue']),'Unverified or invented emphasis')
        shots=opening_shots(d,b,plan,starts)
        b.update(title=plan['title'],treatment=plan['direction'],reason=plan['reason'],emphasis=em,shots=shots)
        for shot in shots:
            # Limit accents independently from the underlying camera move.
            style=shot['overlay']
            if style!='none':
                end=boundary(d,56) if style=='pair' else shot['start']+2*FPS
                shot.update(overlay_start=shot['start'],overlay_stop=min(shot['stop'],end))
            if shot['kind']=='cutaway':
                key=shot['asset']
                require(key not in board['pending_assets'],'Repeated insert')
                board['assets'][key]=d['assets'][key]
                board['pending_assets'].append(key)
        b['captions']=plan_captions(d['words'][b['first_word']-1:b['last_word']],shots,em)
        for q in b['cues']:
            q.update(reason=decisions[q['key']],selected=next((s['asset'] for s in shots if s['kind']=='cutaway'),None))
    later=[s for b in beats[3:] for s in b['shots'] if s['kind']=='presenter']
    require([s['first_word'] for s in later]==[s['first_word'] for s in choices['later_views']],
            'Unexpected change to the second half')
    for s,view in zip(later,choices['later_views']):
        require(view['purpose'].strip(),'Missing motivation')
        s.update(view=view['view'],purpose=view['purpose'],overlay='none')
    before=summarize(d['original']['beats'])
    after=summarize(beats)
    require(beats[0]['shots'][0]['stop']<=3*FPS and after['longest_opening_shot_frames']<before['longest_opening_shot_frames']
            and after['first_cutaway_frame']<before['first_cutaway_frame'],'Opening timing has not improved')
    checks=validate_plan(d,beats)
    checks.update(beats=len(beats),available=len(d['assets']),cue_decisions=sum(len(b['cues']) for b in beats),
                  review_flags=len(board['review_flags']),seconds=checks['frames']/FPS)
    board.update(request_id=choices['request_id'],decision_id=fingerprint(choices),revision=2,checks=checks,
                 baseline_id=d['baseline_id'],pacing=dict(before=before,after=after),pending_assets=sorted(board['pending_assets']))
    require(board['review_flags']==d['original']['review_flags'] and board['recordings']==d['original']['recordings']
            and all(b['dialogue']==a['dialogue'] for b,a in zip(beats,d['original']['beats'])),'Dialogue or evidence changed')
    return board


def build(*,approved=False):
    from director_lab.connected import write
    from .report import publish
    d=prepare_revision()
    if approved:
        choices,receipt=session.launch(d,approved=True,directory=DEST)
    else:
        choices,receipt=replay(d,DEST)
    board=assemble(d,choices)
    audit=dict(creative_session=receipt,mode=board['mode'],source='director-research-live',
               storyboard_id=fingerprint(board),baseline_id=d['baseline_id'],script_id=d['request']['script'],
               status=board['status'],payload_id=board['request_id'],director_request_id=board['director_request_id'],
               research_id=board['research_id'],visual_id=board['visual_id'],checks=board['checks'],pacing=board['pacing'],
               pending_rights=board['pending_assets'],execute=False)
    write(DEST/'storyboard.json',board)
    write(DEST/'choices.json',choices)
    write(DEST/'audit.json',audit)
    publish(DEST,d,board,receipt)
    return board


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approve-one-codex-session',action='store_true',help='Use only with explicit new approval. Default is local replay.')
    args=parser.parse_args()
    board=build(approved=args.approve_one_codex_session)
    print(DEST/'index.html')
    print(board['checks'])
    print(board['pacing'])



