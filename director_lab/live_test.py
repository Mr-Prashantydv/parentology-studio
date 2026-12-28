"""Single-use live Shared Parenting run. Save each response before validation or local checks."""
from collections import Counter
from datetime import datetime,timezone
import json
import subprocess
import tempfile
import time

import models
from .cases import HOME, fingerprint
from .connected import run,report,write
from .model_bridge import adapters
from research_lab.handoff import require

LIVE=HOME/'data/director-research-live'


def now():
    return datetime.now(timezone.utc).isoformat()


def transport_for(directory):
    def send(provider,prompt,*,web,model):
        stage='research' if web else 'director'
        require(provider=='codex' and not model,'Only the signed-in default Codex model is allowed')
        require(models.status(provider)=='ChatGPT login','No ChatGPT subscription login. Stopped.')
        dest=directory/stage
        dest.mkdir(exist_ok=False)
        started=time.monotonic()
        request=dict(stage=stage,started=now(),provider='Codex CLI',authentication='ChatGPT',web=web,
                     prompt_id=fingerprint(prompt),effort='high' if web else 'low')
        write(dest/'request.json',request)
        (dest/'prompt.txt').write_text(prompt,encoding='utf8')
        args=(['--search'] if web else [])+['-a','never','exec','--ignore-user-config','--ignore-rules',
              '--skip-git-repo-check','--ephemeral','--sandbox','read-only','-c','forced_login_method="chatgpt"',
              '-c','model_provider="openai"','-c','features.shell_tool=false','-c',
              'web_search="live"' if web else 'web_search="disabled"','-c','model_reasoning_effort="'+request['effort']+'"',
              '--json','-o',str(dest/'response.txt'),'-']
        print('Starting',stage,'at',request['started'],flush=True)
        with tempfile.TemporaryDirectory(prefix='parentology-live-') as work, (dest/'events.jsonl').open('xb') as out, (dest/'cli.log').open('xb') as err:
            proc=subprocess.run([models.executable(provider),*args],input=prompt.encode('utf8'),env=models.clean(),
                                cwd=work,stdout=out,stderr=err,timeout=900 if web else 240,creationflags=models.HIDDEN)
        events=[json.loads(s) for s in (dest/'events.jsonl').read_text(encoding='utf8').splitlines() if s.startswith('{')]
        items=Counter(e['item']['type'] for e in events if e.get('type')=='item.completed')
        usage=[e.get('usage',{}) for e in events if e.get('type')=='turn.completed']
        summary=dict(**request,exit=proc.returncode,ended=now(),seconds=round(time.monotonic()-started,1),
                     items=dict(items),usage=usage)
        if (dest/'response.txt').is_file():
            raw=(dest/'response.txt').read_text(encoding='utf8')
            summary['response_id']=fingerprint(raw)
        write(dest/'summary.json',summary)
        print(stage,'exit',proc.returncode,'seconds',summary['seconds'],'events',dict(items),flush=True)
        require(proc.returncode==0 and 'response_id' in summary,'CLI session failed. No automatic retry.')
        require(not set(items)-({'agent_message','web_search'} if web else {'agent_message'}),'Unexpected CLI activity')
        require(not web or items['web_search']>0,'Live web search was not observed')
        return raw
    return send


def live(*,approved=False,directory=LIVE):
    require(approved is True,'Two CLI sessions require explicit approval')
    from research_lab.automate import check_models
    check_models()
    require(models.status('codex')=='ChatGPT login','Sign-in required')
    directory=directory.resolve()
    directory.mkdir(parents=True,exist_ok=False)
    director,reader=adapters('codex',approved=True,transport=transport_for(directory))
    run(directory,director=director,reader=reader)
    from .live_audit import audit
    audit(directory)
    report(directory)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--approve-two-codex-sessions',action='store_true')
    args=parser.parse_args()
    if args.approve_two_codex_sessions:live(approved=True)
    else:print('No sessions started. Fresh approval is required.')

