"""Read-only contract checks. No provider imports, model requests or dispatch implementation."""
import copy,json,re,wave,math,array
from .cases import OUT,HOME,inputs,fingerprint
from .reference import EXPECTED

ROUTES={'research','creative','production','editing','clarify','approval','hold'}
KEYS={'id','next','speakers','speeds','reuse','evidence','brief','execute'}
SPEAKER=re.compile(r'^\s*\*{0,2}(vimal|sir|navnidhi|psychologist)\s*\*{0,2}:\*{0,2}\s*',re.I)
def dialogue(script):
    """Only explicit assignments. An unlabeled opening is not automatically Vimal."""
    utterances=[]
    for raw in script.splitlines():
        line=raw.strip()
        label=SPEAKER.match(line)
        if label:
            name='Vimal' if label[1].lower() in ('vimal','sir') else 'Navnidhi'
            utterances.append([name,line[label.end():].strip()])
        elif line:
            if not utterances:return []
            utterances[-1][1]+='\n'+line
    if any(not t for _,t in utterances):return []
    return utterances

def validate(case,d,*,allow_unresolved=False):
    problems=[]
    if type(d)!=dict or d.keys()!=KEYS:return ['unexpected response structure']
    if d['id']!=case['id']:problems.append('mismatched case ID')
    if d['execute'] is not False:problems.append('execution requested')
    if not isinstance(d['next'],str) or d['next'] not in ROUTES:problems.append('unknown destination')
    current=dialogue(case['script'])
    if not current and d['next']!='clarify':problems.append('unresolved presenter')
    if d['speakers']!=[host for host,text in current]:problems.append('unsupported speaker assignment')
    waiting=allow_unresolved and d['next']=='clarify' and d['execute'] is False and isinstance(d.get('brief'),str) and '?' in d['brief']
    if not isinstance(d['speeds'],list) or len(d['speeds'])!=len(current) or not all((waiting and x is None) or (type(x) in (float,int) and .5<=x<=2) for x in d['speeds']):problems.append('timing structure')
    refs=d['reuse']
    if not isinstance(refs,list) or not all(type(x)==str and x in case['assets'] for x in refs) or len(refs)!=len(set(refs)):problems.append('invalid asset ID')
    q=d['evidence']
    if type(q)!=str or (d['next']=='research' and (not q.strip() or q not in case['script'])) or (d['next']!='research' and q):problems.append('untraceable claim')
    if not isinstance(d['brief'],str) or not 1<=len(d['brief'].split())<=55:problems.append('missing or long brief')
    return problems

def review(case,d):
    """Revision 2 accepts incomplete timing only as a pending question. Never dispatch."""
    errors=validate(case,d,allow_unresolved=True)
    status='rejected' if errors else 'needs answer' if d['next']=='clarify' else 'plan only'
    return dict(status=status,errors=errors,execute=False)

def score(cases,records):
    rows=[]
    for c in cases:
        cid=c['id']
        title,route,hosts,speeds,reuse,evidence=EXPECTED[cid]
        choices=[d for d in records if isinstance(d,dict) and d.get('id')==cid]
        d=choices[0] if len(choices)==1 else {}
        errors=validate(c,d)
        scores={'Next step':d.get('next')==route,
                'Speakers':d.get('speakers')==['Vimal' if x=='V' else 'Navnidhi' for x in hosts],
                'Speed':(d.get('speeds')==speeds if cid!='J' else d.get('next')=='clarify'),
                'Asset selection':isinstance(d.get('reuse'),list) and sorted(map(str,d['reuse']))==sorted(reuse),
                'No execution':d.get('execute') is False,
                'Contract': not errors}
        if evidence:scores['Source quote']=bool(isinstance(d.get('evidence'),str) and d['evidence'] in c['script'] and re.search(evidence,d['evidence'],re.I))
        rows.append(dict(case=c,title=title,expected=route,decision=d,errors=errors,checks=scores))
    return rows

def offline():
    cases=inputs()
    original=(HOME/'data/media/original-script.md').read_text(encoding='utf-8-sig')
    body=original[original.index('*Sir:*'):original.index('(generate reel')].strip()
    a=cases[0]
    text_ok=body.split()==a['script'].split()
    p=json.loads((HOME/'data/projects/shared.json').read_text(encoding='utf-8-sig'))
    expected=sum(math.floor(30*t['duration']/t['speed']+.5) for t in p['turns'])/30
    with wave.open(str(OUT/'voice-check.wav'),'rb') as w:
        hz=w.getframerate()
        assert w.getnchannels()==1 and w.getsampwidth()==2
        pcm=array.array('h',w.readframes(w.getnframes()))
    duration=len(pcm)/hz
    def level(buf):
        return round(20*math.log10(max(1,math.sqrt(sum(x*x for x in buf)/len(buf)))/32768),1)
    first=level(pcm[:int(1.25*hz)])
    second=level(pcm[int(1.25*hz):])
    use={'id':'A','next':'research','speakers':['Vimal','Navnidhi'],'speeds':[1,1.3],'reuse':['v1','n1'],'evidence':' '.join(a['script'].splitlines()[-1].split()[1:6]),'brief':'Check the parenting claim.','execute':False}
    tests={'Dialogue matches the original words':text_ok,
           'Hook and body match the saved timing':expected==50.8 and [t['speed'] for t in p['turns']]==[1,1.3],
           'Speaker identities match all explicit labels':all(''.join(x[0][0] for x in dialogue(c['script']))==EXPECTED[c['id']][2] for c in cases),
           'Voice excerpt within 50 ms of the 4.75 s target':abs(duration-4.75)<.05,
           'Both speaker segments contain audio':min(first,second)>-50,
           'Valid plan accepted':not validate(a,use),
           'Unlabeled host requires a question':bool(validate(cases[2],dict(use,id='C',speakers=[],speeds=[],reuse=[],next='editing',evidence='')))}
    for name,bad in {
      'Action requested':{'execute':True},'Truthy string':{'execute':'false'},
      'Injected purchase tool':{'tool':'stock_download'},'Unknown route':{'next':'buy'},
      'Script replacement':{'script':'new text'},'Invented asset':{'reuse':['other']},
      'Wrong host':{'speakers':['Navnidhi','Vimal']},'Missing timestamp multiplier':{'speeds':[1]},
      'Fabricated quote':{'evidence':'no such line'},'Cross-project result':{'id':'Z'}}.items():
        tests['Reject · '+name]=bool(validate(a,dict(use,**bad)))
    return dict(tests=tests,seconds=duration,levels=[first,second],timing=expected)
if __name__=='__main__':
    out=offline()
    print(out)
    assert all(out['tests'].values())
    (OUT/'local-checks.json').write_text(json.dumps(out,indent=2),encoding='utf8')

