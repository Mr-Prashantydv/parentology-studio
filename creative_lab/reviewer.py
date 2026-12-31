"""Independent local review of the actual edit. Never contacts a provider or scores people."""
import re
import subprocess

from . import hyperframes
from .audience import frame, FPS, token, excerpt, _quotes
from .beats import anchors
from media import uid

# Require local evidence for these particularly misleading stock matches.
CONTRADICTIONS = [
    (r'\b(?:cr(?:ies|y|ying)|sobbing|tantrum|tears)\b',
     r'\b(?:cr(?:ies|y|ying)|sob\w*|tantrum\w*|tears|ro(?:na|ya|ti|ta)?|aansu|overwhelm\w*|meltdown)\b|रो रह|रोना|आंसू',
     'Kept the reaction in the dialogue. The line does not describe tears.'),
    (r'\b(?:studying|homework|notebook|pencil)\b',
     r'\b(?:study\w*|homework|school|class|learn\w*|notebook|book|pencil|draw\w*|writ\w*|padh\w*|likh\w*)\b|पढ़|लिख|स्कूल',
     'Removed an unrelated study shot.'),
]


def suggest(r,shots):
    """Revisit long holds after Creative. Prefer a spoken metaphor or clean
    quotation to an arbitrary extra cut. Respect any existing picture."""
    direction = r['direction']
    cards = direction['cards']
    p = r['draft']
    if not p.get('motion',True) or r.get('compareOpenings'):
        return
    elapsed = 0
    hook = p.get('videoHook') or {}
    for i,t in enumerate(p['turns']):
        limit = frame(t,t['duration'])
        reserved = [(c['first'],c['last']) for c in cards if c['i']==i]
        reserved += [(frame(t,c['at']),frame(t,c['at']+c['duration']))
                     for c in t['cuts']+[s for s in shots if s['i']==i and s.get('assetId')]]
        reserved += [(frame(t,s['at']),frame(t,s['end'])) for s in t.get('scenes',[])]
        cursor = max(0,(hook.get('frames',0) if hook.get('mode')=='cover' else 0)-elapsed,
                     (66 if p.get('openingHook') else 0)-elapsed)
        for a,b in sorted(reserved)+[(limit,limit)]:
            if a-cursor > FPS*12 and len(cards)<6:
                clock = [frame(t,x) for x in anchors(t)]+[limit]
                words = t['text'].split()
                options = []
                for k,q in _quotes(t['text']):
                    if k>=len(words) or not cursor+55<=clock[k]<=a-32:
                        continue
                    phrase = excerpt(words,k,k+len(q.split()))
                    context = [token(x) for x in words[max(0,k-13):k]]
                    if len(q.split())==1 and len(q)<=11 and (
                        {'easiest','asaan','aasaan','आसान'} & set(context) and
                        {'way','path','route','raasta','rasta','रास्ता'} & set(context)):
                        start = max(cursor+30,clock[k]-80)
                        stop = min(a,clock[k]+max(24,min(40,clock[k+1]-clock[k])))
                        if 0 < a-stop < 20:
                            stop = a
                        options.append((start,stop,'The simple path',dict(kind='path',text=q.capitalize(),ticks=[clock[k]-start])))
                    elif phrase:
                        start = clock[k]-6
                        stop = min(a-22,max(start+66,start+len(phrase)*2,clock[k+len(q.split())]+8))
                        if stop-start>=max(55,len(phrase)*2) and stop>=clock[k+len(q.split())] and stop-start<=127:
                            options.append((start,stop,'Spoken phrase',dict(kind='quote',text=phrase)))
                if options:
                    left,right,label,scene=min(options,key=lambda x:max(x[0]-cursor,a-x[1]))
                    cards.append(dict(i=i,first=left,last=right,until=elapsed+right,title=label,
                                      scene=dict(scene,frames=right-left),reviewed=True))
            cursor=max(cursor,b)
        elapsed+=limit
    cards.sort(key=lambda c:c['until'])


def prepare(r, shots, update):
    """Reserve only successful local renders, before any optional stock lookup."""
    if not r.get('direction'):
        return shots
    p = r['draft']
    direction = r['direction']
    changes = direction['changes'] = []
    placed = []
    for card in direction['cards']:
        i,a,b = card['i'],card['first'],card['last']
        t = p['turns'][i]
        if any(frame(t,c['at'])<b and frame(t,c['at']+c['duration'])>a for c in t['cuts']):
            continue
        update('Animating '+card['title'])
        try:
            clip = hyperframes.render(card['scene'])
        except (OSError,ValueError,subprocess.SubprocessError):
            r['warnings'].append('HyperFrames unavailable for “'+card['title']+'”. Used the local edit.')
            continue
        if i==0 and card['scene']['kind'] in ('pair','choice') and r.get('autoHook'):
            p.pop('openingHook',None)
        start = a*t['speed']/FPS
        end = min(t['duration'],b*t['speed']/FPS)
        t['cuts'].append(dict(clip,id=uid(),planned=True,source='HyperFrames',title=card['title'],
                              card=card['scene']['kind'],cardSpeed=t['speed'],at=start,duration=end-start,rate=1,inPoint=0))
        placed.append(card)
        if card.get('reviewed'):
            changes.append('Broke a long hold with an illustration tied to the spoken line.')
    # Keep usable portions of actual footage alongside an insert. Discard
    # flash fragments, and do not offer a stock order underneath a graphic.
    kept = []
    for s in shots:
        t = p['turns'][s['i']]
        first = frame(t,s['at'])
        last = frame(t,s['at']+s['duration'])
        for c in placed:
            if c['i']!=s['i'] or c['last']<=first or c['first']>=last:
                continue
            if c['first']-first >= 27:
                s = dict(s,duration=c['first']*t['speed']/FPS-s['at'])
                last = c['first']
            elif last-c['last'] >= 27:
                a = c['last']*t['speed']/FPS
                s = dict(s,at=a,duration=s['at']+s['duration']-a,
                         inPoint=s.get('inPoint',0)+(c['last']-first)*s.get('rate',1)/FPS)
                first = c['last']
            else:
                break
        else:
            kept.append(s)
    if placed:
        changes.append('Reserved space for the illustrations before matching footage.')
    if 'audience' in p['storyboard']:
        p['storyboard']['audience']['beats'] = [
            dict(turn=c['i']+1,at=c['first']/FPS,role=c['title']) for c in placed]
    return kept


def inspect(r):
    """Check the rendered order, including the visible part after a cover hook."""
    p = r['draft']
    direction = r.get('direction',{})
    fixes = list(direction.get('changes',[]))
    flags, cues = [], []
    hook = p.get('videoHook') or {}
    elapsed = hook.get('frames',0) if hook.get('mode')=='intro' else 0
    cover = hook.get('frames',0) if hook.get('mode')=='cover' else 0
    if hook:
        cues.append(dict(at=0,label='Selected video hook'))
    elif p.get('openingHook'):
        cues.append(dict(at=0,label='Opening quote'))
    if p.get('openingHook') and len(p['openingHook'].split())>8:
        flags.append('Check the opening quote at phone size. It has over eight words in 2.2 seconds.')
    longest = 0
    count = 0
    for i,t in enumerate(p['turns']):
        limit = frame(t,t['duration'])
        boundary = max(0,min(limit,cover-elapsed))
        positions = [frame(t,x) for x in anchors(t)]
        words = t['text'].split()
        timeline = []
        kept = []
        for c in sorted(t['cuts'],key=lambda v:v['at']):
            a,b = frame(t,c['at']),frame(t,c['at']+c['duration'])
            editable = c.get('planned') and not c.get('card') and not r.get('compareOpenings')
            if a < boundary and b > boundary and b-boundary < 15 and editable:
                fixes.append('Removed a flash of footage after the opening clip.')
                continue
            line = ' '.join(x for x,k in zip(words,positions) if a-28<=k<b+24)
            mismatch = next((note for title,expected,note in CONTRADICTIONS
                             if re.search(title,c.get('title',''),re.I) and not re.search(expected,line,re.I)),None)
            if editable and mismatch and not p.get('narrationOnly'):
                fixes.append(mismatch)
                continue
            if b>boundary:
                timeline.append((max(boundary,a),b))
                if c.get('card'):
                    count+=1
                    cues.append(dict(at=elapsed+a,label=c['title']))
                elif b-max(boundary,a)<15:
                    flags.append('Check the short cut at %.1fs.'%((elapsed+max(boundary,a))/FPS))
            kept.append(c)
        t['cuts'] = kept
        for s in t.get('scenes',[]):
            timeline.append((frame(t,s['at']),frame(t,s['end'])))
        cursor = boundary
        for a,b in sorted(timeline)+[(limit,limit)]:
            if 0 < a-cursor < 12 and limit>=30:
                flags.append('Check the brief return at %.1fs.'%((elapsed+cursor)/FPS))
            longest = max(longest,a-cursor)
            cursor = max(cursor,b)
        if not r.get('compareOpenings'):
            art = [(frame(t,c['at']),frame(t,c['at']+c['duration'])) for c in kept if c.get('card')]
            badges = []
            for ch in direction.get('chapters',[]):
                if ch['i']!=i or not p.get('motion',True):
                    continue
                a,b = ch['first'],ch['last']
                if any(x<b and a<y for x,y in art):
                    continue
                badges.append(dict(kind='part'+str(ch['number']),at=a*t['speed']/FPS,
                                   end=min(b*t['speed']/FPS,t['duration']),
                                   focus=positions.index(a)+1))
                cues.append(dict(at=elapsed+a,label='Reason '+str(ch['number'])))
            marks = t.get('graphics',[])
            reserved = art+[(frame(t,g['at']),frame(t,g['end'])) for g in badges]+[(0,boundary)]
            if art or badges or boundary:
                def useful(g):
                    a,b = frame(t,g['at']),frame(t,g['end'])
                    if any(x<b and a<y for x,y in reserved):
                        return False
                    return not (art and g['kind'] in ('spark','broken','speech','seed','check'))
                t['graphics'] = sorted([g for g in marks if useful(g)]+badges,key=lambda g:g['at'])
                if len(t['graphics'])-len(badges)<len(marks):
                    fixes.append('Cleared competing decorative graphics.')
                if art and not t.get('voiceOnly'):
                    # Preserve emphasis when the corresponding icon is hidden.
                    t.setdefault('emphasis',[g['focus'] for g in marks if g.get('focus')])
        elapsed+=limit
    if longest>FPS*12:
        flags.append('Review the %.1fs stretch without a picture change. Keep it if the reaction matters.'%(longest/FPS))
    if p.get('research',{}).get('flags'):
        flags.append('Check the flagged claims in Research before publishing.')
    if any(t.get('estimatedWords') for t in p['turns']):
        flags.append('Check word timing against the recording. Some timings are estimated.')
    result = dict(cards=count,changes=list(dict.fromkeys(fixes)),checks=list(dict.fromkeys(flags))[:8],
                  cues=sorted(cues,key=lambda c:c['at'])[:24],longestHold=round(longest/FPS,2))
    p['storyboard']['review'] = result
    r['creativeReview'] = result
    return result
