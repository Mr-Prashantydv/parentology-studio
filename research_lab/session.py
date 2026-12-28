"""One explicitly authorized web-research session in an empty directory."""
from pathlib import Path
import json,subprocess,tempfile,time,re,argparse
from models import executable, clean, status
from media import ROOT,DATA,HIDDEN

OUT=DATA/'research-review'
OUT.mkdir(exist_ok=True)
PROMPT=Path(__file__).with_name('research.md').read_text(encoding='utf-8')
def save(name,v):
    (OUT/name).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def prepare():
    raw=(DATA/'media/original-script.md').read_text(encoding='utf-8-sig')
    original=raw.split('*Sir:*',1)[1].split('(generate reel',1)[0].replace('*Psychologist:*','').split()
    p=json.loads((DATA/'projects/shared.json').read_text(encoding='utf8'))
    assert original==' '.join(t['text'] for t in p['turns']).split()
    assert len(original)==175
    data=[]
    start=0
    for k,t in enumerate(p['turns']):
        words=t['words']
        breaks=[0]+([i for i,w in enumerate(words) if any(abs(w['start']-n)<0.01 for n in [7.88,20.48,24.52,32.45,34.96,50.96])] if k else [])
        end=start+round(t['duration']*30/t['speed'])/30
        for a,b in zip(breaks,breaks[1:]+[len(words)]):
            data.append(dict(beat=len(data)+1,speaker=t['speaker'],start=round(start+words[a]['start']/t['speed'],2),
                       end=round(start+words[b]['start']/t['speed'],2) if b<len(words) else round(end,2),
                       dialogue=' '.join(w['word'] for w in words[a:b])))
        start=end
    assert len(data)==8 and original==' '.join(b['dialogue'] for b in data).split()
    archive=json.loads((DATA/'library.json').read_text(encoding='utf8'))
    items=[a for a in archive if a.get('source')=='Parentology archive'][:4]
    package=dict(beats=data,local_clips=[dict(id='A'+str(i+1),title=a['title'],seconds=a['duration']) for i,a in enumerate(items)])
    save('brief.json',package)
    return package
def launch():
    assert status('codex')=='ChatGPT login','Plan session not available'
    package=prepare()
    args=['--search','-a','never','exec','--ignore-user-config','--ignore-rules','--skip-git-repo-check','--ephemeral','--sandbox','read-only',
          '-c','forced_login_method="chatgpt"','-c','model_provider="openai"','-c','features.shell_tool=false',
          '-c','web_search="live"','-c','model_reasoning_effort="high"',
          '--json','-o',str(OUT/'response.txt'),'-']
    with (OUT/'session.json').open('x',encoding='utf-8') as f:
        json.dump({'started':time.time(),'mode':'subscription, web only'},f)
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='parentology-research-') as tmp, (OUT/'events.jsonl').open('wb') as out, (OUT/'cli.log').open('wb') as err:
        proc=subprocess.run([executable('codex'),*args],input=(PROMPT+'\n\nEpisode input\n'+json.dumps(package,ensure_ascii=False)).encode(),env=clean(),
                            cwd=tmp,stdout=out,stderr=err,timeout=720,creationflags=HIDDEN)
    events=[json.loads(x) for x in (OUT/'events.jsonl').read_text('utf8').splitlines() if x.startswith('{')]
    calls=[e.get('item',{}).get('type','') for e in events if e.get('type')=='item.completed']
    summary=dict(exit=proc.returncode,seconds=round(time.monotonic()-start,1),items={x:calls.count(x) for x in set(calls)})
    save('summary.json',summary)
    print(summary)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--approved-once',action='store_true')
    if parser.parse_args().approved_once:launch()
    else:print(prepare())

