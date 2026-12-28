"""Verify public source metadata without credentials, media downloads or paid endpoints."""
from pathlib import Path
import json, re, urllib.request, urllib.parse, concurrent.futures
from html.parser import HTMLParser
from urllib.error import HTTPError

DIR=Path(__file__).resolve().parents[1]/'data/visual-research'
UA='ParentologyStudio/1.0 (public media research)'
PUBLIC_SOURCES={
    'mixkit.co':('/free-stock-video/',), 'www.pexels.com':('/photo/', '/video/'),
    'www.unicef.org':('/india/stories/', '/parenting/'), 'unsplash.com':('/photos/',),
    'www.ndtv.com':('/video/',), 'ndtv.in':('/videos/',), 'globalnews.ca':('/video/',),
    'www.channelnewsasia.com':('/watch/',), 'www.cbsnews.com':('/boston/video/', '/video/'),
}

def approved_page(url):
    """Only auto-fetch individual HTTPS pages on supported publishers."""
    if not isinstance(url,str) or any(c.isspace() for c in url): return False
    try:
        p=urllib.parse.urlsplit(url)
        path=urllib.parse.unquote(p.path)
    except ValueError:
        return False
    return (p.scheme=='https' and p.netloc in PUBLIC_SOURCES and not p.query and
            not p.fragment and '\\' not in path and '..' not in path.split('/') and
            any(path.startswith(pre) and path[len(pre):].strip('/') for pre in PUBLIC_SOURCES[p.netloc]))

class PublicPages(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not approved_page(newurl):
            return None
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def read(name):return json.loads((DIR/name).read_text('utf-8-sig'))
def write(name,d):(DIR/name).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def normalize(url):
    u=urllib.parse.urlsplit(url)
    return u.hostname.removeprefix('www.')+urllib.parse.unquote(u.path.rstrip('/'))
class Metadata(HTMLParser):
    def __init__(self,url):
        super().__init__()
        self.url=url
        self.info={'url':url,'images':[]}
        self.title=False
        self.ld=False
        self.ldtext=''
        self.text=[]
        self.resolution=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='span' and 'video-item__download-resolution' in (a.get('class') or '').split():
            self.resolution=True
        if tag=='title':self.title=True
        if tag=='script' and 'ld+json' in str(a.get('type')):self.ld=True
        if tag=='meta':
            field=a.get('property') or a.get('name')
            if field in ['og:title','og:image','og:description','og:video','og:video:duration','twitter:player','article:published_time']:
                self.info[field]=a.get('content')
        if tag=='img' and 'unicef.org' in self.url and a.get('alt') and a.get('src'):
            self.info['images'].append([a['alt'][:130],urllib.parse.urljoin(self.url,a['src'])])
        if tag in ('video','source') or 'poster' in a:
            if a.get('poster') and a.get('poster')==self.info.get('og:image') and (a.get('src') or '').startswith('https://assets.mixkit.co/'):
                self.info.update(poster=a['poster'],preview=a['src'])
            for k in ('src','poster'):
                addr=a.get(k,'') or ''
                if addr.startswith('https://assets.mixkit.co/videos/'):
                    if self.url.rstrip('/').split('-')[-1]==addr.split('/')[4]:
                        self.info.setdefault('preview' if k=='src' else 'poster',addr)
    def handle_endtag(self,tag):
        if tag=='span':self.resolution=False
        if tag=='title':self.title=False
        if tag=='script' and self.ld:
            self.ld=False
            try:self.scan(json.loads(self.ldtext))
            except ValueError:pass
            self.ldtext=''
    def scan(self,entry):
        if isinstance(entry,list):
            for x in entry:self.scan(x)
        elif isinstance(entry,dict):
            if entry.get('@type')=='VideoObject':
                self.info['video']={k:v for k,v in entry.items() if k in ['name','uploadDate','duration','thumbnailUrl','description','embedUrl']}
            for v in entry.values():self.scan(v)
    def handle_data(self,s):
        if self.resolution:
            size=re.fullmatch(r'\s*(\d{3,5})\s*[x×]\s*(\d{3,5})\s*',s)
            if size:self.info.setdefault('formats',[]).append([int(size[1]),int(size[2])])
        if self.ld:self.ldtext+=s
        if self.title:self.info['title']=s.strip()
        if len(s)<300:self.text.append(s.strip())
def check(url):
    if not approved_page(url):return dict(url=url,status='manual review')
    try:
        req=urllib.request.Request(url,headers={'User-Agent':UA})
        with urllib.request.build_opener(PublicPages).open(req,timeout=12) as res:
            if res.headers.get_content_type()!='text/html':return dict(url=url,status='not page')
            body=res.read(2500000).decode('utf8','replace')
        p=Metadata(url)
        p.feed(body)
        d=p.info
        d['status']=res.status
        if urllib.parse.urlsplit(url).netloc=='mixkit.co':
            txt=' '.join(p.text)
            d['license']='personal' if 'personal use only' in txt else 'free' if 'commercial or personal use' in txt else 'verify'
            if d['license']!='free':d.pop('preview',None)
        return d
    except HTTPError as e:return dict(url=url,status=e.code,retry_after=e.headers.get('Retry-After'))
    except Exception as e:return dict(url=url,status=type(e).__name__)
def run():
    target='page-checks.json'
    d=read(target) if (DIR/target).exists() else {}
    raw=read('response.txt')['items']
    sources=[item['url'] for item in raw]
    if (DIR/'checklist.json').exists():
        sources.extend(read('checklist.json'))
    urls={normalize(u):u for u in sources if approved_page(u) and
          (normalize(u) not in d or (d[normalize(u)].get('license')=='free' and 'preview' not in d[normalize(u)]))}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for result in pool.map(check,urls.values()):
            d[normalize(result['url'])]=result
            print(result['status'],result['url'].split('/')[2],result['url'].rstrip('/')[-9:],result.get('license',''),bool(result.get('preview')),len(result.get('images',[])))
    write(target,d)
    print('Checked or cached',len(d),'pages. Manual review',sum(not approved_page(u) for u in sources))
if __name__=='__main__':run()
