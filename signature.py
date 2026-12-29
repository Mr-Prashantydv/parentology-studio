"""Prepare autonomous reels from spoken dialogue and already available recordings."""
import re
from director_lab import studio as director
from media import check, probe, uid
import providers


def pace(turns, directions, default=None):
    """Keep room for a reassuring answer. Explicit timing instructions win."""
    if any(re.search(r'\b(?:body|rest|remainder|all)\b[^,;.\n]{0,50}?\b(?:normal|[0-9]+(?:\.[0-9]+)?\s*[x×])', s, re.I)
           for s in directions):
        return
    for t in turns[1:]:
        if default is not None:
            t['speed']=default
        if re.search(r'\b(?:main ya?hi+n? h[uoa]+n?|main (?:tumhare|aapke) saath|i[’\']?m (?:right )?here|'
                     r'i am (?:right )?here|would you like (?:a hug|me to)|hug chahiye|paas baith\w*)\b'
                     r'|मैं यहीं|पास बैठ|गले लग',t['text'],re.I):
            t['speed']=1


def parse(script, host, history):
    """Preserve labelled exchanges. For plain text reuse previous splits or open with Vimal."""
    if host != 'auto':
        plan = director.script_intake(script, host)
    else:
        plan = director.script_intake(script, 'Vimal')
        if not any(director.SPEAKER.match(l) for l in script.splitlines()):
            text = plan['turns'][0]['text'].strip()
            turns = []
            for previous in history:
                old = previous['turns']
                if (old and all(t.get('file') and not t.get('voiceOnly') for t in old)
                        and [w for t in old for w in t['text'].split()] == text.split()):
                    turns = [(t['speaker'], len(t['text'].split())) for t in old]
                    break
            if not turns:
                split = re.split(r'\n+|(?<=[?!.।])\s+', text, maxsplit=1)
                turns = list(zip(('Vimal', 'Navnidhi'), (len(line.split()) for line in split)))
            tokens = text.split()
            lines = []
            for speaker, size in turns:
                lines.append(speaker + ': ' + ' '.join(tokens[:size]))
                tokens = tokens[size:]
            plan = director.script_intake('\n'.join(lines + plan['directions']), 'Vimal')
    pace(plan['turns'], plan['directions'], default=1.3)
    return plan


def reuse(turns, history, media):
    """Ignore formatting whitespace only. Never lend a different host's face or voice."""
    providers.reuse_takes(turns, history, media)


def clock(turn):
    """Use original tokens for captions even when the provider normalizes punctuation."""
    tokens = turn['text'].split()
    marks = providers.speech_marks(turn.get('words'))
    duration = turn['duration']
    try:
        times = [(float(w['start']), float(w['end'])) for w in marks]
        valid = (len(times) == len(tokens)
                 and all(0 <= a <= b <= duration+.1 and a < duration for a,b in times)
                 and all(x[0] <= y[0] for x,y in zip(times,times[1:])))
    except (KeyError, ValueError, TypeError, OverflowError):
        valid = False
    if not valid:
        weights = [len(w)+3+int(w[-1] in '?!।.')*3 for w in tokens]
        unit = duration/sum(weights)
        times = []
        pos = 0
        for weight in weights:
            times.append((pos*unit, (pos+weight)*unit))
            pos += weight
    turn['words'] = [dict(word=w,start=a,end=min(b,duration)) for w,(a,b) in zip(tokens,times)]
    turn['estimatedWords'] = turn.get('estimatedWords',False) or not valid
    return not turn['estimatedWords']


def prepare(p, media):
    exact = True
    for t in p['turns']:
        if p.get('narrationOnly'):
            check(t.get('voiceOnly') and t.get('file'), 'Record each voice before editing.')
            if not clock(t):exact=False
            continue
        check(t.get('file') and not t.get('voiceOnly'), 'A filmed take is required for each presenter.')
        if not t.get('width') or not t.get('height'):
            video = next(s for s in probe(media/t['file'])['streams'] if s['codec_type']=='video')
            t.update(width=video['width'],height=video['height'])
        t.setdefault('focusX', .545 if t['speaker']=='Vimal' else .493)
        if t.get('estimatedWords'):
            # Reopen earlier edits that estimated timing before boundary markers were recognized.
            saved = providers.cached_take(t)
            if saved and saved['file'] == t['file'] and saved.get('words'):
                t.update(words=saved['words'], estimatedWords=False)
        if not clock(t): exact = False
    return exact


def cut(t, shot, item):
    """A cut is placed on the source speech clock. Stock runs on the output clock."""
    speed = t['speed']
    rate = shot.get('rate', 1)
    check(.5<=rate<=2, 'Invalid B-roll playback speed.')
    at = shot['at']
    length = min(shot.get('duration', 2.35*speed), t['duration']-at,
                 max(0, item['duration']-.05)*speed/rate)
    if length < .25*speed:
        return None
    source = max(0, item['duration']-length*rate/speed-.05)
    start = min(source, max(0, shot.get('inPoint', item.get('inPoint', 0))))
    overlay = {k:shot[k] for k in ('focusX','focusY','zoom') if k in shot}
    return dict({**item, **overlay}, assetId=item['id'], id=uid(), at=at,
                duration=length, rate=rate, inPoint=start, planned=True)
