"""Self-contained review UI with the original media and free preview references."""
import json
from pathlib import PurePosixPath
from urllib.parse import urlsplit
from .episode import HERE,load,require,fingerprint,FPS


def check_media(url):
    loc=urlsplit(url)
    local=url.startswith('../media/') and len(PurePosixPath(url).parts)==3 and '\\' not in url
    require(local or (loc.scheme=='https' and loc.netloc=='assets.mixkit.co'),'Unexpected review media location')


def keyframe(b,shot,media,pose=None):
    captions=[c for c in b['captions'] if c['start']<shot['stop'] and c['stop']>shot['start']]
    # A representative original caption and a matching frame within its shot.
    cap=next((c for c in captions if c['highlight']),captions[(len(captions)-1)//2])
    if 'overlay_stop' in shot:cap=captions[0]
    a=max(cap['start'],shot['start'])
    z=min(cap['stop'],shot['stop'])
    frame=(a+z)//2 if pose is None else pose
    if pose is not None:
        require(shot['start']<=frame<shot['stop'],'Storyboard frame outside shot')
        cap=next(c for c in captions if c['start']<=frame<c['stop'])
    cutaway=shot['kind']=='cutaway'
    src=media[shot['asset'] if cutaway else shot['host']]
    t=((frame-shot['start']+shot['source_in']) if cutaway else (frame-src['start'])*src['speed'])/FPS
    key=fingerprint([src['id'],src['preview'],t])[:12]
    # Keep short bridge lines and questions complete on a static contact sheet.
    # The playback captions remain individually timed throughout.
    quote=cap
    if pose is not None:
        # Include adjacent words on the static contact sheet where a caption starts mid-thought.
        text=[word for c in captions for word in c['text'].split()]
        motif=shot['motion_key']
        if motif=='care':quote=dict(text=' '.join(text[1:]),highlight=[])
        if motif=='growth':quote=dict(text=' '.join(text[-7:]),highlight=[])
        if motif=='reply':quote=dict(text=captions[0]['text'],highlight=[])
        if motif=='voice':quote=dict(text=' '.join(text[-6:]),highlight=[])
    elif shot.get('view')=='release' and len(captions)>1 and cap==captions[-2] and not cap['highlight']:
        quote=dict(text=cap['text']+' '+captions[-1]['text'],highlight=[])
    elif not cutaway and len(captions)==2 and all(shot['start']<=c['start'] and c['stop']<=shot['stop'] for c in captions):
        x,y=captions
        quote=dict(text=x['text']+' '+y['text'],highlight=x['highlight']+[len(x['text'].split())+n for n in y['highlight']])
    elif not cutaway and len(captions)>1 and cap['highlight'] and cap==captions[-2] and cap['highlight'][-1]==len(cap['text'].split())-1:
        i=cap['highlight'][0]
        quote=dict(text=' '.join(cap['text'].split()[i:])+' '+captions[-1]['text'],highlight=[k-i for k in cap['highlight']])
    return dict(frame=frame,source_time=t,media=src['id'],file='frames/'+key+'.jpg',caption=quote,kind=shot['kind'],
                view=shot.get('view','natural'),overlay=shot.get('overlay','none'),at=shot['start'],until=shot['stop'])


def publish(path,data,board,receipt):
    # The presenter masters are 16:9. Match src/Reel.jsx in the vertical window.
    hosts={k:dict(a,position=('53%' if a['speaker']=='Vimal' else '48%')) for k,a in data['hosts'].items()}
    media={**hosts,**board['assets']}
    for a in media.values():
        check_media(a['preview'])
        check_media(a['poster'])
        if 'url' in a:require(a['url'].startswith(('https://mixkit.co/','../media/')),'Invalid clip source')
    poses={x['start']:x['still'] for x in board.get('motion',{}).get('cues',[])}
    def still(b,s):return keyframe(b,s,media,poses.get(s['start']))
    frames=[]
    for b in board['beats']:
        picks=[s for s in b['shots'] if s['kind']!='presenter'] or [b['shots'][0]]
        if board.get('revision') and b['beat']==1:
            picks=[next((s for s in b['shots'] if s['overlay']=='question' or s.get('motion_key')=='question'),picks[0])]
        frames.append([still(b,shot) for shot in picks])
    review=dict(board=board,media=media,frames=frames,model=receipt['model'] if receipt else '',
                papers={s['id']:s['title'] for s in data['result']['sources']})
    if board.get('revision'):
        review['opener']=[still(b,s) for b in board['beats'][:3] for s in b['shots']
                          if s['start']<board.get('motion',{}).get('stop',board['beats'][2]['stop'])]
    encoded=json.dumps(review,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    js=load(HERE/'board.js')
    css=load(HERE/'board.css')
    if board.get('revision'):
        css+='\n'+load(HERE/'pacing.css')
        js+='\n'+load(HERE/'pacing.js')
    if board.get('motion'):
        css+='\n'+load(HERE/'motion.css')
        js=load(HERE/'motion.js')+'\n'+js
    doc=load(HERE/'board.html').replace('/*CSS*/',css).replace('/*JS*/',js)
    doc=doc.replace('/*DATA*/',encoded)
    (path/'index.html').write_text(doc,encoding='utf8')

