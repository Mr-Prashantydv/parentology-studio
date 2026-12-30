"""Read public, permissioned video links. Never send credentials or service cookies."""
from html import unescape
from html.parser import HTMLParser
import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
from urllib.parse import urljoin, urlsplit, urlunsplit

from media import check

MAX_BYTES = 120 * 1024 * 1024
MAX_PAGE = 4 * 1024 * 1024
HELP = 'This link did not expose a public video. Upload an MP4 or WebM you have permission to use.'
SOCIAL = ('instagram.com', 'facebook.com', 'fb.watch')


def _under(host, domains):
    return any(host == name or host.endswith('.' + name) for name in domains)


def _parse(url):
    check(isinstance(url, str) and 0 < len(url) <= 8192 and
          not re.search(r'[\s\\\x00-\x1f\x7f]', url), 'Paste a public HTTPS video link.')
    try:
        p = urlsplit(url)
        port = p.port
    except ValueError:
        raise ValueError('Paste a public HTTPS video link.') from None
    check(p.scheme == 'https' and p.hostname and p.username is None and p.password is None
          and port in (None, 443) and p.hostname.isascii() and re.fullmatch('[a-z0-9.-]+', p.hostname)
          and '.' in p.hostname and not p.hostname.endswith('.'), 'Use a public HTTPS address on port 443.')
    return p


def _request(url):
    p = _parse(url)
    # Resolve once per hop and connect to that exact address. Preserve hostname
    # verification and SNI. Reject mixed answers, internal networks and proxies.
    rows = socket.getaddrinfo(p.hostname, 443, socket.AF_INET, socket.SOCK_STREAM)
    addresses = [ipaddress.ip_address(row[4][0]) for row in rows]
    check(addresses and all(a.is_global and not a.is_multicast and not a.is_reserved
                            for a in addresses), 'Only public video hosts are supported.')
    context = ssl.create_default_context()
    conn = http.client.HTTPSConnection(p.hostname, context=context, timeout=12)
    sock = socket.create_connection((str(addresses[0]), 443), timeout=12)
    try:
        conn.sock = context.wrap_socket(sock, server_hostname=p.hostname)
        conn.request('GET', urlunsplit(('', '', p.path or '/', p.query, '')),
                     headers={'User-Agent': 'ParentologyStudio/1.5 (public video import)',
                              'Accept': 'video/mp4, video/webm, text/html, application/octet-stream',
                              'Accept-Encoding': 'identity'})
        return conn, conn.getresponse()
    except BaseException:
        sock.close()
        conn.close()
        raise


class PublicVideo(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.players = []
        self.scripts = []
        self.in_script = False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == 'meta' and (fields.get('property') or fields.get('name')) in (
                'og:video:secure_url','og:video:url','og:video','twitter:player:stream'):
            self.links.append(fields.get('content'))
        if tag in ('video','source') and not (fields.get('type') or '').startswith('audio'):
            if fields.get('src'):
                self.players.append(fields['src'])
        if tag == 'script':
            self.in_script = True

    def handle_endtag(self, tag):
        if tag == 'script':
            self.in_script = False

    def handle_data(self, data):
        if self.in_script:
            self.scripts.append(data)


def public_sources(html, page):
    parser = PublicVideo()
    parser.feed(html)
    # Prefer the page's declared primary media. Don't guess among feed items.
    if not any(parser.links) and len(set(parser.players))==1:
        parser.links = parser.players
    embedded = []
    for text in ([] if any(parser.links) else parser.scripts):
        text = text.replace(r'\"', '"') if r'\"video_url\"' in text else text
        for match in re.finditer(r'"(?:video_url|contentUrl|browser_native_hd_url|browser_native_sd_url|playable_url)"\s*:\s*("(?:[^"\\]|\\.){1,8192}")', text):
            try:
                embedded.append(unescape(json.loads(match[1])))
            except ValueError:
                continue
    if len(set(embedded))==1:
        parser.links.extend(embedded)
    for link in parser.links:
        if not link:
            continue
        try:
            url = urljoin(page, link)
            p = _parse(url)
        except ValueError:
            continue
        if url != page and _under(p.hostname, ('cdninstagram.com','fbcdn.net','instagram.com','facebook.com')):
            if not p.path.endswith(('.m3u8','.mpd','.jpg','.png')) and '/reel/' not in p.path:
                yield url


def _fetch(url, dest, deadline, allow_page):
    for _ in range(5):
        check(time.monotonic() < deadline, 'The video host timed out. Try an upload.')
        conn, res = _request(url)
        try:
            if res.status in (301, 302, 303, 307, 308):
                loc = res.getheader('Location')
                check(loc, HELP)
                url = urljoin(url, loc)
                _parse(url)
                continue
            check(res.status == 200 and res.getheader('Content-Encoding', 'identity') == 'identity', HELP)
            kind = res.getheader('Content-Type','').split(';')[0].lower().strip()
            if allow_page and kind == 'text/html' and _under(_parse(url).hostname, SOCIAL):
                check(not re.search('/(?:accounts/)?(?:login|signin|challenge|checkpoint)(?:[./]|$)', _parse(url).path),HELP)
                html = res.read(MAX_PAGE + 1)
                check(len(html) <= MAX_PAGE, HELP)
                return list(dict.fromkeys(public_sources(html.decode('utf8','replace'), url)))[:3]
            check(kind in ('video/mp4','video/webm','video/quicktime','application/octet-stream'), HELP)
            check(int(res.getheader('Content-Length','0')) <= MAX_BYTES, 'Choose a video under 120 MB.')
            with dest.open('wb') as f:
                while True:
                    check(time.monotonic() < deadline, 'The video took too long to download. Try an upload.')
                    chunk = res.read(131072)
                    if not chunk:
                        break
                    check(f.tell() + len(chunk) <= MAX_BYTES, 'Choose a video under 120 MB.')
                    f.write(chunk)
            return None
        finally:
            conn.close()
    raise ValueError(HELP)


def download(url, dest):
    deadline = time.monotonic() + 55
    p = _parse(url)
    instagram = _under(p.hostname, ('instagram.com',))
    if instagram:
        match = re.fullmatch(r'/(?:[\w.]+/)?(?:reel|reels|p)/([A-Za-z0-9_-]{4,80})/?', p.path)
        check(match, 'Paste the public Instagram Reel link or upload the file.')
        url = 'https://www.instagram.com/reel/' + match[1] + '/'
    elif _under(p.hostname, ('facebook.com',)):
        check(re.match(r'^/(?:reels?|share/(?:r|v)|watch|[^/]+/videos)(?:/|$)',p.path),
              'Paste the public Facebook Reel link or upload the file.')
    try:
        pages = [url, url + 'embed/'] if instagram else [url]
        for page in pages:
            choices = _fetch(page, dest, deadline, True)
            if choices is None:
                return
            for target in choices:
                try:
                    if _fetch(target, dest, deadline, False) is None:
                        return
                except (OSError, ValueError, http.client.HTTPException):
                    continue
    except (OSError, http.client.HTTPException, UnicodeError):
        pass
    raise ValueError(HELP)
