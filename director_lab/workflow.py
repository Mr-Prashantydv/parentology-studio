"""Director → Research → Director → Creative → Director. Stop at editorial review."""
from copy import deepcopy
from datetime import datetime, timezone

from creative_lab import connected as creative
from creative_lab.episode import SOURCE, FPS, checked_episode, creative_input
from creative_lab.planner import validate_plan
from research_lab.handoff import require, research, saved_brief

from .cases import HOME, fingerprint, inputs
from .connected import load, prepare, read, receive, write
from .model_bridge import replay_pair

OUT = HOME / 'data/three-agent-review'


def assign_creative(request, result, visuals, project, script, mode='local', *, directory=SOURCE):
    review = receive(request, result)
    review.update(result_id=fingerprint(result), visual_id=fingerprint(visuals))
    data = creative_input(checked_episode(request, result, visuals, review, project, script, directory))
    if mode == 'live':
        from creative_lab.live_plan import prepare
        data = prepare(data)
    # Open questions authorize planning only. Preserve them through Creative's return.
    return creative.assignment(data, mode), data


def check_tracks(data, board):
    """Verify the returned edit against the Director's copy of the source data."""
    panels = board['beats']
    stats = validate_plan(data, panels)
    used = []
    track = board.get('motion', {}).get('cues', [])
    assets = {a['id']: a for a in data['visuals']['items'] if 'check' in a}
    for beat, panel in zip(data['beats'], panels):
        require(all(panel[k] == v for k, v in beat.items() if k != 'cues'),
                'Creative changed the dialogue, timing or evidence')
        require([{k: q[k] for k in ('key', 'at', 'label')} for q in panel['cues']] == beat['cues'],
                'Creative missed or moved a research cue')
        for caption in panel['captions']:
            words = data['words'][caption['first_word'] - 1:caption['last_word']]
            require(caption['text'].split() == [w['word'] for w in words] and
                    beat['start'] <= caption['start'] < caption['stop'] <= beat['stop'],
                    'Caption text or beat does not match the recording')
        selected = set()
        for shot in panel['shots']:
            key = shot['asset']
            require(shot['beat'] == beat['beat'] and shot['kind'] in ('presenter', 'graphic', 'cutaway'),
                    'Invalid shot or beat')
            if shot['kind'] == 'presenter':
                require(key == beat['host'], 'Presenter recording changed')
                continue
            require(not beat['host_only'] and shot['fallback'] == beat['host'], 'Missing presenter fallback')
            if shot['kind'] == 'graphic':
                require(key is None, 'Unexpected graphic asset')
                continue
            asset = data['assets'].get(key)
            require(asset and board['assets'].get(key) == asset and not beat['sensitive'],
                    'Unverified, altered or misplaced stock footage')
            check = assets[key.split(':')[1]]['check']
            require(check['played'] and check['width'] * 16 == check['height'] * 9 and
                    shot['rights'] == asset['acquisition'] and
                    0 <= shot['source_in'] < shot['source_out'] <= asset['seconds'] * FPS and
                    shot['source_out'] - shot['source_in'] == shot['stop'] - shot['start'],
                    'Invalid vertical clip, rights status or interval')
            used.append(key)
            selected.add(key)
        for cue in panel['cues']:
            refs = ([cue['selected']] if cue['selected'] else []) + cue.get('additional', [])
            require(cue['reason'].strip() and set(refs) <= selected, 'Invalid cue decision')
    require(len(set(used)) == len(used) and sorted(used) == sorted(board['assets']) == board['pending_assets'],
            'Stock reused, omitted or removed from rights review')
    anchors = {w['at']: w['id'] for w in data['words']}
    marked = {s['motion_key']: (s, p['speaker']) for p in panels for s in p['shots'] if 'motion_key' in s}
    require(list(marked) == [c['key'] for c in track], 'Lost or reordered motion graphics')
    end = 0
    for cue in track:
        shot, speaker = marked[cue['key']]
        require(end <= cue['start'] and shot['start'] <= cue['start'] < cue['focus'] < cue['stop'] <= shot['stop']
                and anchors.get(cue['focus']) == cue['focus_word'] and speaker == cue['speaker'],
                'Motion cue is off its shot, speaker or word')
        end = cue['stop']
    stats.update(beats=len(panels), available=len(data['assets']), cue_decisions=data['review']['cue_count'],
                 review_flags=len(board['review_flags']), seconds=data['total'] / FPS)
    if track:
        require(board['motion']['stop'] == data['total'], 'Incorrect graphics duration')
        stats.update(motion_cues=len(track), motion_stop=data['total'])
    require(board['checks'] == stats, 'Creative totals do not match the timeline')
    return stats


def receive_creative(order, data, response):
    board = response['storyboard']
    require(order == creative.assignment(data, order.get('mode')) and response['assignment_id'] == order['id']
            and response['storyboard_id'] == fingerprint(board) and response['execute'] is False
            and board['execute'] is False and board['director_request_id'] == order['director_id']
            and board['research_id'] == order['research_id'] and board['visual_id'] == order['visual_id'],
            'Unexpected or executable Creative return')
    passes = response['passes']
    if response['fallback']:
        require(order['mode'] != 'live' and not passes and board['mode'] == 'hosts' and not board['assets']
                and board['request_id'] == order['creative_id'], 'Invalid presenter fallback')
    elif order['mode'] == 'local':
        require(not passes and board['mode'] == 'local' and board['request_id'] == order['creative_id'],
                'Unbound local Creative plan')
    elif order['mode'] == 'live':
        require(len(passes) == 1 and passes[0]['stage'] == 'creative' and passes[0]['provider'] == 'codex'
                and passes[0]['request_id'] == board['request_id'] == order['creative_id']
                and board['mode'] == 'codex' and not response['fallback'], 'Unbound live Creative plan')
    else:
        require([p['stage'] for p in passes] == ['storyboard', 'pacing', 'opening']
                and passes[0]['request_id'] == order['creative_id']
                and passes[-1]['request_id'] == board['request_id'], 'Unbound Creative passes')
    expected = [dict(beat=b['beat'], message=b['caution'], sources=b['sources'])
                for b in data['beats'] if b['sensitive']]
    require(board['review_flags'] == expected and [e['beat'] for e in expected] == order['unverified'],
            'Creative dropped an editorial flag')
    require(board['recordings'] == [{k: h[k] for k in ('id', 'speaker', 'speed', 'start', 'stop')}
                                    for h in data['hosts'].values()], 'Delivery changed')
    stats = check_tracks(data, board)
    return dict(status='editorial review', project=data['project']['id'],
                route=['director', 'research', 'director', 'creative', 'director'],
                assignment_id=order['id'], storyboard_id=response['storyboard_id'],
                research=data['review'], sources=len(data['result']['sources']),
                reference_images=len(data['result']['references']), checks=stats,
                unverified=order['unverified'], pending_rights=board['pending_assets'],
                fallback=response['fallback'], execute=False, allow_generation=False, shots_applied=0)


def connect(script, project, case, brief, *, director, reader, visual_run, creative_mode='local'):
    """Use explicit transports. Never let a missing visual adapter start a new search."""
    require(callable(visual_run) and creative_mode in ('local', 'replay'), 'Expected a visual source and local planner')
    request = prepare(script, project, case, brief, director=director)
    result, visuals = research(request, None, reader=reader, visual_run=visual_run)
    order, data = assign_creative(request, result, visuals, project, script, creative_mode)
    response = creative.respond(deepcopy(order), deepcopy(data))
    review = receive_creative(order, data, response)
    return dict(handoff=request, research=result, creative_request=order,
                creative_passes=response['passes'], storyboard=response['storyboard'], review=review)


def run():
    """Replay the saved Shared Parenting model responses and visual verification snapshot."""
    director, reader = replay_pair(SOURCE)
    result = connect(load(HOME / 'data/media/original-script.md'), read(HOME / 'data/projects/shared.json'),
                     inputs()[0], saved_brief(), director=director, reader=reader,
                     visual_run=lambda *_: read(SOURCE / 'results.json'), creative_mode='replay')
    result['review'].update(mode='saved responses', provider_calls=0, new_searches=0, renders=0,
                            checked_at=datetime.now(timezone.utc).isoformat())
    return result


def publish():
    from .workflow_report import preview_for, render
    result = run()
    result['review']['matched_preview'] = preview_for(result['review'])
    OUT.mkdir(parents=True, exist_ok=True)
    for name, obj in result.items():
        write(OUT / (name.replace('_', '-') + '.json'), obj)
    render(OUT, result)
    return result['review']


if __name__ == '__main__':
    print(publish())
