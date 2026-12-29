"""Inspect only preview files returned by an approved stock search, never originals."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from research_lab.studio import rank_previews

CDNS = ('videocdn.cdnpk.net','img.freepik.com','img.magnific.com','videocdn.freepik.com',
        'video.freepik.com','video.magnific.com')
LIMIT = 12_000_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def preview(item,path):
    try:
        url=item.get('preview')
        if not isinstance(url,str) or len(url)>8192:
            return None
        parts=urlsplit(url)
        if parts.scheme!='https' or parts.netloc.lower() not in CDNS:
            return None
        with build_opener(NoRedirect).open(Request(url,headers={'Accept':'image/*, video/mp4, video/webm'}),
                                           timeout=7) as response:
            kind=response.headers.get_content_type()
            if kind not in ('image/jpeg','image/webp','image/png','video/mp4','video/webm'):
                return None
            if int(response.headers.get('Content-Length',0))>LIMIT:
                return None
            data=response.read(LIMIT+1)
            if not 0 < len(data) <= LIMIT:
                return None
        path.write_bytes(data)
        return dict(item,previewPath=str(path))
    except (ValueError,OSError,HTTPException):
        return None


def select(query,options):
    if not any(item.get('preview') for item in options):
        return None
    with TemporaryDirectory() as folder, ThreadPoolExecutor(max_workers=3) as pool:
        tasks=[pool.submit(preview,item,Path(folder)/str(i)) for i,item in enumerate(options[:8])]
        items=[x for task in tasks if (x:=task.result())]
        return rank_previews(query,items) if items else None
