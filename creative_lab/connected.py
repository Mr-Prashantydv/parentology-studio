"""Creative's review-only interface. Inputs come from Director, never a prior storyboard."""
from . import full, motion, pacing, session
from .episode import OUT, fingerprint, require
from .offline import draft
from .run import initial_plan


def assignment(data, mode='local'):
    """Bind the text request to the exact Director review, timing and shortlist."""
    require(mode in ('local', 'replay', 'live'), 'Invalid Creative planning mode')
    review = data['review']
    payload = dict(route='creative', task='storyboard', mode=mode, allow_generation=False, execute=False,
                   director_id=data['request']['id'], research_id=review['result_id'],
                   visual_id=review['visual_id'], review_id=fingerprint(review),
                   script_id=data['request']['script'], creative_id=data['payload']['request_id'],
                   priority=review['priority'], unverified=review['unverified'],
                   missing=review['missing'], cue_count=review['cue_count'])
    return dict(id=fingerprint(payload), **payload)


def replay_edit(data):
    """Rebuild each pass from its own decisions and the preceding in-memory plan."""
    choices, first = session.replay(data, OUT)
    board = initial_plan(data, choices, first['provider'])
    pacing_data = pacing.pacing_input(data, choices, board)
    timing, second = session.replay(pacing_data, pacing.DEST)
    paced = pacing.assemble(pacing_data, timing)
    motion_data = motion.motion_input(pacing_data, paced)
    graphics, third = session.replay(motion_data, motion.DEST)
    opening = motion.assemble(motion_data, graphics, third['provider'])
    passes = [dict(stage=stage, **{key: receipt[key] for key in
                                  ('request_id', 'provider', 'model', 'prompt_id', 'response_id')})
              for stage, receipt in zip(('storyboard', 'pacing', 'opening'), (first, second, third))]
    return full.continuation(motion_data, opening), passes


def respond(order, data):
    require(order.get('mode') in ('local', 'replay'), 'Live sessions require a separate approval')
    require(order == assignment(data, order.get('mode')) and order['execute'] is False and
            order['allow_generation'] is False, 'Invalid Creative assignment')
    fallback = None
    if data['review']['missing']:
        fallback = 'Incomplete visual coverage'
    elif order['mode'] == 'local':
        board, passes = initial_plan(data, draft(data), 'local'), []
    else:
        try:
            board, passes = replay_edit(data)
        except FileNotFoundError:
            # Only missing saved inputs can degrade to a local plan. Propagate integrity errors.
            fallback = 'Missing Creative session files'
    if fallback:
        board = initial_plan(data, draft(data, hosts_only=True), 'hosts')
        passes = []
    return dict(assignment_id=order['id'], storyboard_id=fingerprint(board), storyboard=board,
                passes=passes, fallback=fallback, execute=False)

