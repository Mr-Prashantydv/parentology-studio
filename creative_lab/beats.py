"""Compile short, timed presenter cutaways. All times on a turn are source seconds."""
import math
from media import check
from . import narration

PROMPT = """
For this edit also return a "beats" list inside each turn. Use the exact one-based
focus values from that turn's Research beats. Pick only listed candidate IDs at
each focus, or null to stay on the presenter. Optional graphics may also use
kite, book, broken and people. Plan a short burst of action around the hook,
leave time on the presenter between cutaways and hold on the closing emotion.
Keep the supplied spoken script intact."""

NARRATION_PROMPT = """
This is a voice-only reel. Build the picture from the spoken words. Each take includes
word starts and reserved illustration ranges in source seconds. Let the editor draw
those ranges. Fill the gaps with the strongest verified footage for the action.
Start on the subject or object in the question. A close view of the real object
can establish context without claiming a reaction the clip doesn't show.
For each turn supply "beats":[{"focus":1,"assetId":"candidate ID","graphic":"spark"}]
using only exact one-based Research positions and that position's listed IDs.
Choose a distinct action for the next shot. Use null for missing or unsuitable
footage. Direct literal matches may be retained by the editor. Don't invent scenes
in prose. For a clear spoken reaction you can add "punchWord" to the turn with the
one-based word number to cut closer. Preserve every spoken word and its timing."""

def anchors(t):
    """Same weighted estimates as the player for a recording without timestamps."""
    parts=t['text'].split()
    span=t['duration']
    recorded=t.get('words',[])
    if len(recorded)==len(parts):
        points=[w.get('start') if isinstance(w,dict) else None for w in recorded]
        if all(type(x) in (float,int) and 0<=x<span for x in points) and points==sorted(points):
            return points
    weights=[len(w)+3 for w in parts]
    unit=span/sum(weights)
    cursor=0
    points=[]
    for weight in weights:
        points.append(cursor*unit)
        cursor+=weight
    return points

def directions(s, choice, media, count, motifs):
    """Constrain each model choice to the matching Research beat and local library."""
    beats={b['focus']:dict(b) for b in s.get('beats',[])}
    decisions=choice.get('beats',[])
    check(isinstance(decisions,list) and len(decisions)<=len(beats), 'Invalid Creative beat list.')
    seen=set()
    for b in decisions:
        check(isinstance(b,dict) and type(b.get('focus')) is int and b['focus'] in beats and
              b['focus'] not in seen, 'Invalid Creative beat anchor.')
        seen.add(b['focus'])
        cue=beats[b['focus']]
        if 'graphic' in b:
            check(b['graphic'] in motifs,'Unknown motion graphic.')
            cue['graphic']=b['graphic']
        if 'assetId' in b:
            key=b['assetId']
            if key in (None,'','null'):
                cue.update(candidates=[],query='')
            else:
                check(isinstance(key,str) and key in cue['candidates'] and key in media,
                      'Creative selected an unverified clip for a beat.')
                cue['candidates']=[key]
    key=choice.get('assetId')
    if key not in (None,'','null'):
        check(isinstance(key,str) and key in s['candidates'] and key in media,'Creative selected an unverified clip.')
        # Accept a single action recommendation from agents using the original schema.
        if not decisions:
            slot=next((b for b in beats.values() if key in b['candidates']),None)
            if slot:
                slot['candidates']=[key]
            else:
                focus=choice.get('focus',max(1,count//2))
                beats[focus]=dict(focus=focus,candidates=[key],graphic=choice.get('graphic','spark'),query=s['query'])
    return sorted(beats.values(),key=lambda b:b['focus'])

def marks(points, seconds, beats, turn, choice):
    """Emphasize the significant word in each phrase, with space between drawings."""
    events=[]
    if 'graphic' in choice:
        events.append((0,choice.get('focus',max(1,len(points)//2)),choice['graphic']))
    for b in beats:
        kind=b['graphic']
        rank={'clock':2,'heart':2,'book':2,'question':3,'broken':3,'people':4}.get(kind,5)
        events.append((rank,b['focus'],kind))
    for i in range(math.ceil(seconds/3.4)):
        anchor=min(range(len(points)),key=lambda j:abs(points[j]-i*3.4-.7))
        events.append((8,anchor+1,('speech','spark','seed','check')[i%4]))
    selected=[]
    for rank,focus,kind in sorted(events):
        t=points[focus-1]
        if any(abs(t-mark['time'])<(4 if kind==mark['kind'] else 2) for mark in selected):
            continue
        selected.append(dict(time=t,kind=kind,focus=focus))
    result=[]
    for event in sorted(selected,key=lambda item:item['time']):
        start=max(0,min(seconds-1,event['time']-.25))
        if event['kind']=='kite' and event['time']<1.2:start=0
        if result:
            start=max(start,result[-1]['at']+1)
            result[-1]['end']=min(result[-1]['end'],start)
        if seconds-start<.45 and result:continue
        result.append(dict(kind=event['kind'],at=start,end=min(seconds,start+1.65),focus=event['focus']))
    return result

def source_start(beat,key,item,duration,lead=0,previous=None):
    """Fit the best sustained moment and keep a continuous pre-roll for a visual opener."""
    upper=max(0,item['duration']-duration-.06)
    lower=min(lead,upper)
    def fit(value):return max(lower,min(upper,value))
    preferred=fit(item.get('inPoint',0))
    evidence=beat.get('moments',{}).get(key,[])
    if not evidence:
        return max([lower,upper],key=lambda x:abs(x-previous)) if previous is not None else preferred
    def rank(row):
        centre,similarity=row
        start=fit(centre-.5*duration)
        # If the action is equally clear, prefer the library's hand-picked trim.
        # For a second use favor a different portion of the same recording.
        if previous is not None:
            return similarity - .045*max(0,1-abs(start-previous)/duration)
        return similarity - .0005*min(2,abs(start-preferred))
    centre,_=max(evidence,key=rank)
    return round(fit(centre-.5*duration),5)

def windows(points, seconds, beats, media, used, elapsed, discovery, searches, voice, trims=None, *, narration_span=False):
    """Choose a few distinct actions. Keep adjacent clips for short spoken lists."""
    start_limit=0 if voice else 1.1
    if trims is None:trims={}
    slots=[]
    matched=[points[b['focus']-1] for b in beats if b['candidates']]
    for b in beats:
        t=points[b['focus']-1]
        options=[k for k in b['candidates'] if k in media and media[k]['duration']>=.85]
        if not options and not (discovery and b['query'] and b['query'] not in searches):
            continue
        if not options and any(abs(t-other)<4 for other in matched):
            continue
        if slots and (t-slots[-1][0]<.6 or (b['query'] and b['query']==slots[-1][1]['query'] and t-slots[-1][0]<5)):
            # Let the last word carry the visual in a repeated phrase. Prefer
            # a fresh angle to repeating a closely spaced action.
            if b['query']==slots[-1][1]['query'] or any(previous[2]==slots[-1][2] for previous in slots[:-1]):
                slots[-1]=(t,b,options)
            continue
        slots.append((t,b,options))

    boundary=start_limit
    covered=0
    result=[]
    for j,(t,b,options) in enumerate(slots):
        available=[k for k in options if k not in used or (len(used[k])<2 and elapsed+t-used[k][-1]>6.5)]
        # A nearby school or teen shot reads as a different story after a toddler.
        # Unknown ages are left untouched. A new scene may introduce a new subject.
        if used:
            previous=max(used,key=lambda k:used[k][-1])
            age=media[previous].get('age')
            if age and elapsed+t-used[previous][-1]<6.5:
                available=[k for k in available if media[k].get('age') in (None,'',age)]
        key=next((k for k in available if k not in used),available[0] if available else None)
        if not key and (options or b['query'] in searches or len(searches)>=6):
            continue
        if key in used and result and t-result[-1]['at']<3.6:
            continue
        start=min(points+[seconds],key=lambda x:abs(x-(t-.68)))
        if voice and not result and (not narration_span or t<=1.4):start=0
        start=max(boundary,start)
        if start>t+.4 or seconds-start<.85:continue
        length=(2.35,2.7,2.12,2.55)[len(result)%4]
        if voice:length=3.4
        if key:length=min(length,media[key]['duration']-.06)
        end=min(seconds,start+length)
        next_start=slots[j+1][0]-.35 if j+1<len(slots) else seconds
        # A rapid montage is only useful for two or three adjacent, distinct actions.
        adjacent=.8<=next_start-start<=1.7 and (len(result)<2 or result[-2]['at']+result[-2]['duration']<result[-1]['at']-.5)
        if adjacent:
            end=min(end,next_start)
        elif next_start>end and next_start-end<1:
            end=max(start+1.1,next_start-1)
        close=[x for x in points+[seconds] if .8<=x-start<=length+.16 and x<=seconds]
        if close:end=min(close,key=lambda x:abs(x-end))
        if key and narration_span and j==len(slots)-1 and 0<seconds-end<=1.15:
            end=seconds
        if key:end=min(end,start+media[key]['duration']-(.06 if narration_span else .04))
        duration=end-start
        if duration<.8 or (not voice and covered+duration>max(2.5,seconds*.54)):continue
        shot=dict(assetId=key,at=start,duration=duration,query=b['query'] or media[key]['title'],rate=1)
        if key:
            lead=start if not elapsed and not result and start<=1.1 else 0
            shot['inPoint']=source_start(b,key,media[key],duration,lead,trims.get(key))
            trims[key]=shot['inPoint']
            used.setdefault(key,[]).append(elapsed+start)
        else:
            searches.add(b['query'])
        result.append(shot)
        covered+=duration
        boundary=end+(0 if adjacent or voice else 1.0)
    return result


def narration_windows(turn,shot,choice,points,beats,media,used,elapsed,discovery,searches,trims,motion):
    cues=narration.picture_beats(turn,shot,beats,media)
    cuts=[]
    for start,end,slots in narration.segments(turn,points,cues):
        # Keep the original one-based indices. Clamp anchors outside the active
        # interval so a trim cannot extend into an illustration.
        local=[max(0,min(end-start,x-start)) for x in points]
        for cut in windows(local,end-start,slots,media,used,elapsed+start,
                           discovery,searches,True,trims,narration_span=True):
            cut['at']+=start
            cuts.append(cut)
    narration.accent(turn,points,cuts,media,choice,motion)
    return cuts

def keep_marks_on_presenter(graphics, cuts):
    """Avoid letting a drawing carry across a brief close-up at a cut boundary."""
    for graphic in graphics:
        for cut in cuts:
            if not cut.get('assetId'):continue
            start,end=graphic['at'],graphic['end']
            first=cut['at']
            last=first+cut['duration']
            # Let a longer drawing on the presenter settle before changing picture.
            if start+.7<=first<end and (graphic['kind']=='kite' or end-first<=.45):
                graphic['end']=first
            elif start<last<=start+.45 and end-last>=.65:
                graphic['at']=last


def compile_signature(r, notes, plan, media, motifs):
    p=r['draft']
    research=p['research']
    shots=[]
    choices=[]
    used={}
    trims={}
    searches=set()
    elapsed=0
    for i,(turn,s,choice) in enumerate(zip(p['turns'],research['shots'],notes)):
        check(s['turn']==i+1,'Research cues are out of order.')
        speed=turn['speed']
        seconds=turn['duration']/speed
        points=[x/speed for x in anchors(turn)]
        focus=choice.get('focus',1)
        check(type(focus) is int and 1<=focus<=len(points),'Invalid emphasis word.')
        check(choice.get('graphic','spark') in motifs,'Unknown motion graphic.')
        frame=choice.get('framing',1.02)
        check(type(frame) in (int,float) and math.isfinite(frame) and 1<=frame<=1.15,'Invalid framing.')
        turn['zoom']=frame
        beats=directions(s,choice,media,len(points),motifs)
        check(all(type(b['focus']) is int and 1<=b['focus']<=len(points) and b['graphic'] in motifs and
                  all(key in media for key in b['candidates']) for b in beats),'Invalid Research beat.')
        graphics=marks(points,seconds,beats,i,choice)
        if p.get('narrationOnly'):
            cuts=narration_windows(turn,s,choice,points,beats,media,used,elapsed,
                                   r.get('allowDiscovery'),searches,trims,p.get('motion',True))
        else:
            cuts=windows(points,seconds,beats,media,used,elapsed,r.get('allowDiscovery'),searches,turn.get('voiceOnly'),trims)
        # Leave faces unobstructed during the opening comparison. An explicit
        # Creative direction may still choose an opening graphic.
        if (i==0 and cuts and cuts[0]['assetId'] and cuts[0]['at']<=1.1 and 'graphic' not in choice):
            later=[g for g in graphics if g['at']>=cuts[0]['at']]
            if later:graphics=later
        if not turn.get('voiceOnly'):keep_marks_on_presenter(graphics,cuts)
        if p.get('narrationOnly') and len(points)>1 and turn.get('captionBreaks') and '?' in turn['text'].split()[-1]:
            graphics=[dict(kind='question',at=max(0,points[-2]-.08),end=seconds,focus=len(points))]
        turn['graphics']=[dict(g,at=g['at']*speed,end=min(turn['duration'],g['end']*speed)) for g in graphics
                          if not any(g['at']*speed<x['end'] and g['end']*speed>x['at'] for x in turn.get('scenes',[]))]
        for cut in cuts:
            start=round(cut['at']*speed,5)
            end=min(turn['duration'],round((cut['at']+cut['duration'])*speed,5))
            shots.append(dict(cut,i=i,at=start,duration=end-start))
        note=dict(turn=i+1,graphic=graphics[0]['kind'],focus=graphics[0]['focus'],
                  assetId=cuts[0]['assetId'] if cuts else None,reason=str(choice.get('reason') or s['explanation'])[:240])
        if p.get('narrationOnly'):
            note['scenes']=turn['scenes']
            labels=[media[c['assetId']]['title'] for c in cuts if c.get('assetId')]
            labels.extend(scene['title'] for scene in turn['scenes'])
            if labels:note['reason']=' · '.join(dict.fromkeys(labels))[:240]
        choices.append(note)
        elapsed+=seconds
    p['storyboard']=dict(script=research['script'],concept=str(plan.get('concept') or r['brief']['brief'])[:550],
                         choices=choices,flags=research['flags'])
    return shots
