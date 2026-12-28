"""One approved Shared Parenting test. No automatic retries, live media or production dispatch."""
from pathlib import Path

from creative_lab.episode import SOURCE
from research_lab.handoff import require, saved_brief
from . import workflow
from .cases import HOME, inputs, fingerprint
from .connected import connect, read, load, write
from .live_audit import audit
from .live_test import transport_for, now
from .model_bridge import adapters

LIVE = HOME / 'data/three-agent-live'


def episode():
    return load(HOME / 'data/media/original-script.md'), read(HOME / 'data/projects/shared.json')


def prepare_research(*, approved=False, directory=LIVE):
    """Claim this run once, then save the fresh Director and Research handoffs."""
    require(approved is True, 'Approval for the three Codex CLI sessions is required')
    script, project = episode()
    case, brief = inputs()[0], saved_brief()
    archive = read(SOURCE / 'results.json')
    require(fingerprint(archive) == read(SOURCE / 'review.json')['visual_id'], 'Changed visual verification cache')
    require(project['id'] == 'shared' and fingerprint(script) == read(SOURCE / 'handoff.json')['script']
            and brief['beats'] == archive['beats'], 'Shared Parenting script or timing changed')
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    write(directory / 'run.json', dict(started=now(), script_id=fingerprint(script), project_id=fingerprint(project),
          visual_id=fingerprint(archive), stages=['director', 'research', 'creative'], web=['research'],
          mode='Codex CLI', allow_generation=False, execute=False))
    def saved_checks(beats, words, target):
        require(beats == archive['beats'] and target == directory, 'Mismatched footage timeline')
        write(directory / 'results.json', archive)
        return archive
    director, reader = adapters('codex', approved=True, transport=transport_for(directory))
    connect(script, project, case, brief, directory, director=director, reader=reader, visual_run=saved_checks)
    return audit(directory)

 
def creative_request(directory):
    """Resume only after the exact two upstream sessions have passed the handoff audit."""
    from .connected import receive
    run = read(directory / 'run.json')
    script, project = episode()
    require(run['script_id'] == fingerprint(script) and run['project_id'] == fingerprint(project)
            and run['web'] == ['research'] and run['stages'] == ['director', 'research', 'creative']
            and run['execute'] is False and run['allow_generation'] is False, 'Run inputs changed')
    log = audit(directory)
    request, result, visuals, review = [read(directory / name) for name in
                                        ('handoff.json', 'research.json', 'results.json', 'review.json')]
    require(run['visual_id'] == fingerprint(visuals) and review['director_mode'] == review['research_mode'] == 'fresh'
            and all(review[k] == value for k, value in receive(request, result).items())
            and run['started'] <= log['sessions'][0]['started'] and log['web_actions'] > 0,
            'Expected fresh verified sessions and the approved visual snapshot')
    order, data = workflow.assign_creative(request, result, visuals, project, script, 'live', directory=directory)
    require(not order['missing'], 'Missing footage checks. Stopped before Creative.')
    return order, data, log


def finish_creative(*, approved=False, directory=LIVE):
    """Consume the single Creative slot. A failed or incomplete submission is never relaunched."""
    from creative_lab import session
    require(approved is True, 'A fresh Creative session requires approval')
    directory = Path(directory).resolve()
    order, data, _ = creative_request(directory)
    path = directory / 'creative'
    path.mkdir(exist_ok=False)
    write(directory / 'creative-request.json', order)
    print('Starting Creative for', order['creative_id'], 'with review flags', order['unverified'], flush=True)
    session.launch(data, approved=True, model=session.PRIMARY, directory=path)
    return verify(directory)


def verify(directory=LIVE):
    """Validate the exact submissions and rebuild the review offline without any model client."""
    from creative_lab import session, live_plan
    directory = Path(directory).resolve()
    order, data, log = creative_request(directory)
    require(order == read(directory / 'creative-request.json'), 'Creative assignment changed')
    choices, receipt = session.replay(data, directory / 'creative')
    require(receipt['authentication'] == 'ChatGPT login' and receipt['provider'] == 'codex'
            and receipt['model'] == session.PRIMARY and receipt['started'] >= log['sessions'][1]['ended']
            and receipt['items'].keys() == {'agent_message'}, 'Unexpected Creative transport, tools or timing')
    board = live_plan.assemble(data, choices)
    response = dict(assignment_id=order['id'], storyboard_id=fingerprint(board), storyboard=board, fallback=None,
                    execute=False, passes=[dict(stage='creative', **{k:receipt[k] for k in
                            ('request_id','provider','model','prompt_id','response_id')})])
    review = workflow.receive_creative(order, data, response)
    checks = {
        'Creative received the exact new Director brief': data['payload']['brief'] == data['request']['brief'],
        'Creative received the fresh research for all beats':
            data['payload']['findings'] == [s['claim'] for s in data['result']['sections']],
        'Creative returned one bound decision for this request':
            choices['request_id'] == order['creative_id'] and board['decision_id'] == fingerprint(choices),
        'All open evidence flags returned': sorted(choices['review_flags']) == review['unverified'],
        'All cue decisions returned': review['checks']['cue_decisions'] == review['research']['cue_count'],
        'Original project intact': read(directory / 'run.json')['project_id'] == fingerprint(episode()[1]),
        'No production dispatch': review['execute'] is False and not review['shots_applied']
    }
    log['checks'].extend(dict(check=key, passed=value) for key, value in checks.items())
    require(all(checks.values()), 'Fresh handoff verification failed')
    log['sessions'].append(dict(stage='creative', **{k:receipt[k] for k in
                            ('started','seconds','provider','model','web','effort','usage')}))
    review.update(mode='live Codex CLI', provider_calls=len(log['sessions']), web_actions=log['web_actions'],
                  visual_source='saved verification snapshot', renders=0, checked_at=now())
    write(directory / 'storyboard.json', board)
    write(directory / 'final-review.json', review)
    write(directory / 'live-audit.json', log)
    return review


def run(*, approved=False, directory=LIVE):
    prepare_research(approved=approved, directory=directory)
    return finish_creative(approved=approved, directory=directory)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approve-three-codex-sessions', action='store_true')
    args = parser.parse_args()
    if args.approve_three_codex_sessions:
        print(run(approved=True))
    elif (LIVE / 'creative/session/summary.json').is_file():
        print(verify())
    else:
        print('No complete live run to verify. No sessions started.')

