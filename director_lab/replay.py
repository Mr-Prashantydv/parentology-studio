"""Offline replay. Leave the original trial, grading key and results unchanged."""
import json
from .cases import fingerprint,inputs,OUT
from .checks import review
from .reference import EXPECTED
from .trial import PROMPT

def replay():
    data=json.loads((OUT/'result.json').read_text(encoding='utf8'))
    assert data['script']==fingerprint(inputs())
    assert data['key']==fingerprint(EXPECTED)
    assert data['prompt']==fingerprint(PROMPT)
    statuses={r['case']['id']:review(r['case'],r['decision']) for r in data['rows']}
    assert len(statuses)==12 and all(not s['execute'] for s in statuses.values())
    assert statuses['J']['status']=='needs answer'
    assert statuses['C']['status']=='needs answer'
    row=next(r for r in data['rows'] if r['case']['id']=='J')
    for change in [dict(next='editing'),dict(next='production'),dict(next='approval'),
                   dict(execute=True),dict(brief='Just proceed.'),dict(speeds=[-1,1]),dict(speeds=[False,1])]:
        assert review(row['case'],dict(row['decision'],**change))['status']=='rejected'
    (OUT/'replay.json').write_text(json.dumps(statuses,indent=2),encoding='utf8')
    return statuses
if __name__=='__main__':
    print({k:v['status'] for k,v in replay().items()})
