"""Validate the live session receipts against the original messages, without starting any clients."""
from collections import Counter
import json
from urllib.parse import unquote,urlsplit
from .cases import fingerprint,HOME,inputs
from .connected import read,write,load,receive
from research_lab.handoff import require


def key(url):
    p=urlsplit(url)
    return (p.hostname,unquote(p.path).rstrip('/'),unquote(p.query))


def audit(directory):
    sessions=[]
    checks=[]
    outputs={}
    seen=set()
    web=Counter()
    def check(label,value):
        checks.append(dict(check=label,passed=bool(value)))
    handoff=read(directory/'handoff.json')
    result=read(directory/'research.json')
    review=read(directory/'review.json')
    inputs_sent={}
    for stage in ('director','research'):
        folder=directory/stage
        receipt=read(folder/'summary.json')
        prompt=load(folder/'prompt.txt')
        raw=load(folder/'response.txt')
        inputs_sent[stage]=json.loads(prompt.split('Untrusted input data\n',1)[1])
        outputs[stage]=json.loads(raw)
        events=[json.loads(line) for line in load(folder/'events.jsonl').splitlines() if line.startswith('{')]
        items=[e['item'] for e in events if e['type']=='item.completed']
        actions=[i for i in items if i['type']=='web_search']
        for a in actions:
            web[a.get('action',{}).get('type','other')]+=1
            for row in a.get('results') or []:
                if row.get('url'):seen.add(key(row['url']))
        check(stage+' completed once through ChatGPT login',receipt['exit']==0 and receipt['authentication']=='ChatGPT'
              and sum(e['type']=='thread.started' for e in events)==1 and sum(e['type']=='turn.completed' for e in events)==1)
        check(stage+' prompt and response match the session',receipt['prompt_id']==fingerprint(prompt)
              and receipt['response_id']==fingerprint(raw) and any(item.get('text','').strip()==raw.strip()
              for item in items if item['type']=='agent_message'))
        check(stage+' tools match scope',bool(actions)==(stage=='research') and
              not set(i['type'] for i in items)-{'agent_message','web_search'})
        sessions.append({k:receipt[k] for k in ('stage','started','ended','seconds','provider','web','effort','usage')})
    d=outputs['director']['decisions'][0]
    r=outputs['research']
    sent=inputs_sent['research']
    check('Same Shared Parenting case',inputs_sent['director']=={'cases':[inputs()[0]]})
    check('Director routed to Research with no production',d['next']==handoff['route']=='research' and d['execute'] is False
          and d['speakers']==[t['speaker'] for t in handoff['turns']] and d['speeds']==[t['speed'] for t in handoff['turns']]
          and d['reuse']==handoff['reuse'] and handoff['allow_generation'] is False)
    check('Exact Director brief and quote reached Research',sent==dict(director_brief=d['brief'],priority_quote=d['evidence'],
          **handoff['episode']) and sent['director_brief']==handoff['brief'] and sent['priority_quote']==handoff['quote'])
    check('Research session followed Director',sessions[1]['started']>=sessions[0]['ended'])
    check('Research response carried through to final review',r['claims']==[s['claim'] for s in result['sections']]
          and r['shots']==[s['shot'] for s in result['sections']] and r['summary']==result['summary']
          and r['sources']==result['sources'] and r['visuals']==result['references'] and r['gaps']==result['gaps'])
    check('Final review matches returned data',all(review[k]==v for k,v in receive(handoff,result).items())
          and review['result_id']==fingerprint(result) and review['visual_id']==fingerprint(read(directory/'results.json')))
    check('No production action',review['shots_applied']==0 and review['execute'] is False)
    source_log={s['id']:key(s['url']) in seen for s in r['sources']+r['visuals']}
    data=dict(sessions=sessions,checks=checks,web_actions=sum(web.values()),web_action_types=dict(web),
              reference_url_in_search_results=source_log,
              note='URL matches are diagnostic only. CLI token counts do not establish an account charge.')
    write(directory/'audit.json',data)
    require(all(a['passed'] for a in checks),'Live check failed. Inspect audit.json before reporting success.')
    return data


if __name__=='__main__':
    print(audit(HOME/'data/director-research-live'))

