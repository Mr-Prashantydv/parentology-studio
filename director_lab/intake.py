"""Offline first-step script intake only. No handoff, provider or account access."""
import json,re
from .cases import HOME,OUT,fingerprint
from .checks import SPEAKER

LINK=re.compile(r'https?://\S+',re.IGNORECASE)
LABEL=re.compile(r'^(?:\*{0,2})([A-Za-z][\w -]{0,28})(?:\*{0,2}):\s*')
NOTE=re.compile(r'^(?:\((?P<round>.+)\)|\[(?P<bracket>.+)\]|(?:directions?|production notes?|editor notes?):\s*(?P<direct>.+))$',re.I)
DIRECTION=re.compile(r'\b(?:script|speed|generate|reel|video|avatar|b-roll|hook|caption|voiceover|voice-over|cutaway|playback|edit)\b',re.I)
def intake(raw):
    groups,links,notes,questions=[],[],[],[]
    for k,raw_line in enumerate(raw.splitlines(),1):
        line=raw_line.strip()
        if not line:continue
        if LINK.fullmatch(line):
            links.append(line)
            continue
        note=NOTE.fullmatch(line)
        if note and (note['direct'] or DIRECTION.search(line)):
            notes.append(line)
            continue
        speaker=SPEAKER.match(line)
        if speaker:
            who='Vimal' if speaker[1].lower() in ('vimal','sir') else 'Navnidhi'
            groups.append(dict(speaker=who,text=line[speaker.end():],source=[k]))
        elif not groups or LABEL.match(line) or note:
            questions.append(f'Confirm speaker or direction on line {k}.')
            continue
        else:
            groups[-1]['text']+='\n'+line
            groups[-1]['source'].append(k)
        if LINK.search(line) or re.search(r'\s(?:Vimal|Navnidhi|Sir|Psychologist)\s*:',line,re.I):
            questions.append(f'Split the dialogue and metadata on line {k}.')
    if not groups or any(not t['text'].strip() for t in groups):questions.append('Missing spoken dialogue.')
    notes_text=' '.join(notes).lower()
    speeds={}
    for target,multiplier in re.findall(r'\b(hook|opening|body|rest|remainder|intro|all)\b[^,;.\n]{0,50}?\b(normal|[0-9]+(?:\.[0-9]+)?\s*[x×])',notes_text):
        val=1 if multiplier=='normal' else float(multiplier[:-1].strip())
        for region in (('hook','body') if target=='all' else ['hook' if target in ('intro','hook','opening') else 'body']):
            if val<.5 or val>2 or (region in speeds and speeds[region]!=val):
                questions.append('Clarify the speed for the '+region+'.')
            speeds[region]=val
    if len(re.findall(r'\d+(?:\.\d+)?\s*[x×]',notes_text))>len([v for v in speeds.values() if v!=1]) and not questions:
        questions.append('Confirm the requested playback speeds.')
    for i,t in enumerate(groups):
        t['speed']=speeds.get('body' if i else 'hook',1)
    return dict(mode='intake only',execute=False,script=fingerprint(raw),links=links,directions=notes,
                turns=groups,clarifications=questions,locked=True,next='clarify' if questions else 'research')

def run():
    raw=(HOME/'data/media/original-script.md').read_text(encoding='utf-8-sig')
    project=json.loads((HOME/'data/projects/shared.json').read_text(encoding='utf8'))
    plan=intake(raw)
    actual=plan['turns']
    expected=project['turns']
    assert len(actual)==len(expected)==2
    for a,b in zip(actual,expected):
        assert a['speaker']==b['speaker'] and a['text'].split()==b['text'].split() and a['speed']==b['speed']
        a['existingSeconds']=b['duration']
    assert plan['next']=='research' and not plan['execute']
    assert len(plan['links'])==1 and len(plan['directions'])==1
    tests=[
      ('Real episode preserved',plan['next']=='research'),
      ('No reference URL in speech',not any(LINK.search(t['text']) for t in actual)),
      ('No direction in speech',all('generate reel' not in t['text'] for t in actual)),
      ('Repeated speakers',len(intake('Vimal: One\nPsychologist: Two\nSir: Three')['turns'])==3),
      ('Unassigned host',intake('What is your question?')['next']=='clarify'),
      ('Unknown host',intake('Sir: Hello\nGuest: Hello')['next']=='clarify'),
      ('Conflicting pacing',intake('Sir: Hello\n(hook normal speed, hook 1.5x speed)')['next']=='clarify'),
      ('Empty turn',intake('Sir:\nPsychologist: Hello')['next']=='clarify'),
      ('Inline URL',intake('Sir: Read https://example.org')['next']=='clarify'),
      ('Inline speaker',intake('Sir: A Navnidhi: B')['next']=='clarify'),
      ('Hindi dialogue',intake('Vimal: क्या हुआ?\nNavnidhi: सब ठीक है।')['turns'][1]['text']=='सब ठीक है।'),
      ('Ambiguous aside',intake('Vimal: Okay\n(I know)')['next']=='clarify')]
    plan['checks']=dict(tests)
    assert all(plan['checks'].values()),[k for k,v in tests if not v]
    (OUT/'intake.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf8')
    print('Director input checks',len(tests),'passed')
    print([(t['speaker'],len(t['text'].split()),t['speed']) for t in actual])
    return plan
if __name__=='__main__':run()

