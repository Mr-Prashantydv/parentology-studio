"""Build a local-only opening comparison without modifying the speaker timeline."""
from copy import deepcopy
import re

from media import check, uid

FRAMES = 33
SECONDS = FRAMES / 30
CHILD = re.compile(r'\b(?:child(?:ren)?|kids?|boys?|girls?|toddlers?|son|daughter|baby|infant|bacha|bachcha)\b', re.I)


def alternate(project):
    """Prepend the previous moment of the same shot. The original stays editable."""
    other = deepcopy(project)
    turn = other['turns'][0]
    check(turn['duration'] / turn['speed'] > SECONDS and turn.get('cuts'),
          'This opening needs a child clip in the first line. Add matching local footage first.')
    shot = turn['cuts'][0]
    check(shot.get('kind') == 'video' and shot.get('file')
          and CHILD.search(str(shot.get('title',''))+' '+str(shot.get('tags',''))),
          'The first cutaway does not identify a child. Choose an episode with a child in the opening.')
    check(round(30 * shot['at'] / turn['speed']) == FRAMES,
          'This episode needs a different opening length. The two exports would not match.')
    lead = SECONDS * shot.get('rate',1)
    check(shot.get('inPoint',0) >= lead - .00001, 'The child clip has too little footage before the cut.')
    shot.update(inPoint=max(0,shot['inPoint'] - lead), duration=shot['duration'] + shot['at'], at=0)
    return other


def paired_exports(project, render, update):
    other = alternate(project)
    a, b, pair = uid(), uid(), uid()
    first = render(dict(p=project,quality='1080',frame=0,alternate=other,alternateId=b),a,update)
    second = first.pop('alternate')
    for out, name in ((first,project['turns'][0]['speaker']+' first'), (second,'Child first')):
        out.update(pair=pair, opening=name, openerSeconds=SECONDS)
    return [first,second]
