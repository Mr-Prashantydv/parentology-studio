"""Small, deterministic public searches. The saved session and script are read-only inputs."""
import concurrent.futures
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit, unquote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from .verify_visuals import approved_page, check, normalize, Metadata, UA

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data' / 'visual-research'
OUT = ROOT / 'data' / 'visual-auto'
COMMONS = 'https://commons.wikimedia.org'
MIX = 'https://mixkit.co/free-stock-video/'
CNA = 'https://www.channelnewsasia.com'
# Words in the dialogue trigger a search concept. The expected visual subject is
# expressed in English so the local model can compare frames across providers.
INTENTS = {
    'attention': (r'attention|dhyaan|listen', 'Focused attention',
                  'a parent paying attention to a child, talking or reading together',
                  r'\bread(?:ing)?\b|book|story|talk|listen|conversation|video call'),
    'care': (r'needs|tantrum|caregiver|sooth', 'Everyday care',
             'a parent holding, feeding or soothing a baby', r'feed|bottle|lull|sooth|rocking|\bcomfort(?:ing|s)?\b|holding.*baby'),
    'time': (r'\btime\b|clock|intezaar', 'Passing time',
             'a close up of an analog clock face with hands', r'clock|watch hands|hourglass'),
    'question': (r'irritat|jawab|doubt|self.blame|pasand nahi', 'A question',
                 'a close up of jigsaw puzzle pieces on a table', r'puzzle|jigsaw'),
    'school': (r'kapde|dress|shoe|school uniform', 'Getting ready',
               'a parent helping a child get dressed for school, fixing hair or putting on shoes',
               r'shoe|lace|lacing|sneaker|ready|dress|fixing.*hair|backpack'),
    'study': (r'padhai|homework|study|reading', 'Learning together',
              'a parent and child studying at a table with books, homework or school supplies',
              r'homework|stud(?:y|ies)|school|schoolbag|lesson|teaching|math'),
    'play': (r'saath waqt|waqt bitana|play|shared time', 'Time together',
             'a parent playing a game, walking or doing an activity together with a child',
             r'play|walk|bake|baking|cook|cycling|game|fly|ride|throw|running|recycl|craft|decorating|painting|marshmallow|costume|puzzle'),
    'affection': (r'pyaar|love|hug|affection', 'Affection',
                  'a parent hugging a young child in a warm embrace', r'hug|embrac|cuddl|affection|loving|love|kiss'),
}
PARENT = r'\b(?:fathers?|mothers?|parents?|dads?|moms?|mum|daddy|papa)\b'
CHILD = r'\b(?:daughters?|sons?|child(?:ren)?|kids?|baby|babies|girls?|boys?|toddlers?)\b'
UNSUITABLE = r'\b(?:crying|abuse|violence|distress|naked|nude|bathing|custody|divorce|fight|sick|dying|tragedy|begging|breastfeeding|homeless|orphan|military|royal|protest|funeral|portrait of a man|death|accident|historic|murder)\b'

def load(path):
    return path.read_text(encoding='utf-8-sig')

def save(name, value):
    OUT.mkdir(exist_ok=True)
    target = OUT/name
    tmp = target.with_suffix(target.suffix+'.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(target)

def read(name):
    return json.loads(load(OUT/name))

def seed_data():
    brief = json.loads(load(SOURCE/'brief.json'))
    raw = json.loads(load(SOURCE/'response.txt'))
    if brief != json.loads(load(ROOT/'data/research-review/brief.json')):
        raise ValueError('The saved research runs used different scripts.')
    turns = json.loads(load(ROOT/'data/projects/shared.json'))['turns']
    words, start = [], 0
    for turn in turns:
        words.extend((w['word'], round(start+w['start']/turn['speed'],2)) for w in turn['words'])
        start += round(turn['duration']*30/turn['speed'])/30
    if ' '.join(w for w,_ in words).split() != ' '.join(b['dialogue'] for b in brief['beats']).split():
        raise ValueError('The timed words differ from this episode.')
    return brief['beats'], raw['items'], words

def plan(beats, words):
    matches = {}
    for key,(pattern,label,_,_) in INTENTS.items():
        options = [b for b in beats if re.search(pattern,b['dialogue'],re.I)]
        if not options:
            continue
        # Prefer an explicit cue over the broad opening question.
        b = max(options,key=lambda b:('attention' in b['dialogue'].lower() if key=='attention' else
                                     'needs' in b['dialogue'].lower() if key=='care' else 0))
        seq = [(w,t) for w,t in words if b['start']<=t<b['end']]
        t = next((t for i,(w,t) in enumerate(seq) if re.match(pattern,' '.join(x for x,_ in seq[i:i+3]),re.I)),b['start'])
        matches[key] = dict(label=label, beat=b['beat'], cue=t)
    return matches

def queries(intents, seeds):
    topics = set(intents)
    tags = []
    if topics & {'attention','affection','play'}: tags += ['father','daughter']
    if 'care' in topics: tags += ['mother']
    if topics & {'study','school'}: tags += ['parenting','back-to-school','homework']
    if 'time' in topics: tags += ['clock']
    if 'question' in topics: tags += ['puzzle']
    for tag in tags:
        yield 'broll', MIX+tag+'/'
    evidence = ' '.join(x['scene'] for x in seeds if x['kind']=='news').lower()
    if re.search('father|caregiv|leave',evidence):
        for tag in ('division-of-labour','paternity-leave'):
            yield 'news','https://globalnews.ca/tag/'+tag+'/'
    for pattern,tag in [('paternity|father','paternity-leave'),('caregiv|leave','parental-leave'),('father','fatherhood')]:
        if re.search(pattern,evidence):
            yield 'news', CNA+'/topic/'+tag
    if topics & {'attention','care','affection','play'}:
        for name in ['Fathers_and_daughters','Fathers_and_children','Mothers_and_children']:
            yield 'photo', COMMONS+'/wiki/Category:'+name+'_in_India'

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def public_html(url):
    # Called only on a fixed catalogue query or a validated Commons file page.
    try:
        req = Request(url,headers={'User-Agent':UA})
        with build_opener(NoRedirect()).open(req,timeout=10) as res:
            if res.headers.get_content_type()!='text/html': return 'non-HTML', ''
            return res.status,res.read(2200000).decode('utf-8','replace')
    except HTTPError as e:
        return e.code,''
    except OSError as e:
        return type(e).__name__,''

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a' and dict(attrs).get('href'):
            self.links.append(dict(attrs)['href'])

def file_page(url):
    u = urlsplit(url)
    return (u.netloc=='commons.wikimedia.org' and u.scheme=='https' and not u.query and not u.fragment
            and re.fullmatch(r'/wiki/File:[^/\\?#]+\.(?:jpg|jpeg|png)',unquote(u.path),re.I) is not None)

def name_of(url):
    text = unquote(url.rstrip('/').rsplit('/',1)[-1]).lower()
    return re.sub(r'[-_]+',' ',re.sub(r'(^file:|-\d+$|\.\w+$)','',text))

def global_reports(links, query):
    # Match an official player to the visible title and duration in its own figure.
    articles=list(dict.fromkeys(u for u in links if
        re.fullmatch(r'https://globalnews.ca/news/\d+/[a-z0-9-]+/',u) and
        re.search(r'child-care|paternity-leave|fathers|motherhood|childcare',u)))
    rows=[]
    for article in articles[:2]:
        _, body=public_html(article)
        for figure in re.findall(r'<figure\b.*?</figure>',body,re.S):
            player=re.search(r'data-displayinline="(https://globalnews.ca/video/embed/\d+/)',figure)
            duration=re.search(r'class="c-video__duration">(\d+):(\d+)</time>',figure)
            name=re.search(r'class="c-video__title">([^<]+)</span>',figure)
            if not (name and duration and player):continue
            title=html.unescape(name[1])
            if not re.search('children|childcare|parent|paternity|mother|father',title,re.I):continue
            rows.append(dict(kind='news',url=player[1],found_on=article,query=query,
                             publisher='Global News',title=title,video=dict(name=title,duration=f'PT{duration[1]}M{duration[2]}S')))
            break
    return rows

def listing(pair):
    kind, url = pair
    status, body = public_html(url)
    links = Links()
    links.feed(body)
    if url.startswith('https://globalnews.ca/tag/'):
        rows=global_reports(links.links,url)
        return dict(query=url,status=status,links=len(rows)),rows
    found = {}
    for link in links.links:
        try:
            full = urljoin(url,link)
            valid = ((kind=='broll' and full.startswith(MIX) and re.fullmatch(r'[a-z0-9-]+-\d+/',full[len(MIX):]))
                     or (kind=='news' and full.startswith(CNA+'/watch/') and re.fullmatch(r'[\w/-]+-\d+',urlsplit(full).path) and approved_page(full))
                     or (kind=='photo' and file_page(full)))
            if valid:
                found[normalize(full)] = dict(kind=kind,url=full,found_on=url)
        except ValueError:
            continue
    return dict(query=url,status=status,links=len(found)),list(found.values())

def score(title,key):
    if re.search(UNSUITABLE,title):return 0
    parent,child = bool(re.search(PARENT,title)),bool(re.search(CHILD,title))
    if key in ('time','question'):
        if child or parent or re.search(r'person|couple|man |woman |people|big ben|street|city|family',title):return 0
        return 5+int('close' in title)+int('hands' in title) if re.search(INTENTS[key][3],title) else 0
    if not re.search(INTENTS[key][3],title):return 0
    if not parent and not (key in ('school','study') and 'school' in title) and not (key=='play' and 'family' in title):return 0
    exact = {'study':r'homework|stud(?:y|ies)|school supplies',
             'play':r'playing|game|walking','school':r'shoe|sneaker|hair|dress','affection':r'hug|embrac'}
    return 3+3*int(parent)+int(child)+int('together' in title)+2*int(key in exact and bool(re.search(exact[key],title)))

def select(catalogue, intents, seeds):
    seen = {normalize(s['url']) for s in seeds}
    pool = [r for r in catalogue if normalize(r['url']) not in seen]
    selected = []
    def choose(rows, limit, target):
        for row in rows:
            key=normalize(row['url'])
            if key in seen:continue
            seen.add(key)
            selected.append(dict(row, target=target, origin='Search'))
            limit -= 1
            if not limit:break
    for kind in ('broll','photo'):
        rows = [r for r in pool if r['kind']==kind and not re.search(UNSUITABLE,name_of(r['url']))]
        if kind=='broll':
            for key in intents:
                ranked = [(score(name_of(r['url']),key),r) for r in rows]
                ranked.sort(key=lambda x:-x[0])
                choose([r for n,r in ranked if n],3 if key in ('study','school','attention','affection') else 2,key)
        else:
            def priority(r):
                text=name_of(r['url'])
                if re.search(r'traditional dress|ceremony|wedding|archery|royalty|illustration|painting|statue|book|sculpture',text):return 0
                if not re.search(PARENT,text) or not re.search(CHILD,text):return 0
                return 1+int(len(text)<50)+3*int(any(score(text,k) for k in intents))
            rows = sorted([r for r in rows if priority(r)],key=lambda r:-priority(r))
            for category in dict.fromkeys(r['found_on'] for r in rows):
                choose([r for r in rows if r['found_on']==category],3,'family')
    choose([r for r in pool if r['kind']=='news' and r.get('publisher')=='Global News'],3,'context')
    news = [r for r in pool if r['kind']=='news' and re.search(r'father|parental|childcare|raising.children',r['url'])]
    choose(sorted(news,key=lambda r:('shared' not in r['url'],'father' not in r['url'])),4,'context')
    return selected

def commons(row):
    url = row['url']
    if not file_page(url):return dict(status='manual review')
    status, body = public_html(url)
    if not body:return dict(status=status)
    md=Metadata(url)
    md.feed(body)
    body=body.replace('&#95;','_')
    def field(pattern):
        m = re.search(pattern,body,re.I|re.S)
        return ' '.join(html.unescape(re.sub('<[^>]+>',' ',m[1])).split())[:120] if m else ''
    author=field(r'id="fileinfotpl_aut"[^>]*>.*?</td>\s*<td[^>]*>(.*?)</td>')
    license_name=field(r'class="licensetpl_short"[^>]*>(.*?)</span>')
    license_match=re.fullmatch(r'CC (BY(?:-SA)?) ([0-9]\.[0-9])',license_name)
    img = md.info.get('og:image','')
    result = dict(status=status,title=unquote(url.split('File:')[-1]).replace('_',' '),creator=author,rights=license_name)
    if (author and license_match and img.startswith(('https://thumb.wikimedia.org/wikipedia/commons/thumb/','https://upload.wikimedia.org/wikipedia/commons/'))):
        result.update(image=img,license_url=f'https://creativecommons.org/licenses/{license_match[1].lower()}/{license_match[2]}/')
    return result

def inspect(row):
    url=row['url']
    if file_page(url):
        page=commons(row)
    else:
        page=check(url)
    status=page['status']
    media=page.get('video',{})
    title=media.get('name') or page.get('og:title') or page.get('title') or row.get('title') or name_of(url)
    item={**row,'title':html.unescape(title)[:180],'status':status,
          'publisher':row.get('publisher') or {'photo':'Wikimedia Commons','news':'CNA','broll':'Mixkit'}[row['kind']]}
    if status!=200:
        item['hold']=f'Page check returned {status}'
        if page.get('retry_after'):item['retry_after']=page['retry_after']
    elif row['kind']=='broll':
        if url.startswith(MIX) and page.get('license')=='free' and all(
            (page.get(k) or '').startswith('https://assets.mixkit.co/') for k in ('poster','preview')):
            item.update(preview=page['preview'],poster=page['poster'],rights='Mixkit Free License',formats=page.get('formats',[]),
                        description=media.get('description',''),license_url='https://mixkit.co/license/')
        else:
            item['hold']='Personal use only' if page.get('license')=='personal' else 'No confirmed free stock preview'
    elif row['kind']=='photo':
        if page.get('image'):
            item.update(page)
        else:
            item['hold']='Check credit and permission at source'
    elif row['kind']=='news':
        item['rights']='Editorial reference only'
        if row.get('publisher')=='Global News' and row.get('video') and re.fullmatch(r'https://globalnews.ca/video/embed/\d+/',url):
            item['title']=row['title']
        elif media.get('duration') and re.fullmatch(r'PT(?:\d+H)?(?:\d+M)?(?:\d+S)?',media['duration']) and url.startswith(CNA+'/watch/'):
            item['video']=dict(duration=media['duration'],name=media['name'])
        else:item['hold']='Publisher player unavailable for automated checks'
    return item

def discover():
    from .reel_search import search as portrait_search
    beats,raw,words=seed_data()
    intents=plan(beats,words)
    seeds=[]
    for row in raw:
        if not approved_page(row['url']) or row['kind'] not in ('news','broll','photo'):
            raise ValueError('Review unsupported source before running automated access')
        seeds.append({**row,'origin':'Saved Codex','target':'seed'})
    portrait=portrait_search(intents)
    limited=any(r.get('status')==429 for r in portrait['searches']+portrait['items'])
    preferred={normalize(r['url']):r for r in portrait['items']}
    for seed in seeds:
        if normalize(seed['url']) in preferred:
            preferred[normalize(seed['url'])]['origin']='Saved Codex'
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        searches=(pair for pair in queries(intents,seeds) if not (limited and pair[1].startswith(MIX)))
        pages=list(pool.map(listing,searches))
        unique={normalize(r['url']):r for _,rows in pages for r in rows}
        extra=select(list(unique.values()),intents,seeds+portrait['items'])
        print('Distinct catalogue links:',len(unique),'Selected:',len(extra),'Saved:',len(seeds),flush=True)
        remaining=[r for r in seeds+extra if normalize(r['url']) not in preferred]
        def inspect_remaining(row):
            if limited and row['url'].startswith(MIX):
                return dict(row,status=429,hold='Deferred after publisher rate limit')
            return inspect(row)
        data=portrait['items']+list(pool.map(inspect_remaining,remaining))
        # One bounded second choice from the live catalogue if a whole action
        # was lost to access or licensing. Exclude every page already inspected.
        covered={r['target'] for r in data if 'preview' in r}
        missing={k:v for k,v in intents.items() if k not in covered}
        reserve=select(list(unique.values()),missing,data) if missing else []
        substitutes=[r for r in reserve if r['kind']=='broll'][:5]
        for row in substitutes:row['origin']='Fallback'
        data.extend(pool.map(inspect_remaining,substitutes))
    for i,item in enumerate(data,1):item['id']='v'+str(i)
    save('discovery.json',dict(beats=beats,intents=intents,searches=portrait['searches']+[log for log,_ in pages],
                               catalogue_size=len(set(unique)|set(portrait['catalogue_keys'])),fallbacks=len(substitutes),items=data))
    print('Ready to check:',sum('hold' not in d for d in data),flush=True)

if __name__=='__main__':discover()

