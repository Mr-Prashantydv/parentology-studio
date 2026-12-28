"""Frame-based Creative motion pass. The default reuses the saved V2 plan without any model."""
from copy import deepcopy
from director_lab.connected import write
from . import pacing,session
from .episode import FPS,read,fingerprint,require
from .planner import check_structure,validate_plan
from .session import obj,TEXT,NUMBER,many
from .report import publish

DEST=pacing.DEST.with_name('creative-storyboard-v3')
LOCAL=DEST.with_name(DEST.name+'-local')
STOP=16*FPS
SCHEMA=obj(request_id=TEXT,execute={'type':'boolean'},rationale=TEXT,
           windows=many(obj(key=TEXT,variant=TEXT,focus_word=NUMBER,title=TEXT,reason=TEXT)))
# Index into each approved V2 shot by its first spoken word. Window limits are exclusive.
SCORE=[
 ('care',1,11,[5,7],{'heart':'A gold line draws an open hand and a coral heart settles into the palm.',
                      'halo':'A hand receives a heart and a protective gold arc traces around it.'}),
 ('question',11,16,[13,14],{'dot':'The care line curls into a large question mark with a heart for its dot.',
                             'echo':'A hand-drawn question mark lands with a single expanding ring around the dot.'}),
 ('growth',16,27,[22,24],{'sun':'A seedling unfurls and a small sunrise lights the leaves.',
                           'water':'A falling drop wakes a seed and two leaves unfold from the stem.'}),
 ('reply',27,36,[29,32],{'signature':'A moving gold thread underlines Navnidhi’s name between quotation marks.',
                           'quotes':'Quotation marks open around Navnidhi’s name, then leave space for her voice.'}),
 ('voice',36,50,[37,41],{'wave':'A short gold waveform follows the original vocal amplitude between speech marks.',
                          'trace':'A bright point traces the original voice waveform between quotation marks.'}),
 ('return',50,56,[52,53],{'meet':'Two coloured strokes meet below the returning heart motif.',
                           'cradle':'Two lines curl into two open hands beneath the same heart as the first shot.'})]
DEFAULTS=[('halo',7,'Care in one hand','The hand catches a heart as Vimal asks who cares for the child.'),
          ('dot',14,'A question takes shape','The same heart becomes the dot under Vimal’s question.'),
          ('water',24,'Growing up','A drop feeds a sprout that opens on the word “raise”.'),
          ('signature',32,'Navnidhi answers','A gold line introduces Navnidhi as she takes over.'),
          ('wave',37,'Her own words','Her voice moves the line between quotation marks while the claim stays attributed to her.'),
          ('cradle',53,'Two hands, one heart','The opening heart returns above two hands when the conversation turns to two parents.')]


def prepare_motion():
    d=pacing.prepare_revision()
    choices,receipt=session.replay(d,pacing.DEST)
    v2=pacing.assemble(d,choices)
    audit=read(pacing.DEST/'audit.json')
    require(fingerprint(v2)==audit['storyboard_id'] and v2==read(pacing.DEST/'storyboard.json')
            and audit['creative_session']==receipt and v2['execute'] is False,'Invalid source revision')
    return motion_input(d,v2)


def motion_input(d,v2):
    d=d.copy()
    baseline=fingerprint(v2)
    require(v2['baseline_id']==d['baseline_id'] and v2['request_id']==d['payload']['request_id']
            and v2['execute'] is False,'Invalid input to the motion pass')
    shots=[s for b in v2['beats'] for s in b['shots'] if s['start']<STOP]
    require([s['first_word'] for s in shots]==[spec[1] for spec in SCORE] and all(s['kind']=='presenter' for s in shots),
            'The chosen motion windows no longer align with the presenter footage')
    windows=[]
    for s,(key,first,end,focus,variants) in zip(shots,SCORE):
        words=d['words'][first-1:end-1]
        stop=d['words'][end-1]['at']
        require(s['start']<stop<=min(STOP,s['stop']) and all(first<=w<end for w in focus),'Motion outside shot')
        windows.append(dict(key=key,speaker=d['hosts'][s['host']]['speaker'],start=s['start'],stop=stop,
                   view=s['view'],words=' '.join(str(w['id'])+'='+w['word'] for w in words),
                   focus_words=focus,variants=variants))
    payload=dict(fps=FPS,limit=STOP,windows=windows,review_flags=v2['review_flags'],
                 next_line=' '.join(w['word'] for w in d['words'] if windows[-1]['stop']<=w['at']<STOP))
    payload['request_id']=fingerprint([baseline,payload])[:20]
    d.update(stage='motion',schema=SCHEMA,payload=payload,v2=v2,prior_id=baseline)
    return d


def offline(d):
    return dict(request_id=d['payload']['request_id'],execute=False,
        rationale='A single line connects everyday care, a question, growth and the speaker’s own words. The heart returns as the conversation turns to two parents.',
        windows=[dict(key=w['key'],variant=variant,focus_word=word,title=title,reason=reason)
                 for w,(variant,word,title,reason) in zip(d['payload']['windows'],DEFAULTS)])

def assemble(d,decisions,mode):
    check_structure(decisions,SCHEMA)
    v2=d['v2']
    board=deepcopy(v2)
    windows=d['payload']['windows']
    require(decisions['request_id']==d['payload']['request_id'] and decisions['execute'] is False and
            decisions['rationale'].strip(),'Unbound or unsafe motion response')
    require([a['key'] for a in decisions['windows']]==[w['key'] for w in windows],'Missing, duplicate or reordered cue')
    track=[]
    for win,choice in zip(windows,decisions['windows']):
        require(choice['variant'] in win['variants'] and choice['focus_word'] in win['focus_words']
                and choice['title'].strip() and choice['reason'].strip(),'Wrong visual, word anchor or incomplete cue')
        start,end=win['start'],win['stop']
        at=d['words'][choice['focus_word']-1]['at']
        require(start<at<end<=STOP and (not track or track[-1]['stop']<=start),'Out of range graphic')
        pose={'care':62,'question':116,'growth':209,'reply':284,'voice':359,'return':437}[win['key']]
        item=dict(**choice,start=start,stop=end,focus=at,still=max(at,pose),speaker=win['speaker'])
        if win['key']=='voice':
            # Sample the original recording envelope at the delivery speed. It never leaves the PC.
            turn=next(x for x in d['project']['turns'] if x['speaker']==win['speaker'])
            host=next(x for x in d['hosts'].values() if x['speaker']==win['speaker'])
            samples=turn['wave']
            require(samples and all(0<=x<=100 for x in samples),'Missing or invalid voice envelope')
            item['amplitude']=[samples[round((f-host['start'])*host['speed']*(len(samples)-1)/(FPS*host['duration']))]
                               for f in range(start,end)]
        track.append(item)
    # Replace the V2 badges only. No film edits or added speech.
    for b in board['beats']:
        for shot in b['shots']:
            if shot['start']>=STOP:continue
            cue=next(w for w in track if w['start']==shot['start'])
            require(shot['kind']=='presenter' and cue['stop']<=shot['stop'],'Overlay displaced the presenter')
            shot.update(overlay='none',motion_key=cue['key'])
            shot.pop('overlay_start',None)
            shot.pop('overlay_stop',None)
    board.update(revision=3,mode=mode,baseline_id=d['prior_id'],decision_id=fingerprint(decisions),
                 request_id=decisions['request_id'],motion=dict(stop=STOP,cues=track,rationale=decisions['rationale']))
    stats=validate_plan(d,board['beats'])
    require(all(v2['checks'][k]==v for k,v in stats.items()),'Unexpected picture, word or timing change')
    board['checks'].update(motion_cues=len(track),motion_stop=STOP)
    return board


def build(mode='local',*,approved=False):
    require(mode in ('local','live','replay'),'Invalid motion mode')
    d=prepare_motion()
    path=LOCAL if mode=='local' else DEST
    receipt=None
    if mode=='live':
        choices,receipt=session.launch(d,approved=approved,directory=DEST)
    elif mode=='replay':
        choices,receipt=session.replay(d,DEST)
    else:
        choices=offline(d)
    board=assemble(d,choices,'codex' if receipt else 'local')
    path.mkdir(parents=True,exist_ok=True)
    audit=dict(creative_session=receipt,mode=board['mode'],source=pacing.DEST.name,
               storyboard_id=fingerprint(board),baseline_id=d['prior_id'],script_id=d['request']['script'],
               status=board['status'],payload_id=board['request_id'],director_request_id=board['director_request_id'],
               research_id=board['research_id'],visual_id=board['visual_id'],checks=board['checks'],
               pending_rights=board['pending_assets'],execute=False)
    write(path/'storyboard.json',board)
    write(path/'choices.json',choices)
    write(path/'audit.json',audit)
    publish(path,d,board,receipt)
    return path,board


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_mutually_exclusive_group()
    actions.add_argument('--approve-one-codex-session',action='store_true',help='Only after explicit user approval')
    actions.add_argument('--replay',action='store_true',help='Read the saved motion response without a model')
    args=parser.parse_args()
    mode='live' if args.approve_one_codex_session else ('replay' if args.replay else 'local')
    out,board=build(mode,approved=args.approve_one_codex_session)
    print(out/'index.html',board['checks'])


