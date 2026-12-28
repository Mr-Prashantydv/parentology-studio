"""No model calls. Use the saved Research directions for a first assembly or keep only hosts."""
from .episode import FPS,frame
from .planner import boundary

# Keywords label the existing Research cue types. No project-specific word or clip IDs.
LABELS={'attention':'Full attention?','care':'Everyday care','time':'Wanting more time',
        'question':'An open question','play':'Time together','school':'Getting ready',
        'study':'Learning together','affection':'The closing thought'}


def window(data,b,q,limit):
    ids=range(b['first_word'],b['last_word']+1)
    first=min(ids,key=lambda i:abs(boundary(data,i)-frame(q['at'])))
    if q['key']=='question':
        first=next((i for i in ids if i>=first and data['words'][i-1]['word'].lower()=='kya'),first)
    end=b['last_word']+1
    if b['stop']-boundary(data,first)<FPS:first=max(b['first_word'],first-2)
    targets=[i for i in range(first+1,end+1) if FPS<=boundary(data,i)-boundary(data,first)<=limit]
    if not targets or boundary(data,first)<data['hosts'][b['host']]['start']+2*FPS:return None
    def cost(i):
        length=boundary(data,i)-boundary(data,first)
        phrase_end=(i==end or data['words'][i-2]['word'].endswith((',',':','?','.','!')))
        return abs(length-2.6*FPS)+(0 if phrase_end else FPS*.6)
    return first,min(targets,key=cost)-1


def draft(data,*,hosts_only=False):
    panels=[]
    decisions=[]
    for b in data['beats']:
        q=max(b['cues'],key=lambda c:c['key']=='play',default=None)
        kind=q['key'] if q else None
        title=LABELS.get(kind,'The opening question' if b['beat']==1 else 'Back to the speaker')
        direction='Hold on '+b['speaker']+' for the complete line.'
        reason=b['direction'] if b['host_only'] else 'Keep the original delivery and give the words room.'
        inserts=[]
        if q and not b['host_only'] and not hosts_only:
            if b['sensitive'] and kind=='question':
                span=window(data,b,q,4*FPS)
                if span:
                    reason='Several possible explanations keep the child’s question open.'
                    direction='Briefly show a branching question mark. Return to the speaker before the next question.'
                    inserts=[dict(kind='graphic',first_word=span[0],last_word=span[1],asset='',
                           concept='A question mark splits into three open paths. No faces or labels.',purpose=reason)]
            elif not b['sensitive']:
                group=[a for a in data['assets'].values() if a['beat']==b['beat'] and a['cue']==kind]
                for a in sorted(group,key=lambda a:not a['preferred']):
                    span=window(data,b,q,min(3.2*FPS,int(a['seconds']*FPS)))
                    if not span:continue
                    reason={'time':'A neutral clock suggests time without assigning a motive to either parent.',
                            'care':'A quiet care routine illustrates the work involved without showing distress.',
                            'play':'Hold one shared activity across the list so the viewer has time to see the interaction.'}.get(kind,'Illustrate the action named in the line.')
                    direction='Cut briefly to “'+a['title']+'”. Keep the original voice continuous.'
                    inserts=[dict(kind='cutaway',first_word=span[0],last_word=span[1],asset=a['id'],concept='',purpose=reason)]
                    break
        for cue in b['cues']:
            text=reason
            if inserts and cue!=q:text='Keep the list together. The shared activity carries this phrase.'
            elif not inserts and not b['host_only']:text='Stay with the presenter.'
            decisions.append(dict(cue=cue['key'],reason=text))
        panels.append(dict(beat=b['beat'],title=title,direction=direction,reason=reason,emphasis='',inserts=inserts))
    return dict(request_id=data['payload']['request_id'],beats=panels,execute=False,cue_decisions=decisions,
                review_flags=data['review']['unverified'],gaps=[])

