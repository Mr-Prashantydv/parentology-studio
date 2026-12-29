"""Local, deterministic intake for the studio composer. No provider calls."""
import re
from director_lab.script import DIRECTION, LINK, NOTE, intake
from media import check, uid
from research_lab.beats import find_beats

HOSTS = ('Vimal', 'Navnidhi')
ALIASES = {
    'Vimal': ('Vimal', 'VML', 'Sir', 'Vimal Sir', 'विमल', 'विमल सर', 'सर'),
    'Navnidhi': ('Navnidhi', 'Navniddhi', 'Navnidi', 'Navnidhi ma’am', "Navnidhi ma'am",
                 'Navneet', 'Navneeti', 'Navneedi', 'Navniti', 'Navneeta', 'Psychologist',
                 'नवनिधि', 'नवनिधी', 'नवनीत', 'नवनीति', 'नवनीती', 'मनोवैज्ञानिक'),
}
NAMES = {alias.casefold(): host for host, aliases in ALIASES.items() for alias in aliases}
NAME = '|'.join(re.escape(alias) for alias in sorted(NAMES, key=len, reverse=True))
# Accept speaker labels in captions, transcripts and Markdown without stripping
# punctuation, emphasis or numbers from the dialogue itself.
LABEL = re.compile(
    rf'^(?P<em>\*{{1,2}}|_{{1,2}})?(?P<open>[\[(])?'
    rf'(?:Dr\.?\s+)?(?P<name>{NAME})(?P<close>[\])])?\s*'
    r'(?P<before>(?(em)(?P=em)))?\s*(?P<sep>[:：–—-])?\s*', re.I)
PREFIX = re.compile(r'^(?:(?:[>#]{1,6}|[-*•]|\d{1,3}[.)])\s+)+')
TIME = r'(?:(?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?)'
STAMP = re.compile(rf'^[\[(]?{TIME}(?:\s*(?:-->|[-–—])\s*{TIME})?[\])]?(?=\s|$)\s*')
UNKNOWN = re.compile(r'^[_*\[(]*(?:[^\W\d_]|[\u0900-\u097f])[\w\u0900-\u097f .-]{0,27}[_*\])]*\s*[:：]')
INLINE = re.compile(rf'\s[_*]*(?:{NAME})[_*]*\s*[:：]', re.I)


def _label(line):
    match = LABEL.match(line)
    if not match:
        return None
    wrapped = (match['open'], match['close']) in (('[', ']'), ('(', ')'))
    if not wrapped and not match['sep'] and not (match['em'] and match['before'] and not line[match.end():]):
        return None
    tail = line[match.end():]
    if match['em'] and not match['before']:
        tail = tail.removeprefix(match['em']).lstrip()
    return NAMES[match['name'].casefold()], tail


def _normalise(script, host):
    lines = []
    started = False
    raw = script.lstrip('\ufeff').splitlines()
    for index, original in enumerate(raw):
        line = original.strip()
        if not line or line in ('WEBVTT', '~~~') or line.startswith('```'):
            continue
        # Ignore a subtitle cue number only when it introduces a timed block.
        if (line.isdigit() and index+1 < len(raw) and '-->' in raw[index+1]
                and STAMP.fullmatch(raw[index+1].strip())):
            continue
        candidate = PREFIX.sub('', line)
        stamp = STAMP.match(candidate)
        if stamp:
            rest = candidate[stamp.end():]
            if not rest:
                continue
            # Don't eat a spoken time such as "7:30 works for me."
            if _label(rest) or stamp[0].startswith(('[', '(')):
                line = candidate = rest
        note = NOTE.fullmatch(candidate)
        if LINK.fullmatch(candidate) or (note and (note['direct'] or DIRECTION.search(candidate))):
            lines.append(candidate)
            continue
        tagged = _label(candidate)
        if tagged:
            who, text = tagged
            lines.append(who + ': ' + text)
        else:
            check(not UNKNOWN.match(candidate),
                  f'Use Vimal or Navnidhi as the speaker on line {index+1}.')
            check(started or host in HOSTS,
                  'Choose Vimal or Navnidhi for an unlabelled script, or label each speaker.')
            text = line
            lines.append(line if started else host + ': ' + line)
        check(not INLINE.search(text), f'Put each speaker on a separate line near line {index+1}.')
        started = True
    return '\n'.join(lines)


def plan(script, host='Both'):
    """Validate once for preview and production. User labels override a solo fallback."""
    from signature import pace
    check(isinstance(script, str) and 0 < len(script.strip()) <= 40_000,
          'Paste a script of up to 40,000 characters.')
    check(host in (*HOSTS, 'Both', 'auto'), 'Choose a presenter.')
    result = intake(_normalise(script, host))
    check(not result['clarifications'], ' '.join(result['clarifications'][:3]))
    check(len(result['turns']) <= 120, 'Use up to 120 speaker turns.')
    for turn in result['turns']:
        turn['text'] = turn['text'].strip()
        check(len(turn['text']) < 4000, 'Split long turns into sections of fewer than 4,000 characters.')
    pace(result['turns'], result['directions'], default=1.3)
    return result


def _duration(text):
    return max(1.6, len(text.split())/2.65)


def parse_script(script, host='Both'):
    return [dict(id=uid(), speaker=t['speaker'], text=t['text'], cuts=[], zoom=1,
                 speed=t['speed'], duration=_duration(t['text'])) for t in plan(script, host)['turns']]


def hooks(turns, suggestions=None):
    """Offer complete, verbatim beats. A model cannot invent a quote or change its speaker."""
    candidates = {}
    for number, turn in enumerate(turns, 1):
        for line in turn['text'].splitlines():
            for fragment in re.split(r'(?<=[.!?।？！])\s+', line):
                text = fragment.strip()
                if not 3 <= len(text) <= 78 or not any(c.isalpha() for c in text):
                    continue
                # A quote can run across adjacent sentences. Keep only complete
                # text inside it instead of turning an attribution into a hook.
                for opening, closing in (('‘', '’'), ('“', '”'), ('"', '"')):
                    if opening in text and (closing not in text or (opening == closing and text.count(opening) % 2)):
                        text = text.split(opening, 1)[-1].strip() if not text.endswith(closing) else text[:-1].strip()
                    if text.endswith(closing) and opening not in text:
                        text = text[:-1].strip()
                if text.endswith((',', ':', '-', '—', '…', '...')):
                    continue
                words = len(text.split())
                if len(text) < 3 or words > 12 or (words < 2 and not ('?' in text or '？' in text)):
                    continue
                key = ' '.join(text.casefold().split())
                if key in candidates:
                    continue
                weight = 5 * ('?' in text or '？' in text) + 2 * (number == 1)
                weight += int(3 <= words <= 11)
                candidates[key] = (weight, dict(text=text, turn=number, speaker=turn['speaker']))
    picks = []
    for hint in suggestions if isinstance(suggestions, list) else []:
        if not isinstance(hint, dict) or type(hint.get('turn')) is not int:
            continue
        text = hint.get('text')
        if not isinstance(text, str):
            continue
        entry = candidates.get(' '.join(text.casefold().split()))
        if entry and entry[1]['turn'] == hint['turn'] and entry[1] not in picks:
            picks.append(entry[1])
        if len(picks) == 3:
            return picks
    for _, suggestion in sorted(candidates.values(), key=lambda pair: -pair[0]):
        if suggestion not in picks:
            picks.append(suggestion)
        if len(picks) == 3:
            break
    return picks


NEWS = re.compile(r'\b(?:news|reported|report|reports|study|research|survey|law|policy|court|ban|banned|'
                  r'ruling|headlines|khabar|sarkar|latest)\b|समाचार|शोध|अध्ययन|सरकार|रिपोर्ट|खबर|कानून', re.I)


def queries(turns):
    """Proposed searches only. No lookups, article URLs or assertions about image rights."""
    suggestions = []
    for turn in turns:
        body = turn['text']
        if NEWS.search(body):
            terms = ' '.join(re.findall(r'[\w\u0900-\u097f]+', body)[:14])
            suggestions.append(terms + ' original source news report')
            break
    for turn in turns:
        for beat in find_beats(turn['text'], {}, []):
            query = beat['query']
            if query and query not in suggestions:
                suggestions.append(query)
            if len(suggestions) >= 5:
                return suggestions
    return suggestions


def brief(script, host='Both'):
    parsed = plan(script, host)
    turns = parsed['turns']
    counts = {name: sum(t['speaker'] == name for t in turns) for name in HOSTS}
    return dict(turns=[dict(speaker=t['speaker'], text=t['text']) for t in turns],
                counts=counts, speakers=list(dict.fromkeys(t['speaker'] for t in turns)),
                turnCount=len(turns), wordCount=sum(len(t['text'].split()) for t in turns),
                seconds=round(sum(_duration(t['text'])/t['speed'] for t in turns)),
                hooks=hooks(turns), queries=queries(turns), directions=parsed['directions'])
