from models import *
from urllib.parse import urlencode
import mcp, hashlib, time, base64, threading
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
def import_asset(item):
    if item['source']=='Magnific':
        with lock:d=tool('magnific','stock_download',id=int(item['id']),type='video')
        blob=download(d.get('url') or d.get('downloadUrl') or d['download_url'])
    elif item['source']=='Generated':
        key=os.getenv('OPENAI_API_KEY')
        check(key,'OpenAI API key missing.')
        d=request('https://api.openai.com/v1/images/generations',dict(model=os.getenv('PARENT_IMAGE_MODEL','gpt-image-2.6-flare'),size='1024x1536',n=1,prompt='Portrait educational parenting B-roll. Fully clothed family, natural light, no typography, no public figures. '+item['title']),{'Authorization':'Bearer '+key})
        blob=base64.b64decode(d['data'][0]['b64_json'])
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
    return {**item,**describe(path),'id':uid(),'preview':None}
def heygen(turn,update):
    with lock:
        key=turn['speaker'][0]
        speaker=read(DATA/'hosts.json')[key]
        text=turn['text'].strip()
        check(0<len(text)<4000 and speaker['name']==turn['speaker'],'Check the script or host.')
        sig=hashlib.sha256((key+text+speaker['look']+speaker['voice']).encode()).hexdigest()[:24]
        receipt=JOBS/(sig+'.receipt')
        state=read(receipt) if receipt.exists() else {}
        wav=JOBS/(sig+'.wav')
        out=MEDIA/(sig+'.mp4')
        if state.get('complete') and out.exists():return {**describe(out,True),'words':state['words']}
        update('Checking HeyGen subscription')
        headers={'Authorization':'Bearer '+mcp.refresh('heygen'),'User-Agent':'python-httpx/0.27.0'}
        profile=request('https://api.heygen.com/v3/users/me',headers=headers)
        d=profile.get('data',profile)
        check(d.get('username')==(DATA/'account.txt').read_text().strip() and d.get('billing_type')=='subscription' and d.get('subscription',{}).get('plan')=='pro','Expected Parentology HeyGen Pro account unavailable.')
        if not state.get('voice'):
            check(not state.get('speechSent'),'Speech submission unresolved. Check HeyGen before generating again.')
            update('Creating voice for '+speaker['name'])
            state['speechSent']=True
            write(receipt,state)
            d=request('https://api.heygen.com/v3/voices/speech',dict(voice_id=speaker['voice'],speed=speaker['speed'],text=text,language='hi',engine='elevenlabs',settings=dict(model_id='eleven_v4')),headers)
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
            audio=wav.read_bytes()
            sha=hashlib.sha256(audio).hexdigest()
            u=tool('heygen','create_asset_upload',filename=wav.name,contentType='audio/wav',sizeBytes=len(audio),checksumSha256=sha)
            request(u['upload_url'],audio,u.get('upload_headers') or {'Content-Type':'audio/wav'},'PUT',raw=True)
            tool('heygen','complete_asset_upload',assetId=u['asset_id'],checksumSha256=sha)
            inp=dict(type='avatar',avatar_id=speaker['look'],audio_asset_id=u['asset_id'],engine=dict(type='heygen-avatar-6'),motion_prompt=speaker['motion'])
            state['avatarSent']=True
            write(receipt,state)
            result=tool('heygen','create_video_from_studio',title='Parentology '+sig,scenes=[dict(type='avatar_video',input=inp)],aspectRatio='16:9',resolution='1080p',serviceTier='default')
            state['video']=result['video_id']
            write(receipt,state)
        for i in range(160):
            update('Waiting for '+speaker['name']+' · '+str(i*12)+'s')
            d=tool('heygen','get_video',videoId=state['video'])
            if d['status']=='completed':
                out.write_bytes(download(d['video_url']))
                result=describe(out,True)
                state['complete']=True
                write(receipt,state)
                return {**result,'words':state['words']}
            check(d['status'] not in ('failed','error'),'HeyGen job failed. Check its status before retrying.')
            time.sleep(12)
        raise ValueError('HeyGen still processing. Start the same turn to resume polling.')
