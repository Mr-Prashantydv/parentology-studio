from media import *
import models, providers, threading, webbrowser, sys, urllib.error, time, connect, vault
import production, local_speech, stock_archive, openers, insights
import studio_looks, script_brief, model_catalog, export_store, video_hooks
from flask import Flask, Blueprint, request, send_from_directory, jsonify, abort, current_app, g
from waitress import serve
from concurrent.futures import ThreadPoolExecutor
studio=Blueprint('studio',__name__)
PORT=17951 if '--studio-port' in sys.argv else 17947 if '--alternate-port' in sys.argv else 17945
ORIGIN='http://127.0.0.1:'+str(PORT)
jobs={}
workers=ThreadPoolExecutor(4)
guard=threading.Lock()
def saved_assets():return read(DATA/'library.json') if (DATA/'library.json').exists() else []
def library():
    saved=saved_assets()
    existing={str(item.get('stockId')) for item in saved}
    return saved+[item for item in stock_archive.entries() if item['stockId'] not in existing]
def add_asset(item):
    with guard:write(DATA/'library.json',[item,*saved_assets()])
    return item
def protect():
    if request.host!='127.0.0.1:'+str(PORT):abort(403)
    if request.method=='POST' and (request.headers.get('Origin')!=ORIGIN or request.headers.get('X-Studio')!='1'):abort(403)
    if request.path.startswith(('/api/', '/media/', '/exports/')):
        if request.headers.get('Sec-Fetch-Site') not in (None,'none','same-origin'):abort(403)
        if request.headers.get('Origin') not in (None,ORIGIN):abort(403)
def response(r):
    r.headers['X-Parentology-Composer']='1'
    r.headers['X-Parentology-Workflow']='1'
    r.headers['X-Parentology-Signature']='1'
    r.headers['X-Parentology-Openings']='1'
    r.headers['X-Frame-Options']='DENY'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['Referrer-Policy']='no-referrer'
    if request.path.startswith(('/api/', '/media/', '/exports/')):
        r.headers['Cache-Control']='private, no-store'
        r.headers['Cross-Origin-Resource-Policy']='same-origin'
    return r
@studio.get('/')
def index():return send_from_directory(ROOT/'dist','index.html')
@studio.get('/assets/<name>')
def assets(name):return send_from_directory(ROOT/'dist/assets',name)
@studio.get('/media/<name>')
def media(name):
    if not re.fullmatch(r'[\w.-]+\.(jpg|jpeg|mp4|webm|webp|png)|voice-[a-f0-9]{24}\.m4a',name):abort(404)
    if name in ('V1.thumb.jpg','N1.thumb.jpg') and not (MEDIA/name).is_file():
        speaker='Vimal' if name.startswith('V') else 'Navnidhi'
        svg=('<svg xmlns="http://www.w3.org/2000/svg" width="540" height="960">'
             '<rect width="100%" height="100%" fill="#244c40"/><circle cx="270" cy="380" r="90" fill="#fff1d0"/>'
             '<g text-anchor="middle" font-family="sans-serif">'
             f'<text x="270" y="411" fill="#244c40" font-size="96">{speaker[0]}</text>'
             f'<text x="270" y="539" fill="#fff1d0" font-size="38">{speaker}</text></g></svg>')
        return current_app.response_class(svg, mimetype='image/svg+xml')
    return send_from_directory(MEDIA,name)
@studio.get('/exports/<name>')
def export(name):
    if not export_store.downloadable(EXPORTS,name):abort(404)
    return send_from_directory(EXPORTS,name,as_attachment=True,download_name='Parentology-'+name)
@studio.get('/api/models/<provider>')
def planning_models(provider):
    return jsonify(model_catalog.listing(provider))
@studio.get('/api/exports')
def list_exports():
    with production.mutex:
        return jsonify(export_store.listing(PROJECTS,EXPORTS,production.RUNS,jobs))
@studio.post('/api/exports/<identifier>/delete')
def delete_export(identifier):
    with production.mutex:
        return jsonify(export_store.remove(identifier,request.get_json(),PROJECTS,EXPORTS,production.RUNS,jobs))
@studio.get('/api/state')
def state():
    account = dict(hosted=True,csrf=g.csrf) if current_app.config['HOSTED'] else {}
    pending=[x for x in pipeline.all() if x['status'] in ('waiting','working','failed')]
    looks=[look for look in studio_looks.LOOKS if studio_looks.available(look)]
    return jsonify(signature=True,openings=True,videoHooks=video_hooks.installed(),studioLooks=looks,projects=[read(f) for f in sorted(PROJECTS.glob('*.json'),key=lambda f:-f.stat().st_mtime)],library=library(),jobs=jobs,
                   productions=pending,offlineSpeech=local_speech.installed(),
                   narrationReady=(DATA/'hosts.json').is_file(),**account)
@studio.post('/api/script-preview')
def script_preview():
    d=request.get_json()
    check(isinstance(d,dict),'Paste a script first.')
    return jsonify(script_brief.brief(d.get('script'),d.get('host','Both')))

@studio.post('/api/video-hooks')
def analyze_hook():
    request.max_content_length=121*1024**2
    return jsonify(video_hooks.begin(request.form,request.files.get('video'),workers))

@studio.get('/api/video-hooks/<key>')
def hook_status(key):
    return jsonify(video_hooks.state(key))

@studio.get('/api/video-hooks/<key>/preview')
def hook_preview(key):
    path=video_hooks.preview(key)
    return send_from_directory(path.parent,path.name,conditional=True)

@studio.post('/api/video-hooks/<key>/clip')
def hook_clip(key):
    return jsonify(video_hooks.clip(key,request.get_json()))

@studio.post('/api/studio-drafts')
def studio_draft():
    d=request.get_json()
    check(isinstance(d,dict),'Provide a script.')
    recordings=d.get('recordingsOnly') is True
    narration=d.get('voice')=='narration'
    check(sum((recordings,'studioLook' in d,narration))==1,'Choose narration, a studio or your own recordings.')
    options={'voice':'narration'} if narration else {'recordingsOnly':True} if recordings else {'studioLook':d['studioLook']}
    with production.mutex:
        p=production.new_project(dict(script=d.get('script'),title=d.get('title'),
            host=d.get('host','Both'),hook=d.get('hook','auto'),videoHook=d.get('videoHook'),
            editStyle='signature',useMetrics=d.get('useMetrics') is True,**options))
        write(PROJECTS/(p['id']+'.json'),p)
    return jsonify(p)
@studio.get('/api/providers')
def providers_state():
    result={n:models.status(n) for n in models.PROVIDERS}
    for key in ('magnific','heygen'):
        try:result[key]='Session saved' if vault.load(key+'.tokens').get('_exp',0)>time.time() else 'Refresh needed'
        except Exception:result[key]='Sign in'
    return result
def bad(e):return {'error':str(e)},400
@studio.post('/api/agent-review')
def agent_review():
    if current_app.config['HOSTED']:
        return {'error':'The recorded test is available in the original desktop workspace.'},404
    check(request.get_json()=={'project':'shared','mode':'replay'},
          'Only the saved Shared Parenting review is available here.')
    from director_lab.workflow import run
    try:
        result=run()
    except FileNotFoundError:
        raise ValueError('Missing local review input. No provider was contacted.') from None
    return jsonify(review=result['review'],storyboard=result['storyboard'])
@studio.post('/api/save')
def save():
    project=validate(request.get_json())
    if 'studioLook' in project:
        check(studio_looks.known(project['studioLook']) and
              all(t.get('studioLook')==project['studioLook'] for t in project['turns']),
              'Keep both speakers in the selected studio.')
        if project.get('openingHook') and not any(project['openingHook'] in t['text'] for t in project['turns']):
            project.pop('openingHook',None)
    insights.validate_exports(project.get('exports',[]))
    with production.mutex:
        check(not pipeline.active(project['id']),'This cut is being made. Wait until it is ready before editing.')
        export_store.merge_saved(project,PROJECTS)
        write(PROJECTS/(project['id']+'.json'),project)
    return {'ok':True}
@studio.post('/api/upload')
def upload():
    f=request.files['file']
    ext=Path(f.filename).suffix.lower()
    check(ext in ('.mp4','.webm','.jpg','.jpeg','.png','.webp'),'Use MP4, WebM, JPEG, PNG or WebP.')
    path=MEDIA/(uid()+ext)
    f.save(path)
    speaker=request.form.get('role')=='speaker'
    try:info=describe(path,speaker)
    except Exception:
        path.unlink(missing_ok=True)
        raise ValueError('Invalid media. Speaker video needs an audio track.')
    if speaker:return info
    return add_asset(dict(**info,id=uid(),title=Path(f.filename).stem[:90],source='Uploaded'))
def render(d,identifier,update,*,comparison=False):
    from render_media import source_url
    from contextlib import nullcontext
    p=validate(d['p'])
    check(all(t.get('file') for t in p['turns']),'Record or import each speaker first.')
    mode=d['quality']
    check(mode in ['test','720','1080'],'Invalid resolution.')
    write(JOBS/(identifier+'.json'),p)
    frame=str(max(0,int(d.get('frame',0))))
    native=(p.get('editStyle')=='signature' and all(
        (c.get('kind')=='video' or (p.get('narrationOnly') and c.get('kind')=='image')) and c.get('file') for t in p['turns'] for c in t['cuts']))
    command=([NODE,'render_signature.mjs',identifier,mode,frame] if native else
             [NODE,'render.cjs',identifier,str(PORT),mode,frame])
    if comparison:
        other=d['alternateId']
        check(native and mode=='1080' and re.fullmatch(r'[0-9a-f]{16}',other) and other!=identifier,
              'Opening comparisons require saved video footage.')
        write(JOBS/(other+'.json'),validate(d['alternate']))
        command.extend([other,str(openers.FRAMES)])
    update('Rendering the video' if native else 'Preparing Remotion')
    with open(JOBS/(identifier+'.log'),'w') as log, (nullcontext(None) if native else source_url(p,MEDIA)) as url:
        env=models.clean()
        if url:env['PARENTOLOGY_RENDER_URL']=url
        with sp.Popen(command,creationflags=HIDDEN,env=env,stdout=sp.PIPE,stderr=log,text=True) as proc:
            for line in proc.stdout:
                if line.strip().isdigit():update('Rendering · '+line.strip()+'%')
                else:log.write(line.replace(url,'[media]/') if url else line)
            check(proc.wait()==0,'Render failed. See data/jobs/'+identifier+'.log')
    out=EXPORTS/(identifier+'.mp4')
    extras={}
    if p.get('editStyle')=='signature':
        import mixdown
        total=sum(max(1,math.floor(t['duration']*30/t['speed']+.5)) for t in p['turns'])
        total+=video_hooks.intro_frames(p)
        first=min(max(0,int(d.get('frame',0))),max(0,total-150)) if mode=='test' else 0
        update('Balancing voices and sound effects')
        mixdown.finish(p,out,first,min(150,total) if mode=='test' else total)
        extras=dict(subtitles='/exports/'+identifier+'.srt',shots='/exports/'+identifier+'.csv')
    info=probe(out)
    check({'audio','video'}<={s['codec_type'] for s in info['streams']},'Missing audio or video.')
    result=dict(id=identifier,quality=mode,duration=float(info['format']['duration']),url='/exports/'+out.name,**extras)
    if comparison:
        # Reuse the identical AAC stream, including any subtle sound cues.
        target=EXPORTS/(other+'.mp4')
        tmp=target.with_suffix('.mix.mp4')
        try:
            ff(['-i',target,'-i',out,'-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',tmp])
            tmp.replace(target)
        finally:
            tmp.unlink(missing_ok=True)
        result['alternate']=dict(id=other,quality=mode,duration=float(probe(target)['format']['duration']),
                                 url='/exports/'+target.name,subtitles='/exports/'+other+'.srt',
                                 shots='/exports/'+other+'.csv')
    return result

def render_production(d,identifier,update):
    # Only an internal production can allocate a second export path.
    return render(d,identifier,update,comparison='alternate' in d)

pipeline=production.Production(workers,render_production,library,add_asset)

@studio.post('/api/productions')
def make_reel():
    d=request.get_json()
    with production.mutex:
        if isinstance(d,dict) and d.get('project'):
            check(not any(j['op']=='export' and j['status']=='busy' and j['project']==d['project']
                          for j in jobs.values()),'Finish the export before making another cut.')
        return jsonify(pipeline.start(d))

@studio.get('/api/productions/<key>')
def production_state(key):
    return jsonify(pipeline.get(key))

@studio.post('/api/productions/<key>/decision')
def production_decision(key):
    decision=request.get_json()
    if isinstance(decision,dict) and decision.get('action')=='approve':
        pending=pipeline.get(key)
        if pending['stage']=='presenter':
            check(pending.get('voice')=='narration' or studio_looks.known(pending.get('studioLook')),
                  'Choose a studio look in Create before recording a new take.')
            if current_app.config['HOSTED']:
                check((DATA/'hosts.json').is_file() and (DATA/'account.txt').is_file(),'Configure the presenters on the host first.')
    return jsonify(pipeline.decide(key,decision))

def execute(d,j):
    state=jobs[j]
    def update(msg):state.update(message=msg)
    try:
        op=d['op']
        if op=='export':
            result=render(d,j,update)
            with production.mutex:
                export_store.record_manual(d['project'],result,PROJECTS,EXPORTS)
                state.update(status='done',result=result)
            return
        elif op in ('research','revise'):result=models.direct(d)
        elif op=='authorize':result=connect.authorize(d['provider'],update)
        elif op=='commons':result=providers.archive(d['query'])
        elif op=='magnific':result=providers.stock(d['query'])
        elif op=='import':result=add_asset(providers.import_asset(d['item']))
        elif op=='heygen':result=providers.heygen(d['turn'],update)
        else:raise ValueError('Unknown operation.')
        state.update(status='done',result=result)
    except urllib.error.HTTPError as e:
        state.update(status='error',error='Service returned HTTP '+str(e.code)+'. Check access, credits and the selected model. No automatic retry.')
    except ValueError as e:state.update(status='error',error=str(e)[:220])
    except Exception as e:state.update(status='error',error=type(e).__name__+' during '+d['op']+'. Check the connection or account before retrying.')
@studio.post('/api/jobs')
def start():
    d=request.get_json()
    check(isinstance(d,dict) and d.get('op') in ('export','research','revise','authorize','commons','magnific','import','heygen'),'Unsupported operation.')
    op=d['op']
    if op=='export':
        p=d.get('p')
        check(isinstance(p,dict) and p.get('id') and d.get('project',p['id'])==p['id'],
              'Select a saved project to export.')
        d['project']=p['id']
        check(production.file_for(p['id'],PROJECTS).is_file(),'Save your project before exporting.')
    if op=='heygen':
        turn=d.get('turn')
        check(isinstance(turn,dict) and studio_looks.known(turn.get('studioLook')),
              'Choose a studio for the new recording first.')
        if d.get('project'):
            project=read(production.file_for(d['project'],PROJECTS))
            check(project.get('studioLook')==turn['studioLook'] and
                  any(t['text']==turn.get('text') and t['speaker']==turn.get('speaker')
                      for t in project['turns']), 'The script or studio has changed. Reopen the project.')
    if op in ('research','revise'):models.require_plan(d.get('provider'))
    if op=='import':providers.check_source(d.get('item'))
    if current_app.config['HOSTED']:
        check(op!='authorize','Connect media accounts on the host.')
        if op=='heygen':
            check((DATA/'hosts.json').is_file() and (DATA/'account.txt').is_file(), 'Configure the presenter and media account on the host first.')
    if op not in ('export','commons') and not (op=='import' and d['item']['source'].startswith('Commons')):
        check(d.get('confirmed') is True,'Confirm provider use first.')
    j=uid()
    with production.mutex:
        if op=='export':
            check(not pipeline.active(d['project']),'Finish the current production before exporting.')
        jobs[j]=dict(status='busy',message='Working…',op=op,project=d.get('project'))
    workers.submit(execute,d,j)
    return {'id':j}
@studio.get('/api/jobs/<j>')
def job(j):return jobs.get(j,{'error':'Unknown job'})
def create_app(owner=None, site=None):
    video_hooks.cleanup()
    service=Flask(__name__,static_folder=None)
    service.config.update(MAX_CONTENT_LENGTH=360*1024**2, HOSTED=False)
    if owner is None:
        service.before_request(protect)
    else:
        from owner_auth import install
        install(service, owner, site)
    service.after_request(response)
    service.register_error_handler(ValueError,bad)
    service.register_blueprint(studio)
    return service

app=create_app()

if __name__=='__main__':
    models.limit_environment()
    pipeline.recover()
    seed()
    if '--open' in sys.argv:threading.Timer(1,lambda:webbrowser.open(ORIGIN)).start()
    serve(app,host='127.0.0.1',port=PORT,threads=12)

