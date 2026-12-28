"""Build a local, review-only source gallery from a visual trial. No network or model calls."""
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter
import json
from .verify_visuals import DIR, read, write, normalize

HERE = Path(__file__).parent
LICENSES = {
    'Mixkit': 'https://mixkit.co/license/',
    'Unsplash': 'https://unsplash.com/license',
    'Pexels': 'https://www.pexels.com/license/',
    'UNICEF': 'https://www.unicef.org/legal',
}


def index(rows, field='url'):
    items = {normalize(r[field]): r for r in rows}
    if len(items) != len(rows):
        raise ValueError('Duplicate source in visual trial')
    return items


def assemble(edition):
    run = read('summary.json')
    if run['exit'] or set(run['items']) - {'agent_message', 'web_search'}:
        raise ValueError('Check the research session before publishing this review')
    beats = read('brief.json')['beats']
    raw = index(read('response.txt')['items'])
    notes = index(edition['items'])
    if not raw.keys() <= notes.keys():
        raise ValueError('Review each raw candidate before building the gallery')
    metadata = read('page-checks.json')
    checks = index(read('playback.json') + read('news-playback.json'), 'page')
    assets = []
    for key, note in notes.items():
        record = {**raw.get(key, {}), **note}
        beat = beats[record['beat'] - 1]
        if not beat['start'] <= record['cue'] < beat['end']:
            raise ValueError(f"Invalid reel position for {record['id']}")
        page, check = metadata.get(key, {}), checks.get(key, {})
        record['origin'] = 'Codex CLI' if key in raw else 'Additional search'
        record['source_title'] = raw.get(key, {}).get('title') or page.get('video', {}).get('name', '')
        record['played'] = bool(check.get('played'))
        site = record['publisher'].split()[0]
        record['license_url'] = LICENSES.get(site, '')
        record['rights'] = 'Reference only' if site not in ('Mixkit', 'Pexels', 'Unsplash') else site + ' license'
        record['section'] = record['kind']
        if record['kind'] == 'broll':
            record['section'] = 'alternatives'
            if site == 'Mixkit':
                if page.get('license') != 'free':
                    raise ValueError('Restricted or uncertain license in stock selection')
                if record['played']:
                    for name in ('poster', 'preview'):
                        src = page[name]
                        if urlsplit(src).netloc != 'assets.mixkit.co' or not src.startswith('https://'):
                            raise ValueError('Unexpected preview host')
                        record[name] = src
                    record.update(section='clips', seconds=check['duration'], rights='Mixkit Free License',
                                  aspect='9:16' if check['height'] > check['width'] else '16:9')
        elif record['kind'] == 'photo':
            if 'image' not in record:
                record['section'] = 'documentary'
            elif urlsplit(record['image']).netloc not in ('images.pexels.com', 'images.unsplash.com'):
                raise ValueError('Unexpected photo host')
        record['verification'] = (
            'Preview playback checked' if record['section'] == 'clips' else
            'Publisher playback checked' if record['played'] else
            'Photo preview' if 'image' in record else
            'Published photograph, link only' if record['kind'] == 'photo' else
            'Listed at source, playback unconfirmed')
        assets.append(record)
    by_id = {a['id']: a for a in assets}
    if len(by_id) != len(assets):
        raise ValueError('Duplicate asset ID')
    for beat, (direction, ids) in zip(beats, edition['contexts'], strict=True):
        for asset_id in ids:
            if by_id[asset_id]['beat'] != beat['beat']:
                raise ValueError(f'Wrong beat for {asset_id}')
        beat.update(direction=direction, references=ids)
    breakdown = {}
    for origin in ('Codex CLI','Additional search'):
        subset = [a for a in assets if a['origin'] == origin]
        breakdown[origin] = {}
        for kind in ('broll','news','photo'):
            group = [a for a in subset if a['kind'] == kind]
            breakdown[origin][kind] = {'found':len(group)}
            if kind != 'photo':
                breakdown[origin][kind]['played'] = sum(a['played'] for a in group)
    return dict(title=edition['title'], beats=beats, assets=assets, breakdown=breakdown,
                counts=dict(Counter(a['section'] for a in assets)), cli_results=len(raw))


def h(value):
    return escape(str(value), quote=True)


def link(url, label):
    if not url.startswith('https://'):
        raise ValueError('Expected a public HTTPS link')
    return f'<a class="ext" target="_blank" rel="noopener noreferrer" href="{h(url)}">{h(label)} ↗</a>'


def stamp(t):
    return f'{int(t//60):02}:{t%60:05.2f}'


def card(a):
    title, site, section = h(a['title']), h(a['publisher']), a['section']
    origin = 'Codex' if a['origin'] == 'Codex CLI' else 'Additional'
    cue = f'<a class="cue" href="#beat{a["beat"]}" title="Go to this script line">{stamp(a["cue"])}</a>'
    info = [a.get('creator') or a.get('country'), a.get('date'), a.get('duration')]
    media, attrs, action = '', '', 'Open source'
    if section == 'clips':
        attrs = f'data-shape="{a["aspect"]}"'
        media = f'''<div class="media"><video aria-label="{title}" playsinline controls muted preload="none"
          controlsList="nodownload" poster="{h(a["poster"])}" src="{h(a["preview"])}"></video>
          <span class="fail" hidden>Preview unavailable. Open Mixkit below.</span></div>'''
        info = [a['aspect'], f'{a["seconds"]:.1f} s']
        action = 'Mixkit'
    elif section == 'photo':
        media = f'''<a class="still" target="_blank" rel="noopener noreferrer" href="{h(a["url"])}">
          <img alt="{title}" referrerpolicy="no-referrer" src="{h(a["image"])}"></a>'''
        info = [a['creator']]
        action = site
    elif section == 'news':
        info = [site, *info]
        action = 'Watch at source' if a['played'] else 'Check listing'
    elif section == 'alternatives':
        info = [site, a.get('creator'), a.get('duration'), a.get('format','').split(',')[0]]
        action = 'View video page'
    else:
        info = [a.get('creator'), a.get('date')]
        action = 'View photo story'
    details = ' · '.join(h(i) for i in info if i)
    status = ''
    if section == 'news':
        status = '<span class="verified">Playback checked</span>' if a['played'] else '<span class="unverified">Playback unconfirmed</span>'
    return f'''<article id="{a["id"]}" class="asset {section}" {attrs}>{media}<div class="copy">
      <div class="meta">{cue}<span>{details}</span></div>
      <h3>{title}</h3><p>{h(a["note"])}</p>{status}
      <div class="base"><small>{origin}</small>{link(a['url'], action)}</div></div></article>'''


def render(data):
    assets, counts = data['assets'], data['counts']
    by_id = {a['id']:a for a in assets}
    def grid(key):
        return ''.join(card(a) for a in assets if a['section'] == key)
    lines = []
    for b in data['beats']:
        refs = ''.join(f'<a href="#{i}">{h(by_id[i]["title"])} ↑</a>' for i in b['references'])
        lines.append(f'''<article class="beat" id="beat{b["beat"]}"><div><b>{h(b["speaker"])}</b>
        <time>{stamp(b["start"])} – {stamp(b["end"])}</time></div>
        <div><blockquote>{h(b["dialogue"])}</blockquote><p>{h(b["direction"])}</p>
        <div class="refs">{refs}</div></div></article>''')
    portrait = sum(a.get('aspect') == '9:16' for a in assets)
    news = sum(a['section']=='news' and a['played'] for a in assets)
    breakdown = ''.join(
        f'<tr><th scope="row">{h(label)}</th><td>{row["broll"]["found"]} found · {row["broll"]["played"]} played</td>'
        f'<td>{row["news"]["found"]} found · {row["news"]["played"]} played</td><td>{row["photo"]["found"]}</td></tr>'
        for label, row in data['breakdown'].items())
    styles = (HERE/'gallery.css').read_text(encoding='utf8')
    script = (HERE/'gallery.js').read_text(encoding='utf8')
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src https://images.pexels.com https://images.unsplash.com https://assets.mixkit.co; media-src https://assets.mixkit.co; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
    <title>{h(data["title"])} · Parentology visual research</title><style>{styles}</style></head>
    <body><header><nav><a href="#top" class="brand"><i></i>Parentology</a><div>
    <a href="#motion">B-roll</a><a href="#news">News</a><a href="#photos">Photos</a><a href="#script">Script</a></div></nav></header>
    <main id="top"><div class="intro"><div><small>Visual research &nbsp; / &nbsp; Test 02</small>
    <h1>{h(data["title"])}</h1><p>Vimal &amp; Navnidhi &nbsp; · &nbsp; {data["beats"][-1]["end"]:.1f} seconds &nbsp; · &nbsp; {len(data["beats"])} script sections</p></div>
    <div class="totals"><a href="#motion"><b>{counts["clips"]}</b>Playable clips</a>
    <a href="#news"><b>{counts["news"]}</b>News videos</a>
    <a href="#photos"><b>{counts["photo"]+counts["documentary"]}</b>Photos</a></div></div>
    <section id="motion"><div class="bar"><h2>B-roll previews</h2><div class="filter" role="group" aria-label="Clip format">
    <button data-filter="all" aria-pressed="true">All {counts["clips"]}</button><button data-filter="9:16" aria-pressed="false">Vertical {portrait}</button>
    <button data-filter="16:9" aria-pressed="false">Wide {counts["clips"]-portrait}</button></div></div>
    <p>Press play to preview. Select a time to read the matching line in the reel. All {counts["clips"]} clips passed playback checks and list the {link(LICENSES["Mixkit"],"Mixkit Free License")}.</p>
    <div class="grid clips-grid">{grid("clips")}</div>
    <h2>More footage at source</h2><p>Four 9:16 clips on {link(LICENSES["Pexels"],"Pexels")} and a UNICEF video from India. Playback is unconfirmed here. The UNICEF video is for reference only.</p>
    <div class="grid">{grid("alternatives")}</div></section>
    <section id="news"><h2>News &amp; interviews</h2>
    <p>{news} of {counts["news"]} videos played on the publisher’s site. Open each report there. These are editorial references requiring permission for reuse.</p>
    <div class="grid">{grid("news")}</div></section>
    <section id="photos"><h2>Photographs</h2><p>Open a photograph for its source and credit. Check the applicable {link(LICENSES["Pexels"],"Pexels license")} or {link(LICENSES["Unsplash"],"Unsplash license")} before publishing.</p>
    <div class="grid stills">{grid("photo")}</div><h2>From families in India</h2>
    <p>These links open the original photo stories. The photographs remain with {link(LICENSES["UNICEF"],"UNICEF")} and require permission to reuse.</p>
    <div class="grid">{grid("documentary")}</div></section>
    <section id="script"><h2>Script matches</h2><p>The times refer to the reel. Suggestions show where a visual could fit, without changing the original words.</p>
    {"".join(lines)}</section>
    <footer id="results"><h2>How this test ran</h2><p>One Codex CLI web search session returned <b>{data["cli_results"]} candidates</b>. A separate public search and review added <b>{len(assets)-data["cli_results"]}</b>. Each card identifies which search found it. Previews stream from the original sites and need an internet connection.</p>
    <table><thead><tr><th>Source</th><th>B-roll</th><th>News</th><th>Photos</th></tr></thead><tbody>{breakdown}</tbody></table>
    <p>Browser checks tested short portions of the videos. The four Pexels videos and the UNICEF carrom video still need a playback check. NDTV blocked automated access to its three listings. No footage was purchased or added to an edit. A stock license does not verify individual releases. Avoid implying that a real child felt rejected or that the image establishes who lives at home.</p>
    <p><a href="shortlist.json">Full shortlist (JSON)</a> &nbsp; · &nbsp; <a href="response.txt">Original Codex results</a> &nbsp; · &nbsp; <a href="#top">Back to top ↑</a></p></footer>
    </main><script>{script}</script></body></html>'''


def main():
    edition = json.loads((HERE/'shared_visuals.json').read_text(encoding='utf-8-sig'))
    data = assemble(edition)
    page = render(data)
    write('shortlist.json', data)
    (DIR/'index.html').write_text(page, encoding='utf-8')
    print(data['counts'])


if __name__ == '__main__':
    main()

