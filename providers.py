from models import *
from urllib.parse import urlencode
import mcp, hashlib, time, threading, studio_looks
lock=threading.Lock()
def tool(provider,name,**args):
    res=mcp.call(provider,'tools/call',dict(name=name,arguments=args))
    check(not res.get('isError'),provider+' declined the request. Check the account before retrying.')
    for c in res.get('content',[]):
        if c.get('type')=='text':
            try:d=json.loads(c['text'])
            except ValueError:continue
            check(isinstance(d,dict) and not d.get('error'),provider+' returned an error.')
            return d.get('data',d)
    raise ValueError('Missing provider response.')
def archive(query):
    q=dict(action='query',format='json',generator='search',gsrnamespace=6,gsrsearch=query+' filetype:bitmap',gsrlimit=18,prop='imageinfo',iiprop='url|extmetadata',iiurlwidth=1080)
    data=request('https://commons.wikimedia.org/w/api.php?'+urlencode(q))
    results=[]
    for item in data.get('query',{}).get('pages',{}).values():
        info=item.get('imageinfo',[{}])[0]
        lic=info.get('extmetadata',{}).get('LicenseShortName',{}).get('value','')
        if lic.lower() not in ('public domain','cc0','cc zero'):continue
        src=info.get('thumburl',info.get('url',''))
        if not src.startswith(('https://upload.wikimedia.org/','https://thumb.wikimedia.org/')):continue
        results.append(dict(title=item['title'][5:],source='Commons · '+lic,link=info['descriptionurl'],preview=src,id=uid(),kind='image'))
    return results
def stock(q):
    with lock:r=tool('magnific','stock_search',query=q,content_type='video',orientation='portrait',per_page=8)
    return [dict(id=str(x['id']),title=x['title'],preview=x.get('previewUrl',''),source='Magnific',cost=x.get('creditCost','Check plan'),kind='video') for x in r.get('items',[])]
def download(url):
    return request(url,raw=True,limit=350_000_000)
def check_source(item):
    source=item.get('source') if isinstance(item,dict) else None
    check(isinstance(source,str) and (source=='Magnific' or source.startswith('Commons')),
          'Use Commons, Magnific or upload your own media.')

def import_asset(item):
    check_source(item)
    if item['source']=='Magnific':
        with lock:d=tool('magnific','stock_download',id=int(item['id']),type='video')
        blob=download(d.get('url') or d.get('downloadUrl') or d['download_url'])
    else:
        check(item['preview'].startswith(('https://upload.wikimedia.org/','https://thumb.wikimedia.org/')),'Invalid Commons URL.')
        blob=download(item['preview'])
    path=MEDIA/(uid()+('.mp4' if item['kind']=='video' else '.jpg'))
    if item['kind']=='image':
        temp=path.with_suffix('.raw')
        temp.write_bytes(blob)
        ff(['-i',temp,'-frames:v','1','-q:v','2',path])
        temp.unlink()
    else:path.write_bytes(blob)
    if item['source']=='Magnific':item=dict(item,stockId=str(item['id']))
    return {**item,**describe(path),'id':uid(),'preview':None}
SPEECH = dict(language='hi', engine='elevenlabs', settings=dict(model_id='eleven_v4'))
AVATAR = 'heygen-avatar-6'
RESOLUTION = '1080p'
EXPRESSIONS = {
    'reassuring': 'Soften your gaze on the reassurance. Give one small nod, then hold still while offering a choice.',
    'curious': 'Ask with gentle curiosity. Lift your eyebrows slightly on the question, then pause.',
    'reflective': 'Stay thoughtful and relaxed. Give a small nod on the central point.',
}
TAKE_FIELDS = ('file','words','estimatedWords','duration','wave','thumb','kind','width','height',
               'focusX','focusY','takeKey')


def performance(turn):
    """Resolve an optional direction locally. Editing playback speed never regenerates speech."""
    opts = turn.get('performance', {})
    check(isinstance(opts,dict) and not opts.keys() - {'expression','aspectRatio'},
          'Choose a valid presenter performance.')
    aspect = opts.get('aspectRatio','16:9')
    expression = opts.get('expression','default')
    check(aspect in ('16:9','9:16') and expression in ('default','auto',*EXPRESSIONS),
          'Choose a supported framing and expression.')
    if turn.get('studioLook') is not None:
        studio_looks.digest(turn['studioLook'],turn['speaker'])
        aspect = '9:16'
    if expression == 'auto':
        text = turn['text'].casefold()
        if re.search(r"main yahi+n? h[ou]+n|मैं यहीं हूँ|साथ हूँ|i['’]m here|i am here|safe with me|take your time",text):
            expression = 'reassuring'
        elif '?' in text:
            expression = 'curious'
        else:
            expression = 'reflective'
    if aspect == '16:9' and expression == 'default':
        return {}
    return dict(expression=expression,aspectRatio=aspect)


def performance_label(turn):
    plan = performance(turn)
    look = turn.get('studioLook')
    studio = ' · '+studio_looks.label(look) if look else ''
    if look in ('daylight','midnight'):
        studio += ' studio'
    return studio+(' · '+plan['expression'].title()+' · '+plan['aspectRatio'] if plan else '')


def clear_take(turn):
    for field in (*TAKE_FIELDS,'voiceOnly','narrator'):
        turn.pop(field,None)
    turn['duration'] = max(1.6,len(turn['text'].split())/2.65)


def apply_performance(turns, options):
    """Explicit changes detach the old take. Production still stops at the approval gate."""
    if options is None:
        return
    for turn in turns:
        plan = performance(dict(turn,performance=options))
        if plan != performance(turn):
            clear_take(turn)
        turn['performance'] = plan


def _settings(speaker, plan, studio_look=None):
    motion = speaker.get('motion','').strip()
    direction = EXPRESSIONS.get(plan.get('expression'),'')
    if direction:
        motion = (motion+' '+direction).strip()
    check(len(motion)<=1200,'Shorten the host direction before generating.')
    look = speaker['look'] if studio_look is None else studio_looks.identity(studio_look,speaker['name'])
    return dict(host=speaker['name'],look=look,voice=speaker['voice'],
                speed=float(speaker['speed']),speech=SPEECH,avatar=AVATAR,motion=motion,
                aspectRatio=plan.get('aspectRatio','16:9'),resolution=RESOLUTION)


def take_key(speaker,text,plan=None,studio_look=None):
    turn = dict(text=text,performance=plan or {},studioLook=studio_look,speaker=speaker['name'])
    settings = _settings(speaker,performance(turn),studio_look)
    payload = json.dumps(dict(version=2,text=' '.join(text.split()),settings=settings),sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:24]


def _receipt_key(speaker, text, plan, key):
    """Legacy receipts had no delivery settings. Trust only unchanged host defaults."""
    if plan or (JOBS/(key+'.receipt')).exists():
        return key
    legacy = hashlib.sha256((speaker['name'][0]+text+speaker['look']+speaker['voice']).encode()).hexdigest()[:24]
    receipt = JOBS/(legacy+'.receipt')
    if receipt.is_file():
        if (DATA/'hosts.json').stat().st_mtime_ns <= receipt.stat().st_mtime_ns:
            return legacy
        check(read(receipt).get('complete'),'Earlier submission unresolved. Check HeyGen before generating again.')
    return key


def reuse_takes(turns, history, media):
    """Find an exact recording for this performance, including across older projects."""
    available = {}
    for previous in history:
        for old in previous['turns']:
            name = old.get('file') or ''
            if (not old.get('voiceOnly') and re.fullmatch(r'[\w-]+\.(?:mp4|webm)',name)
                    and (media/name).is_file()):
                available.setdefault((old['speaker'],tuple(old['text'].split())),[]).append(old)
    hosts = read(DATA/'hosts.json') if (DATA/'hosts.json').is_file() else {}
    for turn in turns:
        if turn.get('voiceOnly'):
            clear_take(turn)
        look = turn.get('studioLook')
        if turn.get('file') and look is None:
            continue
        plan = performance(turn)
        # Keep an explicitly attached studio upload on its own turn. apply_look
        # detaches it on a studio change. History below still requires a take key.
        if (not turn.get('takeKey') and re.fullmatch(r'[a-f0-9]{16}\.(?:mp4|webm)',turn.get('file') or '')
                and (media/turn['file']).is_file()):
            continue
        host = hosts.get(turn['speaker'][0])
        key = take_key(host,turn['text'],plan,look) if host and host.get('name')==turn['speaker'] else None
        if turn.get('file'):
            if (key and turn.get('takeKey')==key and turn['file']==key+'.mp4'
                    and (media/turn['file']).is_file()):
                continue
            clear_take(turn)
        for old in available.get((turn['speaker'],tuple(turn['text'].split())),[]):
            if (old.get('studioLook') != look or
                    (look is not None and (not key or old.get('takeKey') != key or old['file'] != key+'.mp4'))):
                continue
            if plan != performance(old):
                continue
            if old.get('takeKey'):
                if old['takeKey'] != key:
                    continue
            elif re.fullmatch(r'[a-f0-9]{24}\.mp4',old['file']):
                if not key or _receipt_key(host,old['text'].strip(),plan,key)+'.mp4' != old['file']:
                    continue
            elif plan:
                continue  # An untagged import cannot stand in for a directed performance.
            break
        else:
            old = cached_take(turn)
        if old:
            turn.update({k:old[k] for k in TAKE_FIELDS if k in old})

def speech_marks(words):
    """Keep only dialogue positions. HeyGen wraps speech in zero-length boundary events."""
    if not isinstance(words,list):return []
    marks=words[:]
    for side,word in ((0,'<start>'),(-1,'<end>')):
        if marks and isinstance(marks[side],dict) and marks[side].get('word')==word:
            marks.pop(side)
    return marks

def _take_result(out,state,key,plan):
    result=describe(out,True)
    if plan.get('aspectRatio')=='9:16':
        check(abs(result['width']/result['height']-9/16)<.005,
              'HeyGen returned unexpected framing. Review the take before trying again.')
    return dict(result, words=speech_marks(state.get('words')), takeKey=key, performance=plan)

def cached_take(turn):
    """Inspect completed local receipts only. Never refresh a session or submit media."""
    path=DATA/'hosts.json'
    if not path.is_file():return None
    speaker=read(path).get(turn['speaker'][0])
    if not speaker or speaker.get('name')!=turn['speaker']:return None
    text=turn['text'].strip()
    plan=performance(turn)
    key=take_key(speaker,text,plan,turn.get('studioLook'))
    sig=_receipt_key(speaker,text,plan,key)
    receipt=JOBS/(sig+'.receipt')
    out=MEDIA/(sig+'.mp4')
    if not receipt.is_file() or not out.is_file():return None
    state=read(receipt)
    if turn.get('studioLook') and (state.get('takeKey') != key or
          state.get('portrait') != studio_looks.identity(turn['studioLook'],turn['speaker'])):
        return None
    if state.get('complete') and state.get('takeKey',key)==key:
        return _take_result(out,state,key,plan)

def _heygen_asset(name, content_type, data):
    sha=hashlib.sha256(data).hexdigest()
    upload=tool('heygen','create_asset_upload',filename=name,contentType=content_type,
                sizeBytes=len(data),checksumSha256=sha)
    request(upload['upload_url'],data,upload.get('upload_headers') or {'Content-Type':content_type},'PUT',raw=True)
    tool('heygen','complete_asset_upload',assetId=upload['asset_id'],checksumSha256=sha)
    return upload['asset_id']

def heygen_session():
    headers={'Authorization':'Bearer '+mcp.refresh('heygen'),'User-Agent':'python-httpx/0.27.0'}
    profile=request('https://api.heygen.com/v3/users/me',headers=headers)
    d=profile.get('data',profile)
    check(d.get('username')==(DATA/'account.txt').read_text().strip() and d.get('billing_type')=='subscription' and d.get('subscription',{}).get('plan')=='pro','Expected Parentology HeyGen Pro account unavailable.')
    return headers

def heygen(turn,update):
    check(not turn.get('voiceOnly'),'Use the voice-only workflow for this line.')
    with lock:
        speaker=read(DATA/'hosts.json')[turn['speaker'][0]]
        text=turn['text'].strip()
        check(0<len(text)<4000 and speaker['name']==turn['speaker'],'Check the script or host.')
        plan=performance(turn)
        look=turn.get('studioLook')
        portrait=studio_looks.portrait(look,speaker['name']) if look is not None else None
        settings=_settings(speaker,plan,look)
        key=take_key(speaker,text,plan,look)
        sig=_receipt_key(speaker,text,plan,key)
        receipt=JOBS/(sig+'.receipt')
        state=read(receipt) if receipt.exists() else {}
        if look is not None:
            check(not state or (state.get('takeKey')==key and state.get('portrait')==settings['look']),
                  'This take belongs to a different portrait. Check the recording first.')
            state['portrait']=settings['look']
        check(state.setdefault('takeKey',key)==key,'This saved take has different settings. Check the recording first.')
        state.update(performance=plan)
        wav=JOBS/(sig+'.wav')
        out=MEDIA/(sig+'.mp4')
        if state.get('complete') and out.exists():return _take_result(out,state,key,plan)
        update('Checking HeyGen subscription')
        headers=heygen_session()
        if portrait is not None and not state.get('image'):
            update('Uploading the '+studio_looks.label(look)+' portrait for '+speaker['name'])
            state['image']=_heygen_asset(studio_looks.filename(look,speaker['name']),'image/png',portrait)
            write(receipt,state)
        if not state.get('voice'):
            check(not state.get('speechSent'),'Speech submission unresolved. Check HeyGen before generating again.')
            update('Creating voice for '+speaker['name'])
            state['speechSent']=True
            write(receipt,state)
            d=request('https://api.heygen.com/v3/voices/speech',dict(voice_id=settings['voice'],speed=settings['speed'],text=text,**settings['speech']),headers)
            data=d.get('data',d)
            tmp=wav.with_suffix('.audio')
            tmp.write_bytes(download(data['audio_url']))
            ff(['-i',tmp,'-ar','48000','-ac','1','-c:a','pcm_s16le',wav])
            tmp.unlink()
            state.update(voice=True,words=data.get('word_timestamps',[]))
            write(receipt,state)
        if not state.get('video'):
            check(not state.get('avatarSent'),'Avatar submission unresolved. Check HeyGen before generating again.')
            update('Uploading narration')
            audio_id=_heygen_asset(wav.name,'audio/wav',wav.read_bytes())
            inp=dict(audio_asset_id=audio_id,engine=dict(type=settings['avatar']),motion_prompt=settings['motion'])
            state['avatarSent']=True
            write(receipt,state)
            if portrait is not None:
                # Studio's avatar_video scene requires a saved look. The image API
                # animates one portrait with our exact ElevenLabs recording instead.
                payload=dict(type='image',image=dict(type='asset_id',asset_id=state['image']),
                             aspect_ratio=settings['aspectRatio'],resolution=settings['resolution'],
                             title='Parentology '+sig,service_tier='default',**inp)
                response=request('https://api.heygen.com/v3/videos',payload,headers)
                result=response.get('data',response)
            else:
                inp.update(type='avatar',avatar_id=settings['look'])
                result=tool('heygen','create_video_from_studio',title='Parentology '+sig,scenes=[dict(type='avatar_video',input=inp)],aspectRatio=settings['aspectRatio'],resolution=settings['resolution'],serviceTier='default')
            state['video']=result['video_id']
            write(receipt,state)
        for i in range(160):
            update('Waiting for '+speaker['name']+' · '+str(i*12)+'s')
            d=tool('heygen','get_video',videoId=state['video'])
            if d['status']=='completed':
                out.write_bytes(download(d['video_url']))
                result=_take_result(out,state,key,plan)
                state['complete']=True
                write(receipt,state)
                return result
            check(d['status'] not in ('failed','error'),'HeyGen job failed. Check its status before retrying.')
            time.sleep(12)
        raise ValueError('HeyGen still processing. Start the same turn to resume polling.')
