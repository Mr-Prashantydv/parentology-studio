"""Portrait-first catalogue search. The exact format is verified again after playback."""
from collections import Counter
import json
import time
import re
from .discovery import MIX, ROOT, UNSUITABLE, CHILD, PARENT, listing, score, inspect, name_of, normalize

TOPICS = {
    'attention': ('mother','storytime','daughter'),
    'care': ('baby','motherhood','mother-and-child'),
    'time': ('clock','watch'),
    'question': ('puzzle','question-mark','rubiks-cube'),
    'school': ('back-to-school','parenting'),
    'study': ('homework','school-supplies'),
    'play': ('dad','family','kids'),
    'affection': ('happy-family','mother','daughter'),
}
LIMITS = dict(attention=5, care=4, time=4, question=3, school=4, study=4, play=7, affection=4)

def exact_vertical(width,height):
    return width>=540 and height>=960 and width*16==height*9

def full_hd(formats):
    return any(w>=1080 and exact_vertical(w,h) for w,h in formats)

def aspect(row):
    stats=row.get('check',{})
    w,h=stats.get('width',0),stats.get('height',0)
    if exact_vertical(w,h):return '9:16'
    if w and 9*w==16*h:return '16:9'
    return 'Other'

def queries(intents):
    tags=dict.fromkeys(t for key in intents for t in TOPICS.get(key,()))
    return [('broll',MIX+'discover/'+tag+'/?orientation=vertical') for tag in tags]

def relevance(title,key):
    if re.search(UNSUITABLE,title):return 0
    if key=='care' and care_evidence(title):return 9
    if key=='question':
        if re.search(CHILD+'|'+PARENT+r'|\bfamily\b',title):return 0
        return 7 if re.search(r'puzzle|jigsaw|rubik|question mark',title) else 0
    if key=='study' and not re.search(r'supplies|studies|homework|studying|teaching|lesson|schoolwork|math',title):return 0
    if key=='time' and re.search('watch|stopwatch',title) and not re.search('watching|woman|man |smart',title):
        return 6
    if key=='play' and re.search(r'recycl|marshmallow|costume|family walk|playing|a puzzle',title) and re.search(PARENT+'|family',title):
        return 10
    base=score(title,key)
    if not base:return 0
    if re.search(r'christmas|santa|halloween|birthday',title):base-=3
    return max(0,base)

def care_evidence(text):
    # A child alone or a generic family caption is insufficient.
    return bool(re.search(PARENT,text,re.I) and re.search(
        r'feed(?:ing|s)?\b|sooth|rocking|cradl|asleep on (?:her|his|their) lap|(?:daughter|son|child|baby) in (?:her|his|their) arms|comforting|carrying (?:a |her |his )?baby',
        text,re.I))

def apply_care_context(row):
    evidence=' '.join((row.get('title',''),row.get('description','')))
    if row['target'] in ('play','affection') and care_evidence(evidence):
        row.update(target='care',evidence=evidence[:360])
    return row

def choose(rows,intents):
    # Give an action its own slots. A high volume of clocks must not displace family scenes.
    pools={k:[] for k in intents}
    for row in rows:
        title=name_of(row['url'])
        if not pools:break
        weight,k=max((relevance(title,key),key) for key in pools)
        if weight:
            pools[k].append((weight,row))
    selected=[]
    for key,group in pools.items():
        used=Counter()
        while group and sum(used.values())<LIMITS[key]:
            def style(t):
                for pat in (r'recycl',r'stor(?:y|ies)',r'christmas',r'marshmallow',r'packing',r'watch',r'backpack',r'clock'):
                    if re.search(pat,t):return pat
                return t
            def order(v):
                name=name_of(v[1]['url'])
                return v[0]-used[style(name)]*3
            pick=max(group,key=order)
            group.remove(pick)
            family=style(name_of(pick[1]['url']))
            if used[family]>=3:continue
            used[family]+=1
            selected.append(dict(pick[1],target=key,origin='Portrait search',reel=True))
    return selected

def inspect_portrait(row):
    item=inspect(row)
    if 'hold' not in item and not full_hd(item.get('formats',[])):
        item['hold']='No advertised 9:16 source at 1080 × 1920 or higher'
    if 'hold' not in item:
        item['listed_size']=max([w,h] for w,h in item['formats'] if exact_vertical(w,h))
        if item['target']=='question' and re.search(CHILD+'|'+PARENT, item.get('description','').lower()):
            item['hold']='Use a neutral object for this line'
    return item

def recent_search(intents):
    # Reuse same-episode metadata for a short time. Verify every preview afresh.
    path=ROOT/'data/visual-reels-05/mixkit.json'
    if not path.is_file() or time.time()-path.stat().st_mtime>3600:return None
    try:
        data=json.loads(path.read_text(encoding='utf8'))
        if time.time()-data.get('queried_at',path.stat().st_mtime)>3600:return None
        if data['intents']!=intents:return None
        if [s['query'] for s in data['searches'] if s['status']==200]!=[q for _,q in queries(intents)]:return None
        for a in data['items']:
            if not re.fullmatch(re.escape(MIX)+r'[a-z0-9-]+-\d+/',a['url']):return None
            if 'hold' not in a and not all(a[k].startswith('https://assets.mixkit.co/') for k in ('preview','poster')):return None
        data.setdefault('queried_at',path.stat().st_mtime)
        return data
    except (KeyError,ValueError,TypeError,OSError):
        return None

def search(intents):
    cache=recent_search(intents)
    if cache:
        choices=cache['items']
        data={k:cache[k] for k in ('searches','catalogue_size','queried_at')}
        data['catalogue_keys']=cache.get('catalogue_keys',[])
        if not data['catalogue_keys']:
            data['catalogue_keys']=[normalize(r['url']) for r in choices]
    else:
        catalogue={}
        logs=[]
        for query in queries(intents):
            log,rows=listing(query)
            logs.append(log)
            if log['status']==429:break
            for r in rows:catalogue.setdefault(normalize(r['url']),r)
            time.sleep(.65)
        choices=choose(catalogue.values(),intents)
        data=dict(searches=logs,catalogue_size=len(catalogue),catalogue_keys=list(catalogue),queried_at=time.time())
    items=[]
    limited=any(log['status']==429 for log in data['searches'])
    for row in choices:
        if cache and row.get('status')==200:
            items.append(dict(row,cached_metadata=True))
            continue
        request={k:row[k] for k in ('url','kind','target','found_on','origin','reel')}
        if limited:
            items.append(dict(request,title=name_of(row['url']),status=429,hold='Deferred after publisher rate limit'))
            continue
        time.sleep(1.2)
        item=inspect_portrait(request)
        items.append(item)
        limited=item['status']==429
    data['items']=items
    if not cache or any(not a.get('cached_metadata') for a in items):
        path=ROOT/'data/visual-reels-05/mixkit.json'
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(dict(data,intents=intents),ensure_ascii=False,indent=2),encoding='utf8')
    return data

