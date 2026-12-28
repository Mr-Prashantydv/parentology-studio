"""Combine the existing storyboard, pacing and motion choices in one Creative request."""
from copy import deepcopy
from . import session, full, motion, pacing
from .episode import fingerprint, require
from .planner import boundary, check_structure, span, validate_plan
from .run import initial_plan

ACCENT = session.obj(key=session.TEXT, variant=session.TEXT, focus_word=session.NUMBER,
                     view=pacing.one_of(pacing.VIEWS), title=session.TEXT, reason=session.TEXT)
SCHEMA = session.obj(**session.SCHEMA['properties'], accents=session.many(ACCENT))
# Editorial possibilities on the original word clock. The agent selects the inserts.
INTERVALS = [(3, 62, 66, 'care'), (3, 67, 73, 'care'), (3, 74, 79, 'care'),
             (4, 86, 91, 'time'), (7, 131, 133, 'school'), (7, 134, 136, 'study'),
             (7, 142, 150, 'play'), (7, 151, 158, 'affection')]


def prepare(data):
    require(data['total'] == 1524 and len(data['words']) == 175 and len(data['beats']) == 8,
            'Shared Parenting phrase boundaries changed')
    payload = deepcopy(data['payload'])
    payload.update(priority=data['review']['priority'],
                   cue_keys=[q['key'] for beat in data['beats'] for q in beat['cues']],
                   visual_references=[{k: item[k] for k in ('id','title','depiction','basis')}
                                      for item in data['result']['references']],
                   research_shots=[s['shot'] for s in data['result']['sections']],
                   findings=[s['claim'] for s in data['result']['sections']],
                   sources=[{k: s[k] for k in ('id', 'title', 'year', 'limit')} for s in data['result']['sources']])
    # Include only the alternate uses previously reviewed by the editor. Keep the source tags.
    for a in payload['available_clips']:
        if a['id'] in full.EXTRA:
            original, beat, cue, description = full.EXTRA[a['id']]
        elif a['id'] in pacing.ROUTINES:
            original, description = pacing.ROUTINES[a['id']]
            beat, cue = 3, 'care'
        else:
            continue
        require(original == a['cue'], 'Original source classification changed')
        a.update(original_cue=original, original_beat=a['beat'], beat=beat, cue=cue, description=description)
    windows = []
    for beat, first, last, cue in INTERVALS:
        b = data['beats'][beat - 1]
        if b['host_only'] or b['sensitive']:
            continue
        assets = [a['id'] for a in payload['available_clips'] if a['beat'] == beat and a['cue'] == cue]
        if assets:
            windows.append(dict(beat=beat, first_word=first, last_word=last, cue=cue, assets=assets))
    accents = [dict(key=key, start=boundary(data, first), stop=boundary(data, end), focus_words=focus,
                    variants=variants) for key, first, end, focus, variants in motion.SCORE]
    words = {w['at']: w['id'] for w in data['words']}
    for key, start, stop, focus, _, title, suggestion in full.MOTIFS:
        accents.append(dict(key=key, start=start, stop=stop, focus_words=[words[focus]], variants={key:suggestion}))
    for cue in accents:
        cue['beat'] = next(b['beat'] for b in data['beats'] if b['start'] <= cue['start'] < cue['stop'] <= b['stop'])
    payload.update(insert_windows=windows, accent_windows=accents)
    payload['request_id'] = fingerprint(payload)[:20]
    return dict(data, stage='connected', schema=SCHEMA, payload=payload)


def assemble(data, answer):
    check_structure(answer, SCHEMA)
    payload = data['payload']
    windows = {(w['beat'], w['first_word'], w['last_word']): w for w in payload['insert_windows']}
    choices = deepcopy(answer)
    accents = choices.pop('accents')
    assets = deepcopy(data['assets'])
    for beat in choices['beats']:
        for insert in beat['inserts']:
            slot = windows.get((beat['beat'], insert['first_word'], insert['last_word']))
            key = insert['asset']
            require(slot and insert['kind'] == 'cutaway' and key in slot['assets'], 'Unapproved cutaway or timing')
            assets[key].update(beat=slot['beat'], cue=slot['cue'])
    board = initial_plan(dict(data, assets=assets), choices, 'codex')
    board['assets'] = {key: data['assets'][key] for key in board['pending_assets']}
    require([a['key'] for a in accents] == [w['key'] for w in payload['accent_windows']],
            'Missing or reordered motion choice')
    track = []
    for b in board['beats']:
        for s in b['shots']:
            if s['kind'] == 'cutaway':
                source = board['assets'][s['asset']]
                s.update(original_beat=source['beat'], original_cue=source['cue'], usage_cue=assets[s['asset']]['cue'])
        for q in b['cues']:
            extra = [s['asset'] for s in b['shots'] if s.get('usage_cue') == q['key'] and s['asset'] != q['selected']]
            if extra:
                q['additional'] = extra
    for window, decision in zip(payload['accent_windows'], accents):
        variant = decision['variant']
        require((variant in window['variants'] or variant == 'none') and decision['focus_word'] in window['focus_words']
                and decision['title'].strip() and decision['reason'].strip(), 'Invalid motion option')
        beat = board['beats'][window['beat']-1]
        shots = beat['shots']
        start, stop = window['start'], window['stop']
        shot = next((s for s in shots if s['start'] <= start < stop <= s['stop']), None)
        require(shot and (shot['kind'] == 'presenter' or window['key'] == 'crayon'), 'Motion crosses a shot')
        if shot['kind'] == 'presenter' and start > shot['start']:
            # The new framing starts at the exact spoken phrase, never between words.
            first = next(w['id'] for w in data['words'] if w['at'] == start)
            right = dict(shot, **span(data, beat, first, shot['last_word']))
            right.pop('motion_key', None)
            shot.update(span(data, beat, shot['first_word'], first - 1))
            shots.insert(shots.index(shot)+1, right)
            shot = right
        shot['view'] = decision['view'] if shot['kind'] == 'presenter' else 'natural'
        if variant != 'none':
            shot['motion_key'] = decision['key']
            focus = boundary(data, decision['focus_word'])
            track.append(dict(**decision, start=start, stop=stop, focus=focus, speaker=beat['speaker'],
                              description=window['variants'][variant]))
    board.update(decision_id=fingerprint(answer), framing=accents)
    board['checks'].update(validate_plan(data, board['beats']))
    if track:
        board.update(motion=dict(stop=data['total'], cues=track))
        board['checks'].update(motion_cues=len(track), motion_stop=data['total'])
    return board

