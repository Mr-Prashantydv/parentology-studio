"""Local full-length motion preview of the verified Shared Parenting edit. Never runs inference."""
from copy import deepcopy
from director_lab.connected import write
from . import motion
from .episode import read,fingerprint,require,FPS,HERE
from .planner import validate_plan,source_window,span
from .session import replay

DEST=motion.DEST.with_name('creative-storyboard-v4')

# Distinct, previously verified portrait clips reviewed as part of this second assembly.
# Preserve the original research classification separately from the current editorial use.
EXTRA={
    'clip:v12':('school',3,'care','Follow the orange bag from the desk to the hands helping the child pack it.'),
    'clip:v13':('school',3,'care','Match the same bag at the locker as the child ties a sneaker.'),
    'clip:v1':('attention',7,'study','Move from getting dressed to a quiet shared book, illustrating time together.'),
    'clip:v25':('affection',7,'affection','Move from shared play to an affectionate moment before the final distinction.'),
}
# Each window is on the original word clock. The branch drawing replaces the V2 static question symbol.
MOTIFS=[
 ('thought',649,700,665,683,'A thought forms','A line lifts into a thought bubble. The dot becomes a little clock.'),
 ('paths',793,846,816,831,'Possible answers','Three open paths grow from a single question. None is marked as the answer.'),
 ('ellipsis',936,976,946,963,'Leave it open','Three dots drift out of an unfinished speech bubble as the speaker leaves the question open.'),
 ('unravel',1034,1076,1056,1062,'Settling together','A knotted line relaxes into a wave on “sambhalna”.'),
 ('list',1158,1215,1191,1204,'More than a checklist','A checklist folds aside to reveal a coral heart.'),
 ('crayon',1258,1304,1276,1292,'A shared drawing','A short crayon stroke turns into a heart beside the shared activity.'),
 ('tree',1359,1403,1378,1393,'The seedling returns','The sprout from the opening grows into a small tree with heart-shaped fruit.'),
 ('give',1403,1482,1418,1443,'Giving love','Two hands meet around the opening heart on “pyaar dena”, then the image clears for the ending.'),
]

def source():
    d=motion.prepare_motion()
    raw,receipt=replay(d,motion.DEST)
    board=motion.assemble(d,raw,'codex')
    audit=read(motion.DEST/'audit.json')
    proof=read(motion.DEST/'preview-test.json')
    require(board==read(motion.DEST/'storyboard.json') and audit['creative_session']==receipt and
            fingerprint(board)==audit['storyboard_id']==proof['storyboard'] and proof['frames']==motion.STOP,
            'The source preview or decision record changed')
    require((motion.DEST/'opening.mp4').is_file() and not board['execute'],'Expected the checked V3 opening')
    return d,board

def insert(d,b,key,start,end):
    asset=d['assets'][key]
    original,beat,cue,description=EXTRA[key]
    original_match=next((c for x in d['result']['sections'] if x['beat']==asset['beat']
                         for c in x['cues'] if c['key']==original and key.split(':')[1] in c['options']),None)
    require(original_match and beat==b['beat'] and original==asset['cue'] and not b['sensitive'] and not b['host_only'],
            'Unreviewed use of a clip')
    shot=span(d,b,start,end)
    first,last=source_window(asset,shot['stop']-shot['start'])
    return dict(**shot,kind='cutaway',asset=key,source_in=first,source_out=last,fallback=b['host'],
                original_beat=asset['beat'],original_cue=original,usage_cue=cue,rights=asset['acquisition'],purpose=description)

def continuation(d,old):
    board=deepcopy(old)
    beats=board['beats']
    # Desk -> backpack -> sneakers, then return to the original expression on “dimaag”.
    b=beats[2]
    a,desk,_,host=b['shots']
    host.update(span(d,b,80,b['last_word']))
    b['shots']=[a,desk,insert(d,b,'clip:v12',67,73),insert(d,b,'clip:v13',74,79),host]
    b['treatment']='Keep both voices untouched. Match the orange backpack across three morning details, then return on the question.'
    b['cues'][0].update(reason='Three angles of the same routine keep the example concrete without showing distress.',
                         additional=['clip:v12','clip:v13'])
    b=beats[6]
    start,shirt,host,play,returning=b['shots']
    shirt.update(span(d,b,131,133))
    shirt['source_in'],shirt['source_out']=source_window(d['assets'][shirt['asset']],shirt['stop']-shirt['start'])
    returning.update(span(d,b,159,b['last_word']))
    b['shots']=[start,shirt,insert(d,b,'clip:v1',134,136),host,play,insert(d,b,'clip:v25',151,158),returning]
    b['treatment']='Follow getting ready with a book, then show shared colouring and affection. Let the plant return as a tree.'
    for q in b['cues']:
        if q['key']=='study':q.update(selected='clip:v1',reason='The shared book connects study and time together.')
        if q['key']=='school':q.update(reason='One clothing detail leads to a shared book.')
    for key in EXTRA:board['assets'][key]=d['assets'][key]
    seen=[]
    for b in beats:
        for s in b['shots']:
            if s['kind']!='cutaway':continue
            asset=board['assets'][s['asset']]
            check=next(x['check'] for x in d['visuals']['items'] if 'clip:'+x['id']==s['asset'])
            require(check['played'] and check['width']*16==check['height']*9 and
                    asset['preview'].startswith('https://assets.mixkit.co/') and
                    asset['rights']=='Mixkit Free License','Unexpected media source or status')
            require(not b['sensitive'] and not b['host_only'] and s['fallback']==b['host']
                    and s['source_out']-s['source_in']==s['stop']-s['start'] and
                    0<=s['source_in']<s['source_out']<=asset['seconds']*FPS,'Invalid stock interval')
            seen.append(s['asset'])
    require(len(seen)==len(set(seen))==len(board['assets']) and set(seen)==set(board['assets']),'Stock reuse or missing media')
    board['pending_assets']=sorted(seen)
    track=board['motion']['cues']
    boundaries={w['at']:w['id'] for w in d['words']}
    shots=[s for b in beats for s in b['shots']]
    for key,start,stop,focus,still,title,reason in MOTIFS:
        require(start>=max(motion.STOP,track[-1]['stop']) and start<focus<=still<stop<=d['total'],'Bad motion window')
        require(start in boundaries and stop in boundaries and focus in boundaries,'Not aligned to a word')
        shot=next(s for s in shots if s['start']<=start<s['stop'])
        require(stop<=shot['stop'] and (shot['kind']!='cutaway' or key=='crayon'),'Overlay outside its designated shot')
        shot['motion_key']=key
        track.append(dict(key=key,start=start,stop=stop,focus=focus,focus_word=boundaries[focus],still=still,
                          title=title,reason=reason,speaker='Navnidhi',variant=key))
    require(all(x['stop']<=846 or x['start']>=936 for x in track),'Unwanted emphasis on self-blame')
    require(all(b['captions']==a['captions'] and b['dialogue']==a['dialogue'] for b,a in zip(beats,old['beats'])),
            'Original captions changed')
    board['checks'].update(validate_plan(d,beats),motion_cues=len(track),motion_stop=d['total'])
    board['motion'].update(stop=d['total'],rationale='Care moves from a hand to daily routines. An open question leads back to shared time, growth and affection.')
    board.update(revision=4,mode='local',baseline_id=fingerprint(old),decision_id=fingerprint([old['decision_id'],MOTIFS,EXTRA]),
                 status='preview for review',execute=False)
    return board

def build():
    d,old=source()
    board=continuation(d,old)
    DEST.mkdir(parents=True,exist_ok=True)
    write(DEST/'storyboard.json',board)
    (DEST/'index.html').write_bytes((HERE/'full_review.html').read_bytes())
    write(DEST/'audit.json',dict(storyboard_id=fingerprint(board),baseline_id=fingerprint(old),script_id=d['request']['script'],
          mode='local',prior='creative-storyboard-v3',opening_frames=motion.STOP,provider_calls=0,
          clips=board['pending_assets'],checks=board['checks'],execute=False,review_flags=board['review_flags']))
    return board

if __name__=='__main__':
    print(build()['checks'])

