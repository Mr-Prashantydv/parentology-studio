from media import *
import models, providers, threading, webbrowser, sys, urllib.error, time, connect, vault
from flask import Flask, Blueprint, request, send_from_directory, jsonify, abort, current_app, g
from waitress import serve
from concurrent.futures import ThreadPoolExecutor
studio=Blueprint('studio',__name__)
PORT=17945
ORIGIN='http://127.0.0.1:'+str(PORT)
jobs={}
workers=ThreadPoolExecutor(4)
guard=threading.Lock()
def library():return read(DATA/'library.json') if (DATA/'library.json').exists() else []
def add_asset(item):
    with guard:write(DATA/'library.json',[item,*library()])
    return item
def protect():
    if request.host!='127.0.0.1:'+str(PORT):abort(403)
    if request.method=='POST' and (request.headers.get('Origin')!=ORIGIN or request.headers.get('X-Studio')!='1'):abort(403)
    if request.path.startswith('/api') and request.headers.get('Sec-Fetch-Site')=='cross-site':abort(403)
def response(r):
    r.headers['X-Frame-Options']='DENY'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['Referrer-Policy']='no-referrer'
    if request.path.startswith('/api'):r.headers['Cache-Control']='no-store'
    return r
@studio.get('/')
def index():return send_from_directory(ROOT/'dist','index.html')
@studio.get('/assets/<name>')
def assets(name):return send_from_directory(ROOT/'dist/assets',name)
@studio.get('/media/<name>')
def media(name):
    if not re.fullmatch(r'[\w.-]+\.(jpg|jpeg|mp4|webm|webp|png)',name):abort(404)
    if current_app.config['HOSTED'] and name in ('V1.thumb.jpg','N1.thumb.jpg') and not (MEDIA/name).is_file():
        speaker='Vimal' if name.startswith('V') else 'Navnidhi'
        svg=('<svg xmlns="http://www.w3.org/2000/svg" width="540" height="960">'
             '<rect width="100%" height="100%" fill="#244c40"/><circle cx="270" cy="380" r="90" fill="#fff1d0"/>'
             '<g text-anchor="middle" font-family="sans-serif">'
             f'<text x="270" y="411" fill="#244c40" font-size="96">{speaker[0]}</text>'
             f'<text x="270" y="539" fill="#fff1d0" font-size="38">{speaker}</text></g></svg>')
        return current_app.response_class(svg, mimetype='image/svg+xml')
    res=send_from_directory(MEDIA,name)
    res.headers['Access-Control-Allow-Origin']='*'
    return res
@studio.get('/exports/<name>')
def export(name):
    if not re.fullmatch('[a-f0-9]{16}.mp4',name):abort(404)
    return send_from_directory(EXPORTS,name,as_attachment=True,download_name='Parentology-'+name+'.mp4')
@studio.get('/api/state')
def state():
    account = dict(hosted=True,csrf=g.csrf) if current_app.config['HOSTED'] else {}
    return jsonify(projects=[read(f) for f in sorted(PROJECTS.glob('*.json'),key=lambda f:-f.stat().st_mtime)],library=library(),jobs=jobs,**account)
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
def render(d,identifier,update):
    from render_media import source_url
    p=validate(d['p'])
    check(all(t.get('file') for t in p['turns']),'Generate or import all speaker videos first.')
    mode=d['quality']
    check(mode in ['test','720','1080'],'Invalid resolution.')
    write(JOBS/(identifier+'.json'),p)
    update('Preparing Remotion')
    with open(JOBS/(identifier+'.log'),'w') as log, source_url(p, MEDIA) as url:
        proc=sp.Popen([NODE,'render.cjs',identifier,str(PORT),mode,str(max(0,int(d.get('frame',0))))],creationflags=HIDDEN,env=dict(models.clean(),PARENTOLOGY_RENDER_URL=url),stdout=sp.PIPE,stderr=log,text=True)
        for line in proc.stdout:
            if line.strip().isdigit():update('Rendering · '+line.strip()+'%')
            else:log.write(line.replace(url,'[media]/'))
        check(proc.wait()==0,'Render failed. See data/jobs/'+identifier+'.log')
    out=EXPORTS/(identifier+'.mp4')
    info=probe(out)
    check({'audio','video'}<={s['codec_type'] for s in info['streams']},'Missing audio or video.')
    return dict(id=identifier,quality=mode,duration=float(info['format']['duration']),url='/exports/'+out.name)
def execute(d,j):
    state=jobs[j]
    def update(msg):state.update(message=msg)
    try:
        op=d['op']
        if op=='export':result=render(d,j,update)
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
    if current_app.config['HOSTED']:
        check(op!='authorize','Connect media accounts on the host.')
        check(op!='import' or (isinstance(d.get('item'),dict) and isinstance(d['item'].get('source'),str)), 'Missing media source.')
        if op in ('research','revise'):
            check(d.get('provider') in models.PROVIDERS,'Choose a provider.')
        if op=='heygen':
            check((DATA/'hosts.json').is_file() and (DATA/'account.txt').is_file(), 'Configure the presenter and media account on the host first.')
    if op not in ('export','commons') and not (op=='import' and d['item']['source'].startswith('Commons')):
        check(d.get('confirmed') is True,'Confirm provider use first.')
    j=uid()
    jobs[j]=dict(status='busy',message='Working…',op=op,project=d.get('project'))
    workers.submit(execute,d,j)
    return {'id':j}
@studio.get('/api/jobs/<j>')
def job(j):return jobs.get(j,{'error':'Unknown job'})
def create_app(owner=None, site=None):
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
    seed()
    if '--open' in sys.argv:threading.Timer(1,lambda:webbrowser.open(ORIGIN)).start()
    serve(app,host='127.0.0.1',port=PORT,threads=12)

