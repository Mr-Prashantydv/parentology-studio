"""Build a visual argument on the recorded word clock, before looking for more stock."""
import math
import re

from .beats import anchors

DIRECTION = """
Think about the parent watching on a small phone. Identify a familiar moment of tension, an
honest question the dialogue raises, and the exact line that answers or reframes it. Prefer
specific action to generic excitement. Give the parent an early clue. Keep the speaker visible
for a vulnerable reaction and leave quiet space for the answer. Return to an object already
introduced when the script resolves it. Avoid shame, alarm, invented diagnoses, cliffhangers,
and unrelated distress footage. Do not imply a child cries just because they say no.
For a short pivotal phrase you may add "spotlight":{"first":4,"last":7} to a turn.
These are inclusive one-based word indices within that turn, 2 to 6 words, max 38 characters.
Choose a self-contained contrast, question or payoff, never remove a negation or qualifier.
The offline editor may illustrate the exact words. Do not write captions, code or markup.
Respect the selected opening, let each image explain one idea, and avoid redundant icons.
"""

FPS = 30


def frame(t, seconds):
    return math.floor(seconds * FPS / t['speed'] + .5)


def token(word):
    return word.casefold().strip('".,!?;“”‘’()।:…\'')


def excerpt(words, start, stop):
    if 0 <= start < stop <= len(words) and 2 <= stop - start <= 6:
        text = ' '.join(words[start:stop]).strip('“”"')
        if len(text) <= 38 and not any(ord(c) < 32 for c in text):
            return text
    return ''


def _quotes(text):
    for m in re.finditer(r'["“]([^"“”\n]{2,40})["”]', text):
        yield len(text[:m.start()].split()), m[1]


def _pair(w):
    # Only draw specific objects when the script names them, in their spoken order.
    red = {'red','laal','lal','लाल'}
    blue = {'neeli','neela','nili','nila','blue','नीली','नीला'}
    for j, word in enumerate(w):
        if word not in ('ya','or','या') or not j or j+1 >= len(w):
            continue
        a = j-2 if w[j-1] in ('shirt','शर्ट') else j-1
        b = j+1
        if a >= 0 and any(x in ('shirt','शर्ट') for x in w[a:b+2]):
            if (w[a] in red and w[b] in blue) or (w[a] in blue and w[b] in red):
                return a, b, w[a] in red
    return None


def plan(r, notes):
    p = r['draft']
    if r.get('compareOpenings'):
        r.pop('direction',None)
        return
    turns = p['turns']
    opening = p.get('videoHook') or {}
    cover = opening.get('frames',0) if opening.get('mode') == 'cover' else 0
    cards, chapters = [], []
    r['direction'] = dict(cards=cards, chapters=chapters)
    pair = _pair([token(x) for x in turns[0]['text'].split()])
    elapsed = 0
    for i, (t, note) in enumerate(zip(turns, notes)):
        words = t['text'].split()
        w = [token(x) for x in words]
        clock = [frame(t,x) for x in anchors(t)] + [frame(t,t['duration'])]
        end = clock[-1]
        def find(options, start=0):
            return next((j for j in range(start,len(w)) if w[j] in options),None)

        def add(kind, a, b, title, **options):
            a,b = max(a,0), min(b,end)
            if not p.get('motion',True) or len(cards)>=6 or not 45 <= b-a <= 205:
                return False
            automatic_choice = kind in ('pair','choice') and r.get('autoHook') and elapsed==0
            if elapsed+a < cover or (p.get('openingHook') and elapsed+a < 66 and not automatic_choice):
                return False
            if any(frame(t,s['at']) < b and frame(t,s['end']) > a for s in t.get('scenes',[])):
                return False
            if cards and elapsed+a < cards[-1]['until']+27:
                return False
            # Frame timestamps inside a card are on its own output clock.
            cards.append(dict(i=i, first=a, last=b, until=elapsed+b, title=title,
                              scene=dict(kind=kind,frames=b-a,**options)))
            return True

        if i == 0 and pair and not opening:
            a,b,red = pair
            stop = min(end, clock[min(len(w),b+2)],clock[b]+48)
            reply = next((q for k,q in _quotes(t['text']) if k>b and
                          any(token(x) in ('no','nahi','nahin','neither','नहीं') for x in q.split())
                          and 1<=len(q.split())<=5 and len(q)<=28), '')
            if 12 <= clock[a] < clock[b] - 8 and clock[b]+12 <= stop:
                add('pair',0,stop,'Two shirts',ticks=[clock[a],clock[b]],redFirst=red,
                    text=reply if clock[a]>=60 and not r.get('noQuote') else '')

        # Short either/or questions can use their own typography across topics.
        # Longer clauses, existing artwork and selected hooks keep their picture.
        if not pair and '?' in t['text'] and not (i==0 and opening):
            divider = find({'ya','or','या'})
            if divider is not None and 1<=divider<=3:
                stop = next((k+1 for k in range(divider+1,min(len(w),divider+4)) if '?' in words[k]),0)
                if stop and clock[stop]-clock[divider+1]>=12:
                    labels = [' '.join(words[:divider]).strip('“"'),
                              ' '.join(words[divider+1:stop]).strip('?”"')]
                    if all(1<=len(x)<=18 for x in labels):
                        add('choice',0,min(end,max(60,clock[stop])),'Two choices',text=words[divider],
                            choices=labels,ticks=[0,clock[divider+1]])

        one = find({'pehli','pehle','first','पहली','पहला'})
        two = find({'doosri','dusri','second','दूसरी','दूसरा'})
        if one is not None and two is not None and clock[two]-clock[one] >= 72:
            for index, j in enumerate([one,two],1):
                if elapsed+clock[j] >= cover and end-clock[j]>=35:
                    chapters.append(dict(i=i, first=clock[j],last=min(end,clock[j]+75),number=index))

        tired = find({'thaka','thaki','tired','sleepy','थका','थकी'})
        if tired is not None:
            hungry = find({'hungry','bhookha','bhukha','bhookhi','भूखा','भूखी'},tired+1)
            noise = find({'overstimulated','overloaded','overwhelmed','overstimulation'},(hungry or tired)+1)
            if hungry is not None and noise is not None and clock[noise]-clock[tired]<95:
                begin = max(0,clock[tired]-13)
                stop = min(clock[noise]+75, next((x for x in clock if x>=clock[noise]+65),end))
                label = find({'overwhelm','overwhelmed','overload'},max(0,tired-10))
                term = w[label] if label is not None and label < tired else w[noise]
                add('load',begin,stop,'Overwhelm',text=term.capitalize(),
                    ticks=[clock[k]-begin for k in (tired,hungry,noise)])

        third = find({'third','teesra','teesri','tisra','तीसरा','तीसरी'})
        if pair and third is not None and any(z in ('option','choice','विकल्प') for z in w[third:third+3]):
            agency = find({'autonomy','independence','azaadi','azadi'},max(0,third-16))
            if agency is not None and (agency>=third or clock[third]-clock[agency]>145):
                agency = None
            a = clock[agency] if agency is not None else max(0,clock[third]-55)
            b = min(end-28 if i==len(turns)-1 else end,clock[third]+48)
            if 15 <= clock[third]-a and clock[third]+29 <= b:
                term = w[agency] if agency is not None else w[third]+' '+w[third+1]
                add('third',a,b,'A third option?',text=term.capitalize(),ticks=[clock[third]-a],redFirst=pair[2])

        # A pull quote works across topics. Keep quoted dialogue intact and prefer
        # the actual speaker when a short line already has a clear visual.
        if not any(c['i']==i for c in cards) and end>=180:
            candidates = []
            mark = note.get('spotlight')
            if isinstance(mark,dict) and all(type(mark.get(k)) is int for k in ('first','last')):
                candidates.append((mark['first']-1,mark['last']))
            if end >= 270:
                candidates.extend((k,k+len(q.split())) for k,q in _quotes(t['text']) if '?' in q or '!' in q)
            for a,b in candidates:
                phrase = excerpt(words,a,b)
                if not phrase or clock[a]<45 or clock[b]-clock[a]>111:
                    continue
                first = max(0,clock[a]-6)
                last = min(max(clock[b]+10,first+62,first+len(phrase)*2),end-26)
                if last >= clock[b] and last-first>=len(phrase)*2 and add('quote',first,last,'Spoken phrase',text=phrase):
                    break
        elapsed += end
    p['storyboard']['audience'] = dict(
        opening='Keep the chosen opening.' if opening or p.get('openingHook') else
                'Show the dilemma before the explanation.' if pair else 'Start with the situation in the first line.',
        payoff='Return to the two shirts when a third choice comes up.' if any(c['scene']['kind']=='third' for c in cards)
               else 'Leave space for the last thought.',
        beats=[dict(turn=c['i']+1,at=c['first']/FPS,role=c['title']) for c in cards])
