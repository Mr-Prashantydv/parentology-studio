"""Find actions and emotional turns without sending dialogue to an extra model."""
import re
from media import check

# Speech -> visible action. A match with only a generic subject like "parent"
# is insufficient. Literal tags are useful for bilingual family footage.
SCENES = [
    ('heart', 'care attention attentive caregiving caregiver dhyan dhyaan dekhbhaal देखभाल ध्यान',
        'parent caring for child', 'caregiving comforting grooming attention'),
    ('seed', 'grow growing grows growth raise raising bada bade बड़ा बढ़ना',
        'child playing independently outdoors', 'growth independence playground'),
    ('people', 'dad daddy papa father pita पापा पिता', 'father and child together', 'father dad'),
    ('people', 'mom mum mother mummy mama maa माँ मम्मी', 'mother and child together', 'mother mom'),
    ('speech', 'listen listens listening hear suno sunna sunte talk बात सुनो सुनना',
        'parent listening to child', 'listening conversation'),
    ('question', 'wonder wondering watch observe watching dekhta dekhti dekho soch sochta dimaag सोच देखता मन',
        'thoughtful child watching', 'thoughtful watching observing curious'),
    ('broken', 'scared worry worried anxious fear afraid anxiety nervous dar darr परेशान डर',
        'anxious child seeking comfort', 'worried anxious teddy scared'),
    ('broken', 'irritation noise shor overwhelm overwhelmed gussa angry anger frustrated चिढ़ गुस्सा',
        'overwhelmed child covering ears', 'overwhelmed covering noise upset'),
    ('broken', 'sad hurt tears rejected irritating lonely rejection udaas dukhi दुख उदास',
        'sad child in tears', 'sad tears crying rejection'),
    ('broken', 'cry crying cries tantrum tantrums rona rota रोना रोता रोती',
        'crying toddler having a tantrum', 'crying tantrum distress'),
    ('heart', 'hug hugging cuddle comfort comforting sambhalna sambhalo गले संभालना',
        'parent comforting and hugging child', 'comforting comfort hugging cuddle hug'),
    ('heart', 'love loving pyaar pyar affection kiss kisses प्यार स्नेह',
        'happy child hugging parent', 'hugging smiling affection'),
    ('clock', 'together saath sath साथ', 'parent and child playing together', 'together superhero playtime'),
    ('check', 'needs feeding feed bhookh hungry भूख खिलाना', 'child eating snack', 'feeding eating snack'),
    ('spark', 'play plays played playing khel khelo khelna games game toys khilone खेल खेलना खिलौने',
        'child playing a game', 'playing playground game toys superhero'),
    ('spark', 'laugh smile laughing smiling khush happy happiness खुश हँसना',
        'happy smiling child', 'happy smiling laughing'),
    ('book', 'learn study studies studying padhai school homework reading read story book stories kahani पढ़ाई किताब कहानी',
        'child reading a book', 'reading homework book studying story'),
    ('spark', 'cook cooking meal kitchen dinner breakfast lunch prepare रसोई',
        'family preparing a meal in kitchen', 'cooking kitchen dinner preparation'),
    ('check', 'eat food khaana khana eating snack खाना',
        'child eating food', 'eating snack food vegetables'),
    ('spark', 'vegetable vegetables sabzi sabji sabziyan sabziyaan subzi subji सब्जी सब्ज़ी सब्जियाँ सब्ज़ियाँ',
        'child choosing fresh vegetables', 'vegetable vegetables carrots peas'),
    ('spark', 'fruit fruits phal फल', 'child choosing fresh fruit', 'fruit fruits apple orange banana'),
    ('spark', 'fridge refrigerator frij फ्रिज फ़्रिज रेफ्रिजरेटर',
        'opening the refrigerator', 'fridge refrigerator'),
    ('check', 'clothes kapde dressing dress brushing comb hair बाल कपड़े',
        'child getting ready for school', 'grooming brushing comb dressing'),
    ('check', 'clean sweep cleaning tidy mess chores wiping saaf साफ',
        'parent and child cleaning together', 'cleaning helping wiping chores'),
    ('clock', 'sleep sleeping bedtime nap night sona सोना नींद', 'child sleeping', 'bedtime sleeping nap'),
    ('clock', 'phone screen tv tablet mobile मोबाइल स्क्रीन', 'child using phone', 'phone tablet screen'),
    # These ideas carry emphasis even when a literal illustration would distract.
    ('clock', 'waqt time samay hour hours minute minutes समय वक्त', '', ''),
    ('question', 'sawaal sawal question why kyun kyon kaise how क्यों सवाल कैसे', '', ''),
    ('check', 'responsibilities responsibility rules zimmedari routine habits आदत जिम्मेदारी', '', ''),
    ('people', 'single parents parent family gender roles parivaar परिवार माता', '', ''),
]
def clean(word):
    return re.sub(r'[^\w\u0900-\u097f]', '', word.casefold().strip('।॥'))

FOODS = {
    'carrot':'carrot carrots gajar gaajar गाजर',
    'peas':'pea peas matar mattar मटर',
    'tomato':'tomato tomatoes tamatar tamaatar टमाटर',
    'cucumber':'cucumber cucumbers kheera khira खीरा',
    'apple':'apple apples seb सेब',
    'orange':'orange oranges santra संतरा',
    'broccoli':'broccoli brokoli ब्रोकली',
    'banana':'banana bananas kela केला',
    'potato':'potato potatoes aloo alu आलू',
}
PRODUCE = {word:kind for kind,words in FOODS.items() for word in words.split()}
INDEX = {word: (kind, query, targets.split()) for kind, keys, query, targets in SCENES for word in keys.split()}
INDEX.update({word:('spark', 'fresh '+kind, FOODS[kind].split()) for word,kind in PRODUCE.items()})
IGNORE = set('child baby children kid kids boy girl young son daughter family parent parents baby mom dad home together video little his her their with that from them about your here there what they have after before help bitana'.split())
NEGATED = set('nahi nahin nhi never doesn’t doesnt don’t dont cannot not no नहीं'.split())

def age_group(description):
    """Use supplied metadata only. Unknown ages are never guessed from faces."""
    words=set(re.findall('[a-z]+',description.lower()))
    if words.intersection(('toddler','infant','newborn','toddlers','babies')):return 'toddler'
    if words.intersection(('teen','teens','teenage','teenager','teenagers')):return 'teen'
    if words.intersection(('school','classroom','classmate','schoolboy','schoolgirl')):return 'school'
    return ''

def mood_conflict(query,description):
    need=set(re.findall('[a-z]+',query.lower()))
    shown=set(re.findall('[a-z]+',description.lower()))
    sad={'cry','cries','crying','tears','tantrum','sad','angry','worried','anxious','lonely','tearful','distress'}
    happy={'laugh','laughing','laughter','smile','smiling','happy','joy','joyful','cheerful'}
    return bool((need & sad and not shown & sad and shown & happy) or
                (need & happy and not shown & happy and shown & sad))

def offering_choice(words):
    """A question about a possible hug is not a description of a hug in progress."""
    for i,word in enumerate(words):
        if word not in ('hug','cuddle','gale','गले','झप्पी','jhappi'):continue
        near=set(words[max(0,i-5):i+6])
        if (near.intersection(('chahiye','chahie','chaahiye','चाहिए','want','prefer')) or
                {'would','like'}<=near or near.intersection(('ya','or','या'))):
            return True
    return False

def find_beats(text, hints, assets):
    """All anchors refer to the supplied dialogue, starting at one."""
    tokens = text.split()
    words = [clean(w) for w in tokens]
    cues = {}
    library_terms = set().union(*(a['keywords'] for a in assets)) - IGNORE
    for i, word in enumerate(words):
        # The Hindi progressive verb can be split across two caption tokens.
        # Match the full phrase so “RO water” and the food “roti” keep their own meanings.
        if (i and words[i-1] in ('ro','रो') and
                word in ('raha','rahi','rahe','rha','rhi','rhe','रहा','रही','रहे')):
            kind, query, targets = 'broken', 'crying child', ['crying','tears','distress']
        elif word == 'pasand' and NEGATED.intersection(words[i+1:i+3]):
            kind, query, targets = 'broken', 'rejected child', ['sad','tears','rejection']
        elif word in INDEX:
            kind, query, targets = INDEX[word]
            if word in ('saath','sath','together','साथ') and set(words[max(i-5,0):i+6]).intersection(
                    ('wash','washing','rinse','rinsing','dho','dhona','धो','धोना')):
                # "Together" describes the action here. It is not a cue to cut to playtime.
                continue
            if word in ('saath','sath','together','साथ') and NEGATED.intersection(words[i+1:i+5]):
                # A child questioning an absence shouldn't be shown playing happily.
                kind, query, targets = 'broken', 'child feeling lonely', ['anxious','lonely','worried']
                word = 'lonely'
        elif word in library_terms and len(word) >= 5:
            kind, query, targets = 'spark', '', [word]
        elif '?' in tokens[i]:
            kind, query, targets = 'question', '', []
        else:
            continue
        if any(cues[k]['query']==query and cues[k]['graphic']==kind for k in range(i-2,i+1) if k in cues):
            continue
        cues[i+1] = dict(focus=i+1, graphic=kind, query=query, targets=targets, keyword=word if targets else None)
    suggested = hints.get('beats', [])
    check(isinstance(suggested,list) and len(suggested)<=len(words), 'Invalid Research beat list.')
    for b in suggested:
        check(isinstance(b,dict) and type(b.get('focus')) is int and 1<=b['focus']<=len(words), 'Invalid Research word anchor.')
        q = b.get('query')
        check(isinstance(q,str) and q.strip(), 'Missing action for Research beat.')
        cue = cues.setdefault(b['focus'], dict(focus=b['focus'], graphic='spark', targets=[]))
        cue.update(query=q.strip()[:160], suggested=b.get('assetId'), live=True)
    if offering_choice(words):
        for cue in cues.values():
            if cue['graphic']=='heart' or re.search(r'\b(hug\w*|embrac\w*|cuddl\w*|comfort\w*)\b',cue['query'],re.I):
                cue.update(holdPresenter=True,query='')
    return [cues[i] for i in sorted(cues)]

def rank_beats(beats, library, scores, columns):
    """Prefer a verified action. Vision similarity alone can confuse moods."""
    for beat in beats:
        targets = set(beat.pop('targets'))
        keyword = beat.pop('keyword',None)
        suggested = beat.pop('suggested',None)
        live = beat.pop('live',False)
        if beat.get('holdPresenter'):
            beat['candidates']=[]
            continue
        if live:
            targets.update(set(re.findall(r'[a-z]{4,}',beat['query'].lower()))-IGNORE)
        hits = []
        for a in library:
            if mood_conflict(beat['query'],' '.join(a['keywords'])):continue
            similarity = scores.get(a['id'],[])
            col = columns.get(beat['query'],len(similarity))
            sim = similarity[col] if col < len(similarity) else 0
            matches = len(a['keywords'] & targets) + 2*(keyword in a['keywords'])
            direct = a['id'] == suggested
            if not matches and not direct:
                continue
            # Prefer a well-matched stretch over an isolated tag in the title.
            weight = 6*direct + min(5,matches) + .2*a['portrait'] + .25*a.get('stock',False) + .25*a['video'] + 10*sim
            hits.append((weight,a['id']))
        hits.sort(key=lambda item:-item[0])
        beat['candidates'] = [key for score,key in hits[:5] if score>=hits[0][0]-1.5]
        column=columns.get(beat['query'])
        if column is not None:
            for key in beat['candidates']:
                windows=getattr(scores,'windows',{}).get(key,[])
                if windows:
                    beat.setdefault('moments',{})[key]=[[row[0],row[column+1]] for row in windows]
