"""Revise only Creative on the checked Shared Parenting run. Never resubmit on failure."""
from copy import deepcopy
from . import connected, live_plan, session
from .episode import FPS, fingerprint, require
from .planner import boundary
from director_lab.connected import HOME, read, write
from director_lab.live_workflow import LIVE, creative_request
from director_lab.workflow import receive_creative

DEST = HOME / 'data/creative-visual-revision'


def stats(board):
    cuts = [s for b in board['beats'] for s in b['shots'] if s['kind'] == 'cutaway']
    return dict(assets=[s['asset'] for s in cuts], broll_frames=sum(s['stop']-s['start'] for s in cuts),
                motion=[c['key'] for c in board.get('motion', {}).get('cues', [])])


def prepare():
    original_order, original, _ = creative_request(LIVE)
    require(original_order == read(LIVE / 'creative-request.json'), 'Prior handoff changed')
    choices, _ = session.replay(original, LIVE / 'creative')
    baseline = live_plan.assemble(original, choices)
    require(fingerprint(baseline) == read(LIVE / 'final-review.json')['storyboard_id']
            and baseline == read(LIVE / 'storyboard.json'), 'Previous edit changed')
    payload = deepcopy(original['payload'])
    payload.update(previous_edit=stats(baseline), previous_id=fingerprint(baseline))
    # The existing two-second portrait archive fits the 58-frame transition on gender roles.
    bridge = original['assets']['clip:v27']
    beat = original['beats'][5]
    require(bridge['cue'] == 'affection' and bridge['title'] == 'Father and son'
            and bridge['preview'].startswith('../media/') and
            (LIVE / bridge['preview']).is_file() and not beat['host_only'] and not beat['sensitive']
            and (beat['first_word'], beat['last_word']) == (119, 126)
            and beat['stop']-beat['start'] <= bridge['seconds'] * FPS, 'Unavailable archive bridge')
    hint = next(a for a in payload['available_clips'] if a['id']==bridge['id'])
    hint.update(original_beat=hint['beat'], original_cue=hint['cue'], beat=6,
                description='Archive review. A father has his arm around his smiling son. Use only as an illustration.')
    payload['insert_windows'].append(dict(beat=6, first_word=119, last_word=126, cue='affection', assets=[bridge['id']]))
    payload['insert_windows'].sort(key=lambda x:x['first_word'])
    payload['accent_windows'].append(dict(key='clock_return', beat=4, start=boundary(original,92),
        stop=boundary(original,96), focus_words=[93,94], variants={
            'arc':'A sliver of the clock rim trails back onto the presenter and pauses before completing the circle.',
            'tick':'A single line left by the second hand curls into an open question and fades away.'}))
    payload['accent_windows'].sort(key=lambda x:x['start'])
    payload['request_id'] = fingerprint(payload)[:20]
    data = dict(original, payload=payload, stage='visual_revision')
    return connected.assignment(data, 'live'), data, baseline


def review(order, data, baseline, answer, receipt):
    require(receipt['provider']=='codex' and receipt['model']==session.PRIMARY and not receipt['web']
            and receipt['authentication']=='ChatGPT login' and set(receipt['items'])=={'agent_message'},
            'Unexpected provider or tool use')
    board = live_plan.assemble(data, answer)
    result = receive_creative(order, data, dict(assignment_id=order['id'], storyboard_id=fingerprint(board),
        storyboard=board, passes=[dict(stage='creative', provider=receipt['provider'], request_id=receipt['request_id'])],
        fallback=None, execute=False))
    before, after = stats(baseline), stats(board)
    require(board['recordings']==baseline['recordings'] and board['review_flags']==baseline['review_flags']
            and all(a['dialogue']==b['dialogue'] for a,b in zip(board['beats'],baseline['beats'])),
            'Changed dialogue, presenter or research')
    require(len(after['assets'])>len(before['assets']) and after['broll_frames']>before['broll_frames']
            and len(after['motion'])>len(before['motion']), 'No increase in visual coverage')
    result.update(before=before, after=after, baseline_id=fingerprint(baseline), model=receipt['model'],
                  provider_calls=1, web_actions=0, renders=0, session_seconds=receipt['seconds'],
                  usage=receipt['usage'], mode='Creative revision with saved Director and Research')
    return board, result


def run(*, approved=False, directory=DEST):
    order, data, baseline = prepare()
    if approved is True:
        directory.mkdir(parents=True, exist_ok=False)
        write(directory / 'creative-request.json', order)
        session.launch(data, approved=True, model=session.PRIMARY, directory=directory)
    require(order == read(directory / 'creative-request.json'), 'Changed Creative assignment')
    answer, receipt = session.replay(data, directory)
    board, result = review(order, data, baseline, answer, receipt)
    write(directory / 'storyboard.json', board)
    write(directory / 'review.json', result)
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approve-one-creative-session', action='store_true')
    args = parser.parse_args()
    if args.approve_one_creative_session or (DEST / 'session/summary.json').exists():
        print(run(approved=args.approve_one_creative_session)['checks'])
    else:
        print('No saved revision to check. No session started.')

