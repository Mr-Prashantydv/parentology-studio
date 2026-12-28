"""A local handoff review. Reuse the existing movie only for a matching edit."""
from html import escape
from pathlib import Path
from string import Template

from creative_lab import full
from .connected import read


def preview_for(review, directory=full.DEST):
    if review['fallback']:
        return None
    movie = directory / 'Shared-Parenting-full-preview.mp4'
    try:
        audit, video, player = [read(directory / name) for name in
                                ('audit.json', 'preview-test.json', 'playback-test.json')]
        valid = (review['storyboard_id'] == audit['storyboard_id'] == video['storyboard'] == player['storyboard']
                 and int(video['video']['nb_frames']) == review['checks']['frames']
                 and video['opening_identical'] and not player['gaps'] and not player['stalls']
                 and movie.is_file() and movie.stat().st_size > 0)
    except (OSError, KeyError, TypeError, ValueError):
        return None
    return '../' + directory.name + '/' + movie.name if valid else None


def clock(frame, fps):
    mins, seconds = divmod(frame / fps, 60)
    return f'{int(mins)}:{seconds:04.1f}'


def render(directory, result):
    review, board = result['review'], result['storyboard']
    checks, research = review['checks'], review['research']
    fps, movie = checks['fps'], review['matched_preview']
    def row(beat):
        number, start = beat['beat'], beat['start']
        still = ''
        if movie:
            frame = [62, 284, 584, 732, 831, 996, 1242, 1443][number - 1]
            file = ('v3/frames/test-' if frame < 480 else 'v4/frames/frame-') + str(frame)
            still = f'<img alt="" src="../creative-storyboard-{file}.jpg">'
        flag = ' <em>Review</em>' if beat['sensitive'] else ''
        count = len(beat['shots'])
        label = 'shot' if count == 1 else 'shots'
        disabled = '' if movie else ' disabled'
        return (f'<button class="scene" data-time="{start / fps:.6f}"{disabled}>'
                f'<time>{clock(start, fps)}</time>{still}<span>{escape(beat["title"])}{flag}</span>'
                f'<small>{count} {label}</small></button>')

    def note(warning):
        number = warning['beat']
        beat = board['beats'][number - 1]
        sources = ', '.join(warning['sources'])
        return (f'<article><a href="../director-research-live/index.html#line-{number}">'
                f'{clock(beat["start"], fps)} · {escape(sources)} ↗</a>'
                f'<p>{escape(warning["message"])}</p></article>')

    player = '<div class="empty">No matching preview. Read the storyboard below.</div>'
    if movie:
        player = (f'<video controls playsinline preload="metadata" aria-label="Existing Shared Parenting preview" '
                  f'poster="../creative-storyboard-v3/frames/test-62.jpg" src="{escape(movie)}"></video>'
                  '<p class="legend">Existing preview · storyboard matched</p>')
    cast = ' &amp; '.join(escape(h['speaker']) for h in board['recordings'])
    fallback = f'<p>{escape(review["fallback"])}. Presenters only.</p>' if review['fallback'] else ''
    template = Template(Path(__file__).with_name('workflow_review.html').read_text(encoding='utf8'))
    page = template.substitute(
        player=player, cast=cast, duration=checks['seconds'], words=checks['word_count'],
        covered=research['covered'], cues=research['cue_count'], sources=review['sources'],
        available=checks['available'], shots=checks['shot_count'], cuts=checks['types'].get('cutaway', 0),
        motion=checks.get('motion_cues', 0), captions=checks['caption_count'], beats=checks['beats'],
        flags=len(board['review_flags']), rights=len(review['pending_rights']), fallback=fallback,
        scenes=''.join(map(row, board['beats'])), notes=''.join(map(note, board['review_flags'])))
    (directory / 'index.html').write_text(page, encoding='utf8')

