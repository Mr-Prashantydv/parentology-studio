"""One manually approved, text-only trial. No provider or production actions."""
import json, time, argparse, re
from pathlib import Path
from .cases import inputs, fingerprint, OUT, HOME
from .checks import score, offline
from .reference import EXPECTED
PROMPT=(Path(__file__).with_name('prompt.md')).read_text(encoding='utf8')
def prepare():
    cases=inputs()
    checks=offline()
    if not all(checks['tests'].values()):raise RuntimeError('Review local checks before running.')
    return dict(script=fingerprint(cases),key=fingerprint(EXPECTED),prompt=fingerprint(PROMPT)),cases

def trial(provider):
    # The project CLI launcher removes API keys and runs in an empty temporary folder.
    # No tool calls to any other agents are installed in this experiment.
    import models
    record,cases=prepare()
    if provider not in ('codex','claude') or not models.status(provider).endswith('login'):
        raise ValueError('No approved plan session available.')
    if provider=='claude':
        args=['--safe-mode','--restricted','--strict-mcp-config','--disable-slash-commands',
              '--no-session-persistence','--permission-mode','dontAsk','--tools','','--model','opus',
              '--system-prompt',PROMPT,'--output-format','json','-p']
    else:
        args=['exec','--ignore-user-config','--ignore-rules','--skip-git-repo-check','--ephemeral',
              '--sandbox','read-only','-c','forced_login_method="chatgpt"','-c','model_provider="openai"',
              '-c','features.shell_tool=false','-c','web_search="disabled"','-c','model_reasoning_effort="low"','-']
    question=json.dumps({'cases':cases},ensure_ascii=False)
    if provider=='codex':question=PROMPT+'\nData\n'+question
    with (OUT/'trial.json').open('x',encoding='utf8') as handle:
        json.dump(dict(**record,provider=provider,started=time.time()),handle,indent=2)
    start=time.monotonic()
    result=models.runcli(provider,args,question)
    wall=round(time.monotonic()-start,1)
    if result.returncode:
        raise RuntimeError('Plan request failed. No retries or API fallback.')
    raw=result.stdout.strip()
    header=re.search(r'(?im)^model:\s*([\w.-]+)',result.stderr)
    model='Codex CLI · '+header[1] if header else 'Codex CLI default'
    if provider=='claude':
        payload=json.loads(raw)
        if payload.get('is_error'):raise ValueError('Claude returned an error. No retry.')
        model=', '.join(payload.get('modelUsage',{}).keys()) or 'Claude Opus'
        raw=payload['result']
    (OUT/'response.txt').write_text(raw,encoding='utf8')
    decisions=json.JSONDecoder().raw_decode(raw[raw.index('{'):])[0]['decisions']
    if not isinstance(decisions,list):raise ValueError('Malformed batch')
    rows=score(cases,decisions)
    data=dict(**record,model=model,wall=wall,rows=rows,unmatched=len(decisions)-sum(bool(row['decision']) for row in rows))
    (OUT/'result.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print(model,wall,'sec')
    for row in rows:print(row['case']['id'],row['decision'].get('next'),[key for key,ok in row['checks'].items() if not ok])
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--approve-one-plan-request',choices=['claude','codex'])
    args=parser.parse_args()
    if args.approve_one_plan_request:trial(args.approve_one_plan_request)
    else:print('Offline preflight only',prepare()[0])

