from pathlib import Path
from time import sleep
import json, os, subprocess as sp, uuid, re, math, array, shutil

ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
DATA=ROOT/'data'
MEDIA=DATA/'media'
PROJECTS=DATA/'projects'
EXPORTS=DATA/'exports'
JOBS=DATA/'jobs'
for d in (MEDIA,PROJECTS,EXPORTS,JOBS): d.mkdir(parents=True,exist_ok=True)
FF=ROOT/'node_modules/ffmpeg-static/ffmpeg.exe'
PROBE=ROOT/'node_modules/ffprobe-static/bin/win32/x64/ffprobe.exe'
NODE=ROOT/'runtime/node.exe'
if os.name!='nt':
    FF=Path(shutil.which('ffmpeg') or '/usr/bin/ffmpeg')
    PROBE=Path(shutil.which('ffprobe') or '/usr/bin/ffprobe')
    NODE=Path(shutil.which('node') or '/usr/bin/node')
if not NODE.is_file():NODE=Path(shutil.which('node') or NODE)
HIDDEN=getattr(sp,'CREATE_NO_WINDOW',0)
def uid():return uuid.uuid4().hex[:16]
def read(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def write(f,d):
    tmp=f.with_suffix('.'+uid()+'.tmp')
    try:
        tmp.write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8')
        # On Windows an open reader can briefly block atomic replacement.
        # Keep the same snapshot. Only repeat the local rename, never a job.
        for delay in (.01,.02,.04,.08,.16,.32,None):
            try:
                tmp.replace(f)
                return
            except PermissionError:
                if delay is None:raise
                sleep(delay)
    finally:
        tmp.unlink(missing_ok=True)
def check(ok,msg):
    if not ok:raise ValueError(msg)
def ff(args):
    return sp.check_output([FF,'-nostdin','-loglevel','error','-y',*args],creationflags=HIDDEN,stderr=sp.DEVNULL,timeout=180)
def probe(path):
    return json.loads(sp.check_output([PROBE,'-v','error','-show_streams','-show_format','-of','json',path],creationflags=HIDDEN,stderr=sp.DEVNULL,timeout=20))
def describe(path,voice=False):
    meta=probe(path)
    check(any(s['codec_type']=='video' for s in meta['streams']),'Choose a video or image.')
    v=next(s for s in meta['streams'] if s['codec_type']=='video')
    image=path.suffix in ['.jpg','.jpeg','.webp','.png']
    duration=4 if image else float(meta['format']['duration'])
    check(.1<duration<=900,'Choose a clip under 15 minutes.')
    thumb=path.with_suffix('.thumb.jpg')
    if not thumb.exists():
        ff(['-ss',str(min(.45,duration/2) if not image else 0),'-i',path,'-frames:v','1','-vf','scale=270:480:force_original_aspect_ratio=increase,crop=270:480',thumb])
    r=dict(file=path.name,thumb=thumb.name,duration=duration,width=v['width'],height=v['height'],kind='image' if image else 'video')
    if voice:
        check(not image and any(s['codec_type']=='audio' for s in meta['streams']),'Speaker clips need video and audio.')
        a=array.array('h',ff(['-i',path,'-vn','-ac','1','-ar','4000','-f','s16le','-']))
        step=max(1,len(a)//round(duration*15))
        levels=[max(map(abs,a[i:i+step])) for i in range(0,len(a),step)]
        r['wave']=[round(100*(v/max(1,max(levels)))**.55) for v in levels]
    return r
def seed():
    if (PROJECTS/'shared.json').exists() or not (MEDIA/'assembly-ready-edl.json').exists():return
    turns=[]
    for key in ('V1','N1'):
        info=describe(MEDIA/(key+'.mp4'),True)
        original=read(MEDIA/'assembly-ready-edl.json')['turns'][key]
        ws=original['words']
        turns.append({**info,'id':uid(),'speaker':'Vimal' if key=='V1' else 'Navnidhi','text':' '.join(w['word'] for w in ws),'words':ws,'speed':1 if key=='V1' else 1.3,'cuts':[]})
    library=[]
    for prefix,title,at in [('positive','Father and son',4.1),('portrait-280','Time together',12.5),('portrait-536','Helping at home',39.1),('portrait-586','Making dinner',None)]:
        path=next(MEDIA.glob(prefix+'*.mp4'))
        clip={**describe(path),'title':title,'source':'Parentology archive','id':uid()}
        library.append(clip)
        if at:turns[1]['cuts'].append({**clip,'at':at,'duration':min(3.8,clip['duration'])})
    write(DATA/'library.json',library)
    write(PROJECTS/'shared.json',dict(id='shared',title='Shared parenting',style='Highlight',motion=True,accent='#ffcb50',turns=turns,notes=[],versions=[],exports=[]))
def validate(p):
    if p.get('videoHook') is not None:
        import video_hooks
        check(p.get('editStyle')=='signature','Use the current reel editor for video hooks.')
        video_hooks.validate(p['videoHook'])
    check(re.fullmatch('[a-z0-9]{1,32}',p['id']) and 0<len(p['turns'])<=120,'Invalid project.')
    narration=p.get('narrationOnly') is True
    if narration:check(not p.get('studioLook') and p.get('editStyle')=='signature','Check the narration format.')
    for t in p['turns']:
        if narration:
            check(t.get('voiceOnly') is True and not t.get('studioLook') and (not t.get('file') or
                (re.fullmatch(r'voice-[a-f0-9]{24}\.m4a',t['file']) and (MEDIA/t['file']).is_file())),
                'Voice-only episodes require a narration track for every line.')
        check(t['speaker'] in ('Vimal','Navnidhi') and .5<=t['speed']<=2 and .1<=t['duration']<=1800,'Check speaker and timing.')
        if 'scenes' in t:
            scenes=t['scenes']
            check(narration and isinstance(scenes,list) and len(scenes)<=len(t['text'].split()),'Invalid illustrations.')
            end=0
            for scene in scenes:
                check(isinstance(scene,dict) and scene.get('kind') in ('vegetable_choice','wash_vegetables')
                      and all(type(scene.get(k)) in (float,int) for k in ('at','end'))
                      and end<=scene['at']<scene['end']<=t['duration']
                      and isinstance(scene.get('items'),list) and 1<=len(scene['items'])<=2
                      and all(isinstance(x,str) and re.fullmatch('[a-z]{1,20}',x) for x in scene['items'])
                      and isinstance(scene.get('title',''),str) and len(scene.get('title',''))<=120,
                      'Check illustration timing and subjects.')
                end=scene['end']
        for item in (t['cuts'] if narration else [t,*t['cuts']]):
            name=item.get('file')
            if name:check(re.fullmatch(r'[\w-]+\.(mp4|webm|jpg|png|webp|jpeg)',name) and (MEDIA/name).is_file(),'Missing local clip.')
    return p

