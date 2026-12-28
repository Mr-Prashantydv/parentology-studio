"""Isolated free sources for portrait search. No credentials or media acquisition."""
from html import unescape
import json
import re
import subprocess
import sys
from urllib.parse import urlsplit, unquote
from .discovery import ROOT, COMMONS, load, public_html, UNSUITABLE, normalize

ARCHIVE='Parentology archive'
PEXELS='Pexels'
WIKI='Wikimedia Commons'
CATALOGUE='https://huggingface.co/datasets/ITOCJ/pexelvideos'
INDEX=ROOT/'data/stock-catalogs/PexelVideos.parquet.gzip'
MEDIA=ROOT/'data/media'
RESULTS=ROOT/'data/visual-reels-05'
CREDIT='https://www.pexels.com/license/'
CC='https://creativecommons.org/'
INDEX_LOG='Pexels vertical index'


def clean_title(text):
    return ' '.join(unescape(re.sub('<[^>]+>',' ',text)).split())


def shortlistable(r):
    site=r.get('publisher')
    address=r.get('preview','')
    if site=='Mixkit':
        return (r.get('rights')=='Mixkit Free License' and address.startswith('https://assets.mixkit.co/')
                and r['url'].startswith('https://mixkit.co/free-stock-video/'))
    if site==ARCHIVE:
        return r.get('rights')=='Review existing copy' and local_asset(address) and address==r['url']
    if site==WIKI:
        return (address.startswith('https://upload.wikimedia.org/wikipedia/commons/') and
                r['url'].startswith(COMMONS+'/wiki/File:') and bool(r.get('creator')) and
                r.get('license_url','').startswith(CC) and r.get('rights','').startswith('CC'))
    return False


def local_asset(url):
    return bool(re.fullmatch(r'\.\./media/[-a-zA-Z0-9_.]+\.mp4',url)) and (MEDIA/url.split('/')[-1]).resolve().parent==MEDIA.resolve()


def archive(intents):
    from .reel_search import full_hd
    rows=[]
    library=json.loads(load(ROOT/'data/library.json'))
    for entry in library:
        if entry.get('source')!=ARCHIVE or entry.get('kind')!='video':continue
        filename=entry['file']
        preview='../media/'+filename
        if not local_asset(preview) or not (MEDIA/filename).is_file():continue
        if not re.fullmatch(r'[-a-zA-Z0-9_.]+\.jpg',entry.get('thumb','')):continue
        title=entry['title']
        if re.search(UNSUITABLE,title.lower()):continue
        action=next((k for k,rx in [
            ('care',r'feeding|soothing|rocking|comforting'),('affection',r'bonding|hug|cuddl|embrac'),
            ('attention',r'read|listen|talking'),('play',r'together|playing|helping at home'),
            ('study',r'homework|lesson'),('school',r'dressed|backpack')] if re.search(rx,title+' '+filename,re.I)),None)
        if action not in intents:continue
        # Read dimensions from the local clip rather than assuming a filename is accurate.
        run=subprocess.run([str(ROOT/'runtime/node.exe'),'-e',
             "const {execFileSync}=require('node:child_process');process.stdout.write(execFileSync(require('ffprobe-static').path,['-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',process.argv[1]]))",
             str(MEDIA/filename)],cwd=ROOT,timeout=12,check=True,capture_output=True)
        size=json.loads(run.stdout)['streams'][0]
        pair=[size['width'],size['height']]
        if not full_hd([pair]):continue
        rows.append(dict(kind='broll',origin='Archive',url=preview,target=action,found_on='data/library.json',
            title=title,preview=preview,poster='../media/'+entry['thumb'],publisher=ARCHIVE,
            status=200,reel=True,rights='Review existing copy',formats=[pair],listed_size=pair))
    return rows,dict(query='Parentology library',status=200,links=len(rows))


def pexels(intents):
    # Read only unsponsored titles, public page permalinks, creator and duration.
    # This historical index does not establish current resolution or licensed playback.
    if not INDEX.is_file():return [],dict(query=INDEX_LOG,status='No index',links=0)
    sys.path.insert(0,str(ROOT/'runtime/stock-tools'))
    import duckdb
    db=duckdb.connect(config={'threads':'2'})
    try:
        catalog=db.read_parquet(str(INDEX))
        found=db.sql("""SELECT loc,title,uploader_info,duration FROM catalog
            WHERE lower(description) LIKE '%vertical video%' AND family_friendly='yes'
            AND requires_subscription='no' AND regexp_matches(lower(title),'father|mother|dad |mom ')
            AND regexp_matches(lower(title),'feeding|hugging|cuddling|comforting|rocking|carrying|embracing')
            AND NOT regexp_matches(lower(title),'breast|shower|bath|dog|cat |naked|cry|sick|grand|pet |beach')
            ORDER BY try_cast(view_count as bigint) DESC LIMIT 120""").fetchall()
    finally:db.close()
    selected=[]
    for key,action,subject in [('care','feeding|carrying|comforting|rocking','baby|infant|toddler'),
                               ('affection','hugging|embracing|cuddling','daughter|son|kid|child')]:
        if key not in intents:continue
        pool=[]
        for url,title,creator,duration in found:
            title=title.split('·')[0].strip()
            if not re.fullmatch('https://www.pexels.com/video/[a-zA-Z0-9-]+-[0-9]+/',url):continue
            if not re.search(action,title,re.I) or not re.search(subject,title,re.I):continue
            if re.search(UNSUITABLE,title,re.I):continue
            pool.append(dict(kind='broll',url=url,found_on=CATALOGUE,target=key,title=title,
                publisher=PEXELS,creator=creator.split(' url:')[0].strip(),duration=duration,
                origin=INDEX_LOG,rights='Pexels license',license_url=CREDIT,reel=True,status='indexed',
                hold='Source link only. Confirm playback, shape and rights at Pexels.'))
        pool.sort(key=lambda a:('father' not in a['title'].lower(),len(a['title'])))
        selected.extend(pool[:3])
    return selected,dict(query=INDEX_LOG,status='local metadata',links=len(selected))


def commons_video(url,target,category,pair):
    if not re.fullmatch(r'https://commons\.wikimedia\.org/wiki/File:[^?/#\\]+\.webm',url,re.I):return None
    status,b=public_html(url)
    if status!=200:return None
    b=b.replace('&#95;','_')
    def field(rx):
        found=re.search(rx,b,re.I|re.S)
        return clean_title(found[1]) if found else ''
    credit=field(r'id="fileinfotpl_aut"[^>]*>.*?</td>\s*<td[^>]*>(.*?)</td>').split(' ( talk')[0]
    rights=field(r'class="licensetpl_short"[^>]*>(.*?)</span>')
    name=unquote(url.split('File:')[-1])
    title=name[:-5].replace('_',' ')
    m=re.fullmatch(r'CC (BY(?:-SA)?) ([0-9]\.[0-9])',rights)
    if m:license_url=CC+'licenses/'+m[1].lower()+'/'+m[2]+'/'
    elif rights=='CC0':license_url=CC+'publicdomain/zero/1.0/'
    else:return None
    video=next((unescape(s) for s in re.findall(r'href="(https://upload\.wikimedia\.org/wikipedia/commons/[a-f0-9]/[a-f0-9]{2}/[^"]+\.webm[^"]*)"',b,re.I)
                if unquote(urlsplit(s).path.split('/')[-1])==name),None)
    poster=field(r'<video [^>]*poster="(https://(?:thumb|upload)\.wikimedia\.org/[^"]+)"')
    if not video or not poster or not credit:return None
    r=dict(kind='broll',target=target,title=title,url=url,publisher=WIKI,creator=credit,rights=rights,
           license_url=license_url,preview=video,poster=poster,status=200,formats=[pair],listed_size=pair,
           origin='Commons search',found_on=category,reel=True)
    if target=='care' and not re.search(r'caregiver|mom|dad|parent|father|mother|feeding|soothing|rocking|holding',title,re.I):
        r['context_only']='Infant cutaway. No caregiving action confirmed.'
    return r


def commons(intents):
    from .reel_search import full_hd
    rows,logs=[],[]
    for key,category in [('care','babies'),('time','clocks'),('time','watches'),('play','children'),('question','puzzles')]:
        if key not in intents:continue
        url=COMMONS+'/wiki/Category:Videos_of_'+category
        status,body=public_html(url)
        candidates=[]
        for block in re.findall(r'<li class="gallerybox".*?</li>',body,re.S):
            match=re.search(r'href="(/wiki/File:[^"]+\.webm)"',block,re.I)
            sizes=re.search(r'([\d,]+) × ([\d,]+)',clean_title(block))
            if not match or not sizes:continue
            pair=[int(a.replace(',','')) for a in sizes.groups()]
            if not full_hd([pair]):continue
            title=unquote(match[1]).replace('_',' ').lower()
            if re.search(UNSUITABLE+r'|bath|diaper|nappy|medical|birth|surgery|breast|nude|hospital|violence|ai generated',title):continue
            if key=='play' and not re.search(r'parent|family|father|mother|dad|mom',title):continue
            candidates.append((COMMONS+match[1],pair))
        logs.append(dict(query=url,links=len(candidates),status=status))
        for page,size in candidates[:3]:
            row=commons_video(page,key,url,size)
            if row:rows.append(row)
        if status==429:break
    return rows,logs


def source_key(row):
    return row['url'] if row.get('publisher')==ARCHIVE else normalize(row['url'])


def add_sources(data,intents):
    seen={source_key(a) for a in data['items']}
    count=0
    for adapter in (archive,commons,pexels):
        try:
            rows,logs=adapter(intents)
        except Exception as e:
            data['searches'].append(dict(query=adapter.__name__,status=type(e).__name__,links=0))
            continue
        data['searches'].extend(logs if isinstance(logs,list) else [logs])
        for r in rows:
            key=source_key(r)
            if key in seen:continue
            seen.add(key)
            if 'hold' not in r and not shortlistable(r):r['hold']='Rights or source unavailable'
            data['items'].append(r)
            count+=1
    data['catalogue_size']+=count
    return data

