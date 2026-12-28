"""Offline HTML review of the completed live test. No source fetching or media render."""
from html import escape
from pathlib import Path
from string import Template

from .live_workflow import LIVE, read, verify
from research_lab.handoff import public_link, require

# Local reference stills of the same source assets. No previous storyboard data is read.
STILLS = {'clip:v6':'creative-storyboard/frames/9eb48adea0d7.jpg',
          'clip:v10':'creative-storyboard/frames/26d9f363e092.jpg',
          'clip:v21':'creative-storyboard/frames/7ed23beba2bd.jpg',
          'clip:v16':'creative-storyboard-v2/frames/94c85184827d.jpg'}
for number, frame in ((1,1141), (12,584), (13,630), (25,1337)):
    STILLS['clip:v' + str(number)] = f'creative-storyboard-v4/frames/frame-{frame}.jpg'


def clock(frame):
    return f'{int(frame // 1800)}:{frame / 30 % 60:04.1f}'


def link(url, title):
    require(public_link(url), 'Invalid source address')
    return f'<a target="_blank" rel="noopener noreferrer" href="{escape(url)}">{escape(title)} ↗</a>'


def render(directory=LIVE):
    review = verify(directory)
    board, audit, result, request = [read(directory / name) for name in
        ('storyboard.json','live-audit.json','research.json','handoff.json')]
    checks = review['checks']
    motion = {c['key']: c for c in board.get('motion',{}).get('cues',[])}
    def shot(s, beat):
        title = ''
        desc = s['purpose']
        image = ''
        if s['kind'] == 'cutaway':
            asset = board['assets'][s['asset']]
            title = link(asset['url'], asset['title'])
            img = STILLS.get(s['asset'])
            if img and (directory.parent / img).exists():
                image = f'<img class="still" alt="Reference frame" src="../{img}">'
        else:
            accent = next((a for a in board['framing'] if s['first_word'] <= a['focus_word'] <= s['last_word']), None)
            if accent:
                title, desc = escape(accent['title']), accent['reason']
            else:
                first = s['first_word'] - beat['first_word']
                last = s['last_word'] - beat['first_word'] + 1
                title = escape(beat['speaker']) + ' on camera'
                desc = '“' + ' '.join(beat['dialogue'].split()[first:last]) + '”'
        cue = motion.get(s.get('motion_key'))
        if cue:
            title = escape(cue['title']) if s['kind'] == 'presenter' else title
            desc = cue['reason'] if s['kind'] == 'presenter' else desc + ' ' + cue['reason']
        kind = 'B-roll' if s['kind']=='cutaway' else s.get('view','natural').capitalize()
        if cue:
            kind += ' + motion'
        return (f'<li class="shot"><time>{clock(s["start"])}</time>{image}<div><small>{kind}</small>'
                f'<b>{title}</b><p>{escape(desc)}</p></div></li>')

    navigation, scenes, flags = [], [], []
    for b, section in zip(board['beats'], result['sections']):
        n = b['beat']
        claim = section['claim']
        badge = '<em>Review</em>' if b['sensitive'] else ''
        name = escape(b['speaker'])
        thumb = '../media/' + b['host'].split(':')[1].upper() + '.thumb.jpg'
        navigation.append(f'<button class="scene" data-scene="{n}"><time>{clock(b["start"])}</time>'
                          f'<span>{escape(b["title"])} {badge}</span></button>')
        summary = ''.join(shot(s, b) for s in b['shots'])
        ids = ' '.join(f'<a href="#{escape(i)}">{escape(i)}</a>' for i in claim['sources'])
        scenes.append(f"""<article data-beat="{n}">
        <div class="kicker">SCENE {n:02d} &nbsp; / &nbsp; {clock(b['start'])} – {clock(b['stop'])} &nbsp; {badge}</div>
        <h2>{escape(b['title'])}</h2>
        <div class="line"><img src="{thumb}" alt="{name}"><div><strong>{name}</strong>
        <p lang="hi-Latn">{escape(b['dialogue'])}</p></div></div>
        <p class="treatment">{escape(b['treatment'])}</p>
        <div class="claim"><strong>{escape(claim['verdict'].capitalize())}</strong> &nbsp; {ids}
        <p>{escape(claim['caution'])}</p></div>
        <ol>{summary}</ol></article>""")
        if b['sensitive']:
            flags.append(f'<button class="flag" data-scene="{n}">{clock(b["start"])} · Scene {n}</button>')

    references = []
    for ref in result['sources'] + result['references']:
        k = escape(ref['id'])
        is_source = 'finding' in ref
        info = (ref['year'] + ' · ' + ref['read']) if is_source else ref['rights']
        text = ref['finding'] + ' ' + ref['limit'] if is_source else ref['depiction'] + ' ' + ref['basis']
        references.append(f'<li id="{k}"><small>{k} &nbsp; {escape(info)}</small>'
                          f'<b>{link(ref["url"],ref["title"])}</b><p>{escape(text)}</p></li>')

    sessions = audit['sessions']
    totals = {}
    for record in sessions:
        usage = record['usage'] if isinstance(record['usage'], list) else [record['usage']]
        for k in ['input_tokens','output_tokens','cached_input_tokens']:
            totals[k] = totals.get(k, 0) + sum(u.get(k, 0) for u in usage)
    timing = ' · '.join(f'{entry["stage"].capitalize()} {entry["seconds"]:.1f}s' for entry in sessions)
    html = Template(Path(__file__).with_name('live_review.html').read_text(encoding='utf8'))
    page = html.substitute(
        duration=checks['seconds'], words=checks['word_count'], sources=review['sources'],
        images=review['reference_images'], actions=review['web_actions'], clips=checks['available'],
        shots=checks['shot_count'], cuts=checks['types'].get('cutaway',0), graphics=len(motion),
        captions=checks['caption_count'], flags=''.join(flags), checks=len(audit['checks']),
        brief=escape(request['brief']), summary=escape(result['summary']), nav=''.join(navigation),
        panels=''.join(scenes), references=''.join(references), timing=timing,
        input_tokens=f"{totals['input_tokens']:,}", output_tokens=f"{totals['output_tokens']:,}",
        cached_tokens=f"{totals['cached_input_tokens']:,}",
        gaps=''.join('<li>'+escape(g)+'</li>' for g in board['gaps']))
    (directory / 'index.html').write_text(page, encoding='utf8')
    return totals


if __name__ == '__main__':
    print(render())
