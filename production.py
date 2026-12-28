"""Durable local production. Each external operation consumes a single decision."""
import math
import re
import threading
import time
import urllib.error
from copy import deepcopy
from pathlib import Path

from media import DATA, PROJECTS, MEDIA, EXPORTS, JOBS, check, read, write, uid, validate, describe, probe, ff
import models
import providers

RUNS = DATA/'production'
RUNS.mkdir(exist_ok=True)
mutex = threading.RLock()
render_slot = threading.Lock()
HOSTS = ('Vimal','Navnidhi')
CREDIT_STEPS = {'research','revision','presenter','stock','license','generate'}
STAGES = {'research':'Researching the script','revision':'Planning your changes',
          'presenter':'Preparing presenters','visuals':'Finding visuals',
          'stock':'Finding visuals','license':'Finding visuals','generate':'Finding visuals',
          'edit':'Editing the video','render':'Rendering the video','check':'Checking the video',
          'review':'Ready for review'}
LABEL = re.compile(r'^\s*\*{0,2}(Vimal|Sir|Navnidhi|Psychologist|Navneeti)\s*\*{0,2}:\*{0,2}\s*',re.I)
def file_for(key,folder=RUNS):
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

def new_project(data):
    turns=parse(data.get('script'),data.get('host','Both'))
    title=str(data.get('title') or '').strip()[:90] or ' '.join(turns[0]['text'].split()[:7])[:70]
    p=dict(id=uid(),title=title,turns=turns,accent='#ffcb50',motion=True,style='Highlight',notes=[],exports=[])
    history=projects()
    metrics=[m for prev in history for m in prev.get('metrics',[]) if 0<=m.get('rate',-1)<=100]
    if metrics:
        best=max(metrics,key=lambda m:m['rate'])
        for k in ('motion','style','accent'):p[k]=best[k]
        for i,t in enumerate(turns):t['speed']=best['body' if i else 'hook']
    # Reuse exact, already-linked recordings only. Text changes require a new take.
    for t in turns:
        existing=next((v for prev in history for v in prev['turns'] if
                       v['speaker']==t['speaker'] and v['text']==t['text'] and
                       v.get('file') and (MEDIA/v['file']).is_file()),None)
        if existing:
            t.update({k:existing[k] for k in ('file','words','duration','wave','thumb','kind') if k in existing})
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
    duration=min(t['duration']-at,3*t['speed'],item['duration'])
    if duration<.25:return False
    remaining=[c for c in t['cuts'] if c['at']+c['duration']<=at or c['at']>=at+duration]
    if not replace and len(remaining)!=len(t['cuts']):return False
    t['cuts']=sorted(remaining+[dict(item,id=uid(),at=at,duration=duration)],key=lambda c:c['at'])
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
    if stage in ('research','revision'):
        billing='Uses your signed-in plan. Extra usage charges may apply.' if r['provider'] in ('codex','claude') else 'Paid API usage. The final charge depends on tokens and tools.'
        task='One research and planning request, including web search, with the script and library titles. Suggested keywords may be sent to Wikimedia Commons.' if stage=='research' else 'One editing request with your note, selected dialogue and library titles. A new visual search may send keywords to Wikimedia Commons.'
        return dict(title=name,detail=task,billing=billing,action='Approve '+('research' if stage=='research' else 'revision'),skip='Skip research' if stage=='research' else '')
    if stage=='presenter':
        t=r['draft']['turns'][r['speaker']]
        return dict(title='HeyGen · '+t['speaker'],detail='Turn '+str(r['speaker']+1)+' of '+str(len(r['draft']['turns']))+' · about '+str(round(t['duration'],1))+' seconds',excerpt=t['text'],billing='One voice recording and one Avatar 6 video for this entire turn. Both can use HeyGen credits. Exact cost unavailable.',action='Approve this take',upload=True)
    if stage=='stock':
        return dict(title='Magnific stock',detail='Search for “'+r['shot']['query']+'”. Downloading a match requires separate approval.',billing='One search through your Magnific account. Plan limits may apply.',action='Approve search',skip='Skip paid visuals')
    if stage=='license':
        item=r['item']
        return dict(title='Magnific download',detail=item['title'],billing='One stock license and download. '+('Reported cost is '+str(item['cost'])+' credits.' if isinstance(item.get('cost'),(int,float)) else 'Exact credit cost unavailable.'),action='Approve download',skip='Skip paid visuals')
    if stage=='generate':
        return dict(title='OpenAI Images API',detail='Generate one portrait image for “'+r['shot']['query']+'”.',billing='One paid image request. Separate from the CLI subscription. Exact cost unavailable.',action='Approve one image',skip='Skip paid visuals')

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
        return {k:r[k] for k in ('id','project','status','stage','updated','message','quality','percent','approval','summary','issue','warnings','version') if k in r}

    def all(self):
        with mutex:
            return [self.public(read(path)) for path in RUNS.glob('*.json')]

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
            check(d.get('provider','codex') in models.PROVIDERS,'Choose a supported model.')
            model=d.get('model','')
            check(not model or re.fullmatch(r'[a-zA-Z0-9][\w.-]{0,90}',model),'Invalid model ID.')
            mode=d.get('quality','1080')
            check(mode in ('test','1080'),'Choose a five-second preview or a full reel.')
            if d.get('project'):
                path=file_for(d['project'],PROJECTS)
                check(path.exists(),'Episode not found.')
                p=validate(read(path))
                check(not self.active(p['id']),'An edit is already in progress. Open it from the library.')
            else:
                p=new_project(d)
                write(file_for(p['id'],PROJECTS),p)
            r=dict(id=uid(),project=p['id'],draft=p,quality=mode,provider=d.get('provider','codex'),model=model,
                   stage='research',speaker=0,shotIndex=0,percent=0,warnings=[],decisions=[],message='')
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
            while r['speaker']<len(turns) and turns[r['speaker']].get('file'):r['speaker']+=1
            if r['speaker']==len(turns):
                r['shots']=shots(r)
                stage=r['stage']='edit' if r.get('renderOnly') else 'visuals'
        r['message']=STAGES[stage]
        if stage in CREDIT_STEPS:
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
            path=file_for(key,RUNS)
            check(path.exists(),'Production not found.')
            r=read(path)
            action=d.get('action')
            check(r['status'] in ('waiting','failed'),'This step has already been handled.')
            if action=='cancel':
                r.pop('approval',None)
                r.update(status='cancelled',message='Production stopped')
                self.save(r)
            elif r['status']=='failed':
                check(action in ('resume','skip'),'Choose resume or stop.')
                r.pop('issue',None)
                if action=='skip':
                    check(r['stage'] in ('stock','license','generate','research'),'This step is required.')
                    self.skip(r)
                self.next(r)
            else:
                gate=r['approval']
                check(d.get('token')==gate['token'],'This approval is no longer current.')
                check(action in ('approve','skip','upload'),'Choose an action.')
                del r['approval']
                r['decisions'].append(dict(at=time.time(),stage=r['stage'],action=action,title=gate['title'],detail=gate['detail']))
                if action=='approve':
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
        if r['stage']=='research':
            r['stage']='presenter'
            r['warnings'].append('Research skipped. Using the available footage and local editing settings.')
        else:
            r['localOnly']=True
            self.finish_shot(r,None)

    def attach(self,r,clip):
        t=r['draft']['turns'][r['speaker']]
        ratio=clip['duration']/t['duration']
        for cut in t['cuts']:
            cut['at']*=ratio
            cut['duration']*=min(1,ratio)
        t.update(clip)
        r['speaker']+=1

    def finish_shot(self,r,item):
        s=r['shot']
        if not item and s.get('text') and not r.get('note'):
            item=dict(kind='text',text=s['text'],duration=3)
        if item and insert(r['draft'],s,item,True):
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
        asset=next((x for x in lib if x['id']==s.get('assetId')),None) or match(s['query'],lib)
        if not asset:
            try:
                candidate=match(s['query'],providers.archive(s['query']))
                if candidate:asset=self.add_asset(providers.import_asset(candidate))
            except Exception:
                if 'Commons search unavailable.' not in r['warnings']:r['warnings'].append('Commons search unavailable.')
        if asset or r.get('localOnly'):self.finish_shot(r,asset)
        else:r['stage']='stock'

    def perform(self,r,update):
        stage=r['stage']
        p=r['draft']
        if stage in ('research','revision'):
            lib=[dict(id=x['id'],title=x['title']) for x in self.library()][:160]
            if stage=='research':
                inp=dict(script=[dict(turn=i+1,speaker=t['speaker'],text=t['text'],duration=t['duration']) for i,t in enumerate(p['turns'])],library=lib)
            else:
                n=r['note']
                t=p['turns'][n['i']]
                inp=dict(note=n['text'],at=n['at'],turn=t['text'],speed=t['speed'],zoom=t.get('zoom',1),
                         captionStyle=p['style'],motion=p['motion'],library=lib,cuts=[dict(at=c['at'],title=c.get('title',c.get('text',''))) for c in t['cuts']])
            d=models.direct(dict(op='research' if stage=='research' else 'revise',provider=r['provider'],model=r['model'],input=inp))
            if stage=='research':p['research']=d
            else:revise(r,d)
            r['stage']='presenter'
        elif stage=='presenter':
            clip=providers.heygen(p['turns'][r['speaker']],update)
            self.attach(r,clip)
        elif stage=='visuals':self.visual(r,update)
        elif stage=='stock':
            s=r['shot']
            options=providers.stock(s['query'])
            item=match(s['query'],options)
            if item:r.update(stage='license',item=item)
            else:r['stage']='generate'
        elif stage in ('license','generate'):
            item=r['item'] if stage=='license' else dict(title=r['shot']['query'],source='Generated',kind='image')
            self.finish_shot(r,self.add_asset(providers.import_asset(item)))
        elif stage=='edit':
            validate(p)
            check(all(t.get('file') for t in p['turns']),'Missing presenter video.')
            for t in p['turns']:
                t['cuts'].sort(key=lambda c:c['at'])
            r['stage']='render'
        elif stage=='render':
            with render_slot:
                result=self.render(dict(p=p,quality=r['quality'],frame=0),uid(),update)
            r.update(stage='check',output=result)
        elif stage=='check':
            out=r['output']
            path=EXPORTS/(out['id']+'.mp4')
            info=probe(path)
            video=next(s for s in info['streams'] if s['codec_type']=='video')
            expected=sum(math.floor(30*t['duration']/t['speed']+.5) for t in p['turns'])/30
            if r['quality']=='test':expected=min(5,expected)
            check(abs(float(info['format']['duration'])-expected)<.25,'Unexpected video duration.')
            check(video['width']*16==video['height']*9,'Expected a vertical video.')
            check(any(s['codec_type']=='audio' for s in info['streams']),'Audio track missing.')
            samples=ff(['-i',path,'-vn','-ar','4000','-ac','1','-f','s16le','-'])
            check(any(samples),'Audio is silent.')
            out.update(created=time.time(),note=r.get('note',{}).get('text',''),start=0)
            p['exports']=[out]+[e for e in p['exports'] if e['id']!=out['id']]
            p.pop('approved',None)
            write(file_for(p['id'],PROJECTS),p)
            r.update(stage='review',status='done',message=STAGES['review'],version=out['id'],percent=100)
        else:raise ValueError('Unknown production step.')

    def fail(self,r,reason):
        r.update(status='failed',issue=reason)
        self.save(r)

    def run(self,r):
        def update(msg):
            with mutex:
                if msg.startswith('Rendering · '):r['percent']=int(msg.split(' ')[-1].rstrip('%'))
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

