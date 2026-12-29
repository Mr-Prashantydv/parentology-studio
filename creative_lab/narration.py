"""Plan executable illustrations and picture accents on the original narration clock."""
import math
import re
from research_lab.beats import INDEX, PRODUCE, clean, mood_conflict

_END = re.compile(r"""[.!?।;,:]["'’”]?$""")
_LINK = {'then','next','phir','fir','फिर'}
_OR = {'or','ya','yaa','या'}
_WASH = {'wash','washing','rinse','rinsing','dho','dhona','dhoye','dhoein','dhoyen','धो','धोना','धोएं','धोएँ'}
_OTHER = {'hand','hands','haath','hath','हाथ','teeth','dishes','face','clothes','kapde','कपड़े','मुंह','hair','plate','plates'}
_FOOD = {'sabzi','sabji','subzi','vegetables','vegetable','fruit','fruits','phal','सब्जी','सब्ज़ी','फल'}
_TITLES = {'vegetable_choice':'Food choice', 'wash_vegetables':'Rinsing produce'}

# A short context and a direct quote fit the first two seconds better than
# repeating the entire question. Only omit a neutral attribution to a child.
_REACTION = re.compile(
    r"""^([^,.!?:;]{2,28}?)\s+(?:bachch?a\s+(?:bolta|kehta)\s+hai|bachch?i\s+(?:bolti|kehti)\s+hai|"""
    r"""बच्चा (?:बोलता|कहता) है|बच्ची (?:बोलती|कहती) है|(?:my|the) (?:kid|child) says)[,:]\s*"""
    r"""([‘“"'][^\s"’”']{1,14}!["'’”])(?:\s|$)""", re.I)


def compact_hook(hook):
    match = _REACTION.match(hook)
    if match and len(match[1].split())<=4:
        return match[1]+' '+match[2]
    return hook


def _phrases(tokens, words):
    start = 0
    for i in range(1, len(tokens)):
        if (_END.search(tokens[i-1]) or words[i] in _LINK or tokens[i].startswith(('“','‘','"'))) and words[i] not in _OR:
            yield start, i
            start = i
    yield start, len(tokens)


def illustrations(turn, points, previous=()):
    """Use the line's actual words. Carry an object only into the next related action."""
    tokens = turn['text'].split()
    words = [clean(x) for x in tokens]
    scenes = []
    context = list(previous)
    for start, stop in _phrases(tokens, words):
        part = words[start:stop]
        items = list(dict.fromkeys(PRODUCE[w] for w in part if w in PRODUCE))
        if items:
            context = items
        elif _FOOD.intersection(part):
            context = ['vegetable']
        elif _OTHER.intersection(part):
            context = []
        kind = None
        if len(items) >= 2 and any(w in _OR and any(x in PRODUCE for x in part[:i])
                                   and any(x in PRODUCE for x in part[i+1:]) for i,w in enumerate(part)):
            kind = 'vegetable_choice'
            # Preserve a lead action even when the speaker omits punctuation.
            first = next(i for i,w in enumerate(part) if w in PRODUCE)
            if first>=3 and any(w in ('fridge','refrigerator','frij','फ्रिज') for w in part[:first]):
                start += first
        elif context and _WASH.intersection(part) and not _OTHER.intersection(part):
            kind = 'wash_vegetables'
        elif not items and not _FOOD.intersection(part) and not set(part).issubset(_LINK):
            context = []
        if not kind:
            continue
        at = points[start] if start else 0
        end = points[stop] if stop<len(points) else turn['duration']
        if (end-at)/turn['speed'] < .55:
            continue
        names = context[:2]
        scenes.append(dict(kind=kind,at=at,end=end,items=names,
                           title=_TITLES[kind]+' ('+' / '.join(names)+')'))
    return scenes, context if any(w in PRODUCE or w in _FOOD for w in words) else []


def prepare(turns, anchors):
    context = []
    for t in turns:
        points = anchors(t)
        t['scenes'],context = illustrations(t,points,context)
        if not t['scenes']:
            continue
        # Let the caption engine handle line length. Give it the two objects
        # and the action, instead of highlighting a connective or a pronoun.
        words = [clean(w) for w in t['text'].split()]
        emphasis,heroes = {1},{1}
        for scene in t['scenes']:
            for i,(word,start) in enumerate(zip(words,points),1):
                if not scene['at']<=start<scene['end']:
                    continue
                if (scene['kind']=='vegetable_choice' and word in PRODUCE) or word in _WASH:
                    emphasis.add(i)
                    heroes.add(i)
                elif word in ('saath','sath','साथ','together'):
                    emphasis.add(i)
        t.update(emphasis=sorted(emphasis),heroes=sorted(heroes))


def picture_beats(turn, shot, beats, media):
    """Recover direct matches lost to a null model choice. Never add unverified IDs."""
    words = [clean(w) for w in turn['text'].split()]
    source = {b['focus']:b for b in shot.get('beats',[])}
    result = []
    for b in beats:
        raw = source.get(b['focus'],b)
        if raw.get('holdPresenter'):
            continue
        w = words[b['focus']-1]
        targets = set(INDEX.get(w,('', '', []))[2])
        if len(w)>=5:
            targets.add(w)
        def matches(k):
            title = media[k]['title']
            return (targets.intersection(clean(x) for x in title.split())
                    and not mood_conflict(raw['query'],title))
        # A null is still meaningful for an abstract or uncertain shot.
        if not b['candidates'] and targets:
            exact = [k for k in raw['candidates'] if k in media and matches(k)]
            if exact:
                b = dict(b,candidates=exact,query=raw['query'])
        if b['candidates'] or b['query']:
            result.append(b)
    return result


def segments(t, points, beats):
    """Return windows left for B-roll, in output seconds. Illustrations own their intervals."""
    speed = t['speed']
    start = 0
    for scene in [*t['scenes'],dict(at=t['duration'],end=t['duration'])]:
        end = scene['at']/speed
        slots = []
        for b in beats:
            if not start<=points[b['focus']-1]<end:
                continue
            # A second cue for the same action should not consume a runner-up
            # from a different setting. Start fresh after each illustration.
            if (b['candidates'] and slots and slots[-1]['candidates'][:1]==b['candidates'][:1]
                    and b['focus']-slots[-1]['focus']<=8):
                continue
            slots.append(b)
        if slots and end-start>=.8:
            yield start,end,slots
        start = scene['end']/speed


def accent(t,points,cuts,media,choice,motion):
    """Punch in at a short spoken reaction without replaying any source frames."""
    tokens = t['text'].split()
    hit = next((i for i,w in enumerate(tokens) if i and re.search(r"""!["'’”]?$""",w)),None)
    proposed = choice.get('punchWord')
    if type(proposed) is int and 1<proposed<=len(tokens):
        hit = proposed-1
    if hit is None:
        return
    pivot = points[hit]
    stop = points[hit+1] if hit+1<len(points) else t['duration']/t['speed']
    if stop-pivot>=.65 and _END.search(tokens[hit-1]) and not t['scenes']:
        # Keep a short interjection separate from the reporting clause.
        if hit<=6 and len(tokens)-hit<=5 and len(' '.join(tokens[hit+1:]))<=28 and (
                hit+1==len(tokens) or t['duration']/t['speed']-stop>=.65):
            boundaries=[1,hit+1]
            middle=hit//2
            if hit>=5 and min(points[middle],pivot-points[middle])>=.65:
                boundaries.insert(1,middle+1)
            if hit+1<len(tokens):
                boundaries.append(hit+2)
            t['captionBreaks']=boundaries
            t['emphasis']=sorted(set(boundaries[:-1]+[hit+1,len(tokens)]))
            t['heroes']=sorted({1,hit+1,len(tokens)})
    if not motion:
        return
    for i,c in enumerate(cuts):
        clip=media.get(c['assetId'])
        start=c['at']
        end=start+c['duration']
        if (not clip or not clip.get('portrait') or not clip.get('video',True)
                or min(pivot-start,end-pivot)<.85):
            continue
        # Snap the source trim to the very same output frame as the edit.
        frames=math.floor(pivot*30+.5)-math.floor(start*30+.5)
        detail=dict(c,at=pivot,duration=end-pivot,zoom=1.52,
                    inPoint=c['inPoint']+frames*c['rate']/30)
        c.update(duration=pivot-start,zoom=1.16)
        cuts.insert(i+1,detail)
        return
