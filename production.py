"""Durable local production. Each external operation consumes a single decision."""
import math
import re
import threading
import time
import urllib.error
from copy import deepcopy

from media import DATA, PROJECTS, MEDIA, EXPORTS, check, read, write, uid, validate, describe, probe, ff
import models
import video_hooks
import providers
import voiceover
import local_speech
import signature
import openers
import stock_previews
import script_brief
import studio_looks
from director_lab import studio as director
from research_lab import studio as researcher
from creative_lab import studio as creative
from creative_lab import reviewer

RUNS = DATA/'production'
RUNS.mkdir(exist_ok=True)
mutex = threading.RLock()
render_slot = threading.Lock()
HOSTS = ('Vimal','Navnidhi')
AGENTS=('director','research','creative')
CREDIT_STEPS = {'revision','stock','license'}
STAGES = {'director':'Planning the episode','research':'Checking sources and footage','creative':'Planning the edit','revision':'Planning your changes',
          'presenter':'Preparing presenters','visuals':'Finding visuals','graphics':'Animating the storyboard',
          'stock':'Finding visuals','license':'Finding visuals',
          'edit':'Editing the video','render':'Rendering the video','check':'Checking the video',
          'review':'Ready for review'}
LABEL = re.compile(r'^\s*\*{0,2}(Vimal|Sir|Navnidhi|Psychologist|Navneeti)\s*\*{0,2}:\*{0,2}\s*',re.I)
def file_for(key,folder=None):
    if folder is None:folder=RUNS
    check(isinstance(key,str) and re.fullmatch('[a-z0-9]{1,32}',key),'Invalid episode ID.')
    return folder/(key+'.json')

def parse(script,host):
    check(isinstance(script,str) and 0<len(script.strip())<=40000,'Paste a script of up to 40,000 characters.')
    check(host in (*HOSTS,'Both'),'Choose a presenter.')
    blocks=[]
    for raw in script.splitlines():
        line=raw.strip()
        if not line:continue
        match=LABEL.match(line)
        if match:
            who='Vimal' if match[1].lower() in ('vimal','sir') else 'Navnidhi'
            blocks.append([who,line[match.end():]])
        elif not blocks or (host=='Both' and not any(LABEL.match(x) for x in script.splitlines())):
            blocks.append([HOSTS[len(blocks)%2] if host=='Both' else host,line])
        else:blocks[-1][1]+='\n'+line
    check(0<len(blocks)<=120 and all(x[1].strip() for x in blocks),'Add a line of dialogue for each speaker. Maximum 120 turns.')
    result=[]
    for i,(speaker,text) in enumerate(blocks):
        text=text.strip()
        check(len(text)<4000,'Split long turns into sections of fewer than 4,000 characters.')
        result.append(dict(id=uid(),speaker=speaker,text=text,cuts=[],zoom=1,speed=1 if i==0 else 1.3,
                           duration=max(1.6,len(text.split())/2.65)))
    return result

def projects():
    return [read(path) for path in sorted(PROJECTS.glob('*.json'),key=lambda x:-x.stat().st_mtime)]

def pick_hook(p, choice='auto', suggestions=None):
    """Keep the selected opening on screen only. Never change a spoken line."""
    options=[h['text'] for h in script_brief.hooks(p['turns'],suggestions)
             if len(h['text'])<=78 and len(h['text'].split())<=12]
    if choice=='auto':
        choice=next((s for s in options if '?' in s or '？' in s),None)
    elif choice=='none':
        choice=None
    else:
        check(choice in options,'Choose a hook from the current script.')
    p.pop('openingHook',None)
    if choice:p['openingHook']=choice

def new_project(data):
    history=projects()
    guided=data.get('editStyle')=='signature'
    narration=data.get('voice')=='narration'
    studio='studioLook' in data
    recordings=data.get('recordingsOnly') is True
    if studio or recordings or narration:
        check(not narration or (not studio and not recordings),'Voice-only episodes cannot use a studio portrait.')
        check(guided and (not studio or studio_looks.known(data['studioLook'])),'Choose a studio look.')
        plan=script_brief.plan(data.get('script'), data.get('host','Both'))
    else:
        plan=(signature.parse(data.get('script'),data.get('host','auto'),history) if guided
              else director.script_intake(data.get('script'),data.get('host','Vimal')))
    turns=[dict(id=uid(),speaker=t['speaker'],text=t['text'],cuts=[],zoom=1,speed=t['speed'],
                duration=max(1.6,len(t['text'].split())/2.65)) for t in plan['turns']]
    title=str(data.get('title') or '').strip()[:90] or ' '.join(turns[0]['text'].split()[:7])[:70]
    p=dict(id=uid(),title=title,turns=turns,accent='#ffcb50',motion=True,style='Highlight',notes=[],exports=[],
           directions=plan['directions'])
    if guided:p['editStyle']='signature'
    metrics=[m for prev in history for m in prev.get('metrics',[]) if 0<=m.get('rate',-1)<=100]
    if metrics and data.get('useMetrics') is True and not plan['directions']:
        best=max(metrics,key=lambda m:m['rate'])
        for k in ('motion','style','accent'):p[k]=best[k]
        for i,t in enumerate(turns):t['speed']=best['body' if i else 'hook']
    providers.apply_performance(turns, data.get('performance'))
    if studio:
        studio_looks.apply_look(p,data['studioLook'])
    if studio or recordings or narration:pick_hook(p,data.get('hook','auto'))
    if data.get('videoHook') is not None:
        p['videoHook']=data['videoHook']
        if video_hooks.intro_frames(p):p.pop('openingHook',None)
    if narration:
        p['narrationOnly']=True
        for turn in turns:turn['speed']=1
        voiceover.reuse(turns,history)
    elif not recordings:signature.reuse(turns, history, MEDIA)
    return validate(p)

def pos(p,seconds):
    for i,t in enumerate(p['turns']):
        span=round(t['duration']*30/t['speed'])/30
        if seconds<span or i==len(p['turns'])-1:return i,max(0,min(seconds*t['speed'],t['duration']-.05))
        seconds-=span

def fit(x,limit,default=0):
    return min(limit,max(0,float(x))) if isinstance(x,(float,int)) and math.isfinite(x) else default

def shots(r):
    p=r['draft']
    if r.get('note'):return r.get('shots',[])
    result=[]
    for s in p.get('research',{}).get('shots',[]):
        i=s['turn']-1
        if not 0<=i<len(p['turns']):continue
        t=p['turns'][i]
        at=max(2,fit(s.get('at'),t['duration'],2))
        query=s['query'].strip()[:160]
        if not query or t['duration']-at<.75:continue
        if any(v['i']==i and abs(v['at']-at)<4 for v in result):continue
        result.append(dict(i=i,at=at,query=query,assetId=s.get('assetId'),
                           text=str(s.get('explanation') or '')[:85]))
    return result[:40]

def insert(p,s,item,replace=False):
    t=p['turns'][s['i']]
    at=s['at']
    if p.get('editStyle')=='signature' and item.get('kind')=='video':
        cut=signature.cut(t,s,item)
        if cut is None:return False
        duration=cut['duration']
    else:
        duration=min(t['duration']-at,s.get('duration',3*t['speed']),item['duration'])
        cut=dict(item,id=uid(),at=at,duration=duration)
    if duration<.25:return False
    remaining=[c for c in t['cuts'] if c['at']+c['duration']<=at+.000001 or c['at']>=at+duration-.000001]
    if item.get('planned') and any(c.get('card') and c not in remaining for c in t['cuts']):return False
    if not replace and len(remaining)!=len(t['cuts']):return False
    t['cuts']=sorted(remaining+[cut],key=lambda c:c['at'])
    return True

def revise(r,d):
    p=r['draft']
    n=r['note']
    t=p['turns'][n['i']]
    changed=False
    for k,lo,hi in [('speed',.75,1.5),('zoom',1,1.35)]:
        if type(d.get(k)) in (int,float):
            t[k]=max(lo,fit(d[k],hi,lo))
            changed=True
    if d.get('style') in ('Highlight','Clean','Punchy','Off'):
        p['style']=d['style']
        changed=True
    if isinstance(d.get('motion'),bool):
        p['motion']=d['motion']
        changed=True
    if d.get('removeCut') is True:
        old=len(t['cuts'])
        t['cuts']=[v for v in t['cuts'] if not v['at']<=n['at']<v['at']+v['duration']]
        changed|=len(t['cuts'])!=old
    if isinstance(d.get('explanation'),str) and d['explanation'].strip():
        changed|=insert(p,n,dict(kind='text',text=d['explanation'][:85],duration=3),True)
    if isinstance(d.get('query'),str) and d['query'].strip():
        r['shots']=[dict(i=n['i'],at=n['at'],query=d['query'][:160],assetId=d.get('assetId'),text='')]
    r['changed']=changed
    check(changed or r.get('shots'),'No supported change suggested. Try a specific request for pace, framing, captions, text or B-roll.')
    p['notes'].insert(0,dict(text=n['text'],turn=t['id'],at=n['at'],id=uid(),done=True))
    r['summary']=str(d.get('reason',''))[:400]

def tokens(text):
    return {x for x in re.findall('[a-z]{3,}',text.lower()) if x not in {'and','the','with','for','from','their','are','video','portrait','photo','stock','family'}}
def match(query,items):
    terms=tokens(query)
    if not terms:return None
    def score(item):return len(terms & tokens(item.get('title','')))
    best=max(items,key=score,default=None)
    return best if best and score(best)>=min(2,len(terms)) else None

def prompt(r):
    stage=r['stage']
    name=models.PROVIDERS[r['provider']]
    if r.get('model'):name+=' · '+r['model']
    if stage in AGENTS:
        desc={'director':'Send the script to plan the episode. No web search.',
              'research':'Send the brief, dialogue and library titles for research with web search.',
              'creative':'Send the brief, sources, library titles and timing to plan the cut. No web search.'}
        if stage=='research' and (r['draft'].get('studioLook') or r['draft'].get('narrationOnly')):
            desc[stage]='Check the script against web sources, including relevant news, and find opening hooks and visual references. Sends dialogue and library titles to your model. Visual search terms may go to Wikimedia Commons.'
        billing='Uses your signed-in plan. Extra usage may be billed.'
        return dict(title=stage.title()+' · '+name,detail=desc[stage],billing=billing+' One request. No automatic retry.',
                    action='Approve '+stage,skip='Use local planning')
    if stage=='revision':
        return dict(title=name,detail='One editing request with your note, selected dialogue and library titles. A visual search may send keywords to Wikimedia Commons.',
                    billing='Uses your signed-in plan. Extra usage may be billed.',action='Approve revision',skip='')
    if stage=='presenter':
        t=r['draft']['turns'][r['speaker']]
        if r['voice']=='narration':
            return dict(title='HeyGen voice · '+t['speaker'],excerpt=t['text'],
                        detail=f"Line {r['speaker']+1} of {len(r['draft']['turns'])} · about {t['duration']:.1f} seconds. Only the text and voice settings go to HeyGen.",
                        billing='One speech recording can use HeyGen credits. Exact cost unavailable. No avatar will be generated.',
                        action='Approve voice')
        upload='Send the selected portrait and narration to HeyGen. ' if t.get('studioLook') else ''
        return dict(title='HeyGen · '+t['speaker'],detail='Turn '+str(r['speaker']+1)+' of '+str(len(r['draft']['turns']))+' · about '+str(round(t['duration'],1))+' seconds'+providers.performance_label(t),excerpt=t['text'],billing=upload+'One ElevenLabs voice recording inside HeyGen and one Avatar 6 video for this entire turn. Both can use HeyGen credits. Exact cost unavailable.',action='Approve this take',upload=True)
    if stage=='stock':
        return dict(title='Magnific stock',detail='Search for “'+r['shot']['query']+'” and review up to eight preview files locally. Licensing the full clip requires separate approval.',billing='One search through your Magnific account. Plan limits may apply.',action='Approve search',skip='Skip paid visuals')
    if stage=='license':
        item=r['item']
        return dict(title='Magnific download',detail=item['title'],billing='One stock license and download. '+('Reported cost is '+str(item['cost'])+' credits.' if isinstance(item.get('cost'),(int,float)) else 'Exact credit cost unavailable.'),action='Approve download',skip='Skip paid visuals')

class Production:
    def __init__(self,pool,render,library,add_asset):
        self.pool=pool
        self.render=render
        self.library=library
        self.add_asset=add_asset
        self.live=set()

    def save(self,r):
        r['updated']=time.time()
        write(file_for(r['id'],RUNS),r)

    def public(self,r):
        return {k:r[k] for k in ('id','project','status','stage','updated','message','quality','percent','approval','summary','issue','warnings','version','output','outputs','mode','route','title','counts','compareOpenings','studioLook','voice','creativeReview') if k in r}

    def all(self):
        with mutex:
            return [self.public(read(path)) for path in RUNS.glob('*.json')]

    def get(self,key):
        with mutex:
            path=file_for(key,RUNS)
            check(path.exists(),'Production not found.')
            return self.public(read(path))

    def active(self,key):
        return any(r['project']==key and r['status'] in ('working','waiting','failed') for r in self.all())

    def recover(self):
        with mutex:
            for path in RUNS.glob('*.json'):
                r=read(path)
                if r['status']=='working' and r['id'] not in self.live:
                    self.fail(r,'Production was interrupted. Check provider history before resuming. No paid request will repeat automatically.')

    def start(self,d):
        with mutex:
            check(isinstance(d,dict),'Provide a script or episode.')
            # An unqualified script uses the presenter workflow. Legacy offline requests
            # remain local. No new flow can start a charge by selecting a mode.
            auto=d.get('mode','automatic')=='automatic'
            web=d.get('webResearch',False)
            check(type(web) is bool,'Choose whether to search the web.')
            if 'studioLook' in d:
                check(studio_looks.known(d['studioLook']),'Choose a studio look.')
            compare=d.get('compareOpenings',False)
            check(type(compare) is bool,'Choose whether to compare openings.')
            if compare:
                check(auto and not d.get('performance') and d.get('quality','1080')=='1080',
                      'Opening comparisons require local planning, saved takes and full resolution.')
                d=dict(d,discover=False)
            narration=d.get('voice')=='narration'
            if narration:
                check(not compare and 'studioLook' not in d and not d.get('performance') and not d.get('recordingsOnly'),
                      'Voice only cannot include a studio look, avatar settings or a presenter comparison.')
            guided=auto or narration or d.get('editStyle')=='signature'
            if guided:
                check(d.get('voice','presenter') in ('presenter','narration'),'Choose a presenter or narration.')
                d=dict(d,editStyle='signature',voice='narration' if narration else 'presenter',mode='assisted' if auto else d['mode'],
                       discover=d.get('discover',True))
            check(d.get('mode','offline') in ('offline','assisted'),'Choose a planning mode.')
            offline=d.get('mode','offline')=='offline'
            check(d.get('voice','local') in ('local','presenter','narration'),'Choose a voice mode.')
            check(not offline or d.get('voice','local')=='local','Offline mode cannot request HeyGen.')
            check(not d.get('note') and not d.get('renderOnly'),'Use the editor to revise or export existing cuts.')
            check(type(d.get('discover',False)) is bool,'Choose whether to search for footage.')
            check(not offline or not d.get('discover'),'Offline mode uses your local media only.')
            models.require_plan(d.get('provider','codex'))
            model=d.get('model','')
            check(not model or re.fullmatch(r'[a-zA-Z0-9][\w.-]{0,90}',model),'Invalid model ID.')
            mode=d.get('quality','1080')
            check(mode in ('test','1080'),'Choose a five-second preview or a full reel.')
            if d.get('project'):
                path=file_for(d['project'],PROJECTS)
                check(path.exists(),'Episode not found.')
                p=validate(read(path))
                check(narration==bool(p.get('narrationOnly')),'Change format from Create with the original script.')
                if not d.get('note') and not d.get('renderOnly'):
                    p.update(id=uid(),title=p['title'][:76]+' · New cut',exports=[],notes=[])
                    for t in p['turns']:
                        t['cuts']=[]
                        t.pop('graphics',None)
                        for k in ('heroes','camera','captionBreaks','emphasis','scenes'):t.pop(k,None)
                    for k in ('sound','palette','font','captionY','storyboard','approved','research','comparison'):p.pop(k,None)
                    if guided:
                        p['editStyle']='signature'
                        if not narration:signature.pace(p['turns'],p.get('directions',[]))
                        providers.apply_performance(p['turns'], d.get('performance'))
                        if p.get('studioLook') or 'studioLook' in d:
                            studio_looks.apply_look(p,d.get('studioLook'))
                        if narration:voiceover.reuse(p['turns'],projects())
                        else:signature.reuse(p['turns'],projects(),MEDIA)
                    else:p.pop('editStyle',None)
                check(not self.active(p['id']),'An edit is already in progress. Open it from the library.')
            else:
                p=new_project(d)
            if compare:
                check(not p.get('videoHook'),'Remove the video hook before comparing presenter openings.')
                check(all(t.get('file') and not t.get('voiceOnly') for t in p['turns']),
                      'Both openings need saved presenter recordings. No generation was requested.')
                p['title']=p['title'].removesuffix(' · New cut').removesuffix(' · Openings')[:76]+' · Openings'
                d['mode']='offline'
            write(file_for(p['id'],PROJECTS),p)
            r=dict(id=uid(),project=p['id'],draft=p,quality=mode,provider=d.get('provider','codex'),model=model,
                   stage='director',speaker=0,shotIndex=0,percent=0,warnings=[],decisions=[],message='',
                   title=p['title'],mode=d.get('mode','offline'),voice=d.get('voice','local'),route=[],localStages=list(AGENTS) if auto else [],
                   directions=p.get('directions',[]),allowDiscovery=not offline and d.get('discover') is True,
                   localOnly=offline or d.get('discover') is not True,receipts=[],compareOpenings=compare)
            if p.get('studioLook'):
                r['studioLook']=p['studioLook']
            if p.get('studioLook') or narration:
                r['webResearch']=web
                r['noQuote']=d.get('hook')=='none'
                r['autoHook']=not d.get('project') and d.get('hook','auto')=='auto' and not video_hooks.intro_frames(p)
                if auto and web and not compare:r['localStages'].remove('research')
            note=str(d.get('note','')).strip()
            if note:
                check(all(t.get('file') for t in p['turns']),'Finish presenter takes first.')
                i,at=pos(p,fit(d.get('seconds'),86400))
                r.update(stage='revision',note=dict(i=i,at=at,text=note[:2000]))
            elif d.get('project') and d.get('renderOnly'):
                r['stage']='presenter'
                r['renderOnly']=True
            self.next(r)
            return self.public(r)

    def next(self,r):
        stage=r['stage']
        if stage=='presenter':
            turns=r['draft']['turns']
            while r['speaker']<len(turns):
                t=turns[r['speaker']]
                if not t.get('file') and r['draft'].get('editStyle')=='signature':
                    # Repeated lines within the same episode share one take.
                    if r['voice']=='narration':voiceover.reuse([t],[])
                    else:signature.reuse([t],[{'turns':turns[:r['speaker']]}],MEDIA)
                if not t.get('file'):break
                r['speaker']+=1
            if r['speaker']==len(turns):
                if r.get('renderOnly'):stage=r['stage']='edit'
                elif r.get('note'):stage=r['stage']='visuals'
                else:stage=r['stage']='creative'
        r['message']='Preparing narration' if stage=='presenter' and r['voice']=='narration' else STAGES[stage]
        if stage=='render':r['percent']=0
        gate=(stage in AGENTS and r['mode']=='assisted' and stage not in r['localStages']) or (
              stage=='presenter' and r['voice'] in ('presenter','narration')) or stage in CREDIT_STEPS
        if gate:
            check(r['mode']=='assisted','Local runs cannot use a provider.')
            r.update(status='waiting',approval={**prompt(r),'token':uid()})
            self.save(r)
        else:self.submit(r)

    def submit(self,r):
        r.update(status='working')
        self.save(r)
        self.live.add(r['id'])
        self.pool.submit(self.run,deepcopy(r))

    def decide(self,key,d):
        with mutex:
            check(isinstance(d,dict),'Invalid decision.')
            path=file_for(key,RUNS)
            check(path.exists(),'Production not found.')
            r=read(path)
            action=d.get('action')
            check(r['status'] in ('waiting','failed'),'This step has already been handled.')
            # Retired routes must never be submitted, even with an old approval token.
            if action!='cancel':
                check(r['stage'] in STAGES, 'This operation has been retired. Stop this run and create a new cut.')
                if action!='switch':models.require_plan(r.get('provider'))
            if action=='cancel':
                r.pop('approval',None)
                r.update(status='cancelled',message='Production stopped')
                self.save(r)
            elif r['status']=='failed':
                check(action in ('resume','skip','local','switch'),'Choose resume or stop.')
                if action=='local':
                    check(r['stage'] in AGENTS,'Local fallback is only available for planning.')
                    r['localStages'].append(r['stage'])
                if action=='switch':
                    check(r['mode']=='assisted' and r['stage'] in AGENTS,'Choose a planning provider.')
                    models.require_plan(d.get('provider'))
                    check(not d.get('model') or re.fullmatch(r'[a-zA-Z0-9][\w.-]{0,90}',d['model']),'Invalid model ID.')
                    r.update(provider=d['provider'],model=d.get('model',''))
                    r['localStages']=[s for s in r['localStages'] if s!=r['stage']]
                r.pop('issue',None)
                if action=='skip':
                    check(r['stage'] in ('stock','license','research'),'This step is required.')
                    self.skip(r)
                self.next(r)
            else:
                gate=r['approval']
                check(d.get('token')==gate['token'],'This approval is no longer current.')
                check(action in ('approve','skip','upload'),'Choose an action.')
                del r['approval']
                r['decisions'].append(dict(at=time.time(),stage=r['stage'],action=action,title=gate['title'],detail=gate['detail']))
                if action=='approve':
                    check(d.get('confirmed') is True and r['mode']=='assisted','Confirm this single operation first.')
                    self.submit(r)
                else:
                    if action=='upload':
                        check(gate.get('upload') and re.fullmatch(r'[a-f0-9]{16}\.(mp4|webm)',d.get('file','')),'Choose a speaker video.')
                        self.attach(r,describe(MEDIA/d['file'],True))
                    else:
                        check(gate.get('skip'),'This step cannot be skipped.')
                        self.skip(r)
                    self.next(r)
            return self.public(r)

    def skip(self,r):
        if r['stage'] in AGENTS:
            r['localStages'].append(r['stage'])
            r['warnings'].append('Used local fallback for '+r['stage']+'.')
        else:
            r['localOnly']=True
            r['webVisuals']=False
            self.finish_shot(r,None)

    def attach(self,r,clip):
        t=r['draft']['turns'][r['speaker']]
        ratio=clip['duration']/t['duration']
        for cut in t['cuts']:
            cut['at']*=ratio
            cut['duration']*=min(1,ratio)
        t.update(clip)
        if r['draft'].get('editStyle')=='signature':
            # Keep each approved or imported take reusable after a stop/restart.
            write(file_for(r['project'],PROJECTS),r['draft'])
        r['speaker']+=1

    def finish_shot(self,r,item):
        s=r['shot']
        if not item and s.get('text') and not r.get('note'):
            item=dict(kind='text',text=s['text'],duration=3)
        if item and insert(r['draft'],s,dict(item,planned=True),True):
            r['changed']=True
        r['shotIndex']+=1
        r.pop('item',None)
        r['stage']='visuals'

    def visual(self,r,update):
        if r['shotIndex']>=len(r['shots']):
            check(not r.get('note') or r.get('changed'),'No matching visual was added. Try another request or use Advanced Editing.')
            r['stage']='edit'
            return
        s=r['shot']=r['shots'][r['shotIndex']]
        update('Finding visual '+str(r['shotIndex']+1)+' of '+str(len(r['shots'])))
        lib=[a for a in self.library() if (MEDIA/a['file']).exists()]
        asset=next((x for x in lib if x['id']==s.get('assetId')),None)
        if not asset and r.get('note'):asset=match(s['query'],lib)
        # The approved research step can suggest news photography. Only bring
        # verified Commons public domain/CC0 results into an edit automatically.
        if not asset and r.get('webVisuals'):
            searched=r.setdefault('commonsQueries',[])
            query=s['query'][:150]
            if query and query not in searched and len(searched)<6:
                searched.append(query)
                try:
                    choices=[x for x in providers.archive(query)
                             if x.get('source','').casefold() in ('commons · public domain','commons · cc0','commons · cc zero')]
                    candidate=match(query,choices)
                    if candidate:
                        asset=self.add_asset(providers.import_asset(candidate))
                except Exception:
                    if 'Commons search unavailable.' not in r['warnings']:r['warnings'].append('Commons search unavailable.')
        if not asset and r['draft'].get('editStyle')=='signature' and not r.get('localOnly'):
            if s['query'] not in r.setdefault('stockQueries',[]):
                r['stockQueries'].append(s['query'])
                r['stage']='stock'
                return
            self.finish_shot(r,None)
            return
        if not asset and not r.get('localOnly'):
            try:
                candidate=match(s['query'],providers.archive(s['query']))
                if candidate:asset=self.add_asset(providers.import_asset(candidate))
            except Exception:
                if 'Commons search unavailable.' not in r['warnings']:r['warnings'].append('Commons search unavailable.')
        if not asset and r.get('localOnly'):
            fallback='Using motion graphics.' if r['draft'].get('narrationOnly') else 'Kept the speaker or motion card.'
            r['warnings'].append('No matching shot for turn '+str(s['i']+1)+'. '+fallback)
        if asset or r.get('localOnly'):self.finish_shot(r,asset)
        else:r['stage']='stock'

    def perform(self,r,update):
        stage=r['stage']
        p=r['draft']
        if stage in AGENTS:
            live=r['mode']=='assisted' and stage not in r['localStages']
            if stage=='director':
                r['brief']=director.direct(r,live)
                r['stage']='research'
            elif stage=='research':
                p['research']=researcher.research(r,self.library(),live)
                if p.get('studioLook') or p.get('narrationOnly'):
                    # After a single approved Research call, Creative can plan
                    # Commons queries even with paid stock and generation off.
                    # Keep localOnly unchanged so misses never trigger paid steps.
                    r['webVisuals']=live and (r.get('webResearch',False) or not r.get('localOnly'))
                    if r['webVisuals']:r['allowDiscovery']=True
                    if r.get('autoHook'):pick_hook(p,'auto',p['research'].get('hooks'))
                    write(file_for(p['id'],PROJECTS),p)
                if p['research']['flags']:r['warnings'].append('Review the flagged lines in Research.')
                if not p['research']['sources']:r['warnings'].append('No relevant references found. Review any factual claims.')
                r['stage']='presenter'
            else:
                if p.get('editStyle')=='signature' and not signature.prepare(p,MEDIA):
                    r['warnings'].append('Some word timings were estimated. Check captions before publishing.')
                r['shots']=creative.compile_edit(r,live)
                if r.get('direction'):
                    reviewer.suggest(r,r['shots'])
                # Persist the completed creative call before any local render.
                r['stage']='graphics' if r.get('direction',{}).get('cards') else 'visuals'
            r['route'].append(dict(stage=stage,provider=r['provider'] if live else 'local'))
        elif stage=='graphics':
            with render_slot:
                r['shots']=reviewer.prepare(r,r['shots'],update)
            r['stage']='visuals'
        elif stage=='revision':
            n=r['note']
            t=p['turns'][n['i']]
            lib=[dict(id=x['id'],title=x['title']) for x in self.library()][:160]
            inp=dict(note=n['text'],at=n['at'],turn=t['text'],speed=t['speed'],zoom=t.get('zoom',1),
                      captionStyle=p['style'],motion=p['motion'],library=lib,cuts=[dict(at=c['at'],title=c.get('title',c.get('text',''))) for c in t['cuts']])
            revise(r,models.direct(dict(op='revise',provider=r['provider'],model=r['model'],input=inp)))
            r['stage']='presenter'
        elif stage=='presenter':
            if r['voice']=='local':
                update('Recording local narration')
                pending=[t for t in p['turns'] if not t.get('file')]
                clips=local_speech.make_takes(pending,MEDIA,models.FF,describe,uid,models.HIDDEN,models.clean())
                for t,clip in zip(pending,clips):t.update(clip)
            elif r['voice']=='narration':
                self.attach(r,voiceover.generate(p['turns'][r['speaker']],update))
            else:
                check(not p.get('narrationOnly'),'Narration cannot start an avatar job.')
                clip=providers.heygen(p['turns'][r['speaker']],update)
                self.attach(r,clip)
        elif stage=='visuals':self.visual(r,update)
        elif stage=='stock':
            s=r['shot']
            options=providers.stock(s['query'])
            item=stock_previews.select(s['query'],options)
            if item and 'inPoint' in item:
                s['inPoint']=item['inPoint']
            if not item:
                item=match(s['query'],options)
                if item:
                    r['warnings'].append('Stock preview scoring was inconclusive. Check the title match before licensing.')
            if item:
                cached=next((a for a in self.library() if a.get('source')=='Magnific' and
                             str(a.get('stockId'))==str(item['id']) and (MEDIA/a['file']).is_file()),None)
                if cached:self.finish_shot(r,cached)
                else:r.update(stage='license',item=item)
            else:
                r['warnings'].append('No suitable stock match. Using motion graphics.' if p.get('narrationOnly') else 'No suitable stock match. Kept the presenter on camera.')
                self.finish_shot(r,None)
        elif stage=='license':
            self.finish_shot(r,self.add_asset(providers.import_asset(r['item'])))
        elif stage=='edit':
            validate(p)
            check(all(t.get('file') for t in p['turns']),'Missing speaker recording.')
            for t in p['turns']:
                t['cuts'].sort(key=lambda c:c['at'])
            if not r.get('renderOnly') and not r.get('note'):
                if p.get('editStyle')=='signature':
                    update('Reviewing the opening, pacing and payoff')
                    reviewer.inspect(r)
                    if not any(step['stage']=='reviewer' for step in r['route']):
                        r['route'].append(dict(stage='reviewer',provider='local'))
                count=director.validate_cut(r)
                r['counts']=dict(turns=len(p['turns']),shots=count,graphics=sum(len(t['graphics'])+len(t.get('scenes',[])) for t in p['turns']),
                                 sources=len(p['research']['sources']))
                if p.get('editStyle')=='signature':
                    if p.get('narrationOnly'):
                        r['counts']['illustrations']=sum(len(t.get('scenes',[])) for t in p['turns'])
                    r['counts']['magnific']=sum(c.get('source')=='Magnific' for t in p['turns'] for c in t['cuts'])
                if any(not c.get('card') for t in p['turns'] for c in t['cuts']):
                    r['warnings'].append('Confirm footage rights before publishing.')
                if not r['route'] or r['route'][-1]['stage']!='editor':
                    r['route'].append(dict(stage='editor',provider='local'))
                p['storyboard'].update(applied=count,route=deepcopy(r['route']),run=r['id'])
                write(file_for(p['id'],PROJECTS),p)
            r['stage']='render'
        elif stage=='render':
            with render_slot:
                if r.get('compareOpenings'):
                    r['outputs']=openers.paired_exports(p,self.render,update)
                    result=r['outputs'][0]
                else:
                    result=self.render(dict(p=p,quality=r['quality'],frame=0),uid(),update)
            r.update(stage='check',output=result)
        elif stage=='check':
            outputs=r.get('outputs') or [r['output']]
            for out in outputs:
                path=EXPORTS/(out['id']+'.mp4')
                info=probe(path)
                video=next(s for s in info['streams'] if s['codec_type']=='video')
                expected=sum(math.floor(30*t['duration']/t['speed']+.5) for t in p['turns'])/30
                expected+=video_hooks.intro_frames(p)/30
                if r['quality']=='test':expected=min(5,expected)
                check(abs(float(info['format']['duration'])-expected)<.25,'Unexpected video duration.')
                check(video['width']*16==video['height']*9,'Expected a vertical video.')
                check(any(s['codec_type']=='audio' for s in info['streams']),'Audio track missing.')
                if r['quality']=='1080':check((video['width'],video['height'])==(1080,1920),'Expected Full HD.')
                samples=ff(['-i',path,'-vn','-ar','4000','-ac','1','-f','s16le','-'])
                check(any(samples),'Audio is silent.')
                out.update(created=time.time(),note=r.get('note',{}).get('text',''),start=0)
                if path.is_file() and p.get('editStyle')=='signature':
                    import reel_checks
                    out['checks']=reel_checks.inspect_export(path)
                    r['warnings'].extend(out['checks']['warnings'])
            if r.get('compareOpenings'):
                import reel_checks
                reel_checks.verify_pair(*(EXPORTS/(o['id']+'.mp4') for o in outputs))
            p['exports']=outputs+[e for e in p['exports'] if e['id'] not in {o['id'] for o in outputs}]
            p.pop('approved',None)
            write(file_for(p['id'],PROJECTS),p)
            r.update(stage='review',status='done',message=STAGES['review'],version=outputs[0]['id'],percent=100)
        else:raise ValueError('Unknown production step.')

    def fail(self,r,reason):
        r.update(status='failed',issue=reason)
        self.save(r)

    def run(self,r):
        def update(msg):
            with mutex:
                if msg.startswith('Rendering · '):
                    r['percent']=int(msg.split(' ')[-1].rstrip('%'))
                    r['message']='Rendering the video'
                else:r['message']=msg
                self.save(r)
        try:
            self.perform(r,update)
            with mutex:
                self.live.discard(r['id'])
                if r['stage']=='review':self.save(r)
                else:self.next(r)
        except Exception as err:
            if isinstance(err,urllib.error.HTTPError):reason='Provider returned HTTP '+str(err.code)+'. Check your account and connection.'
            elif type(err)==ValueError:reason=str(err)[:260]
            else:reason='Could not finish this step ('+type(err).__name__+').'
            with mutex:
                self.live.discard(r['id'])
                self.fail(r,reason)

