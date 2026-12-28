"""Exercise real local failover with saved discovery and fresh, muted playback."""
from datetime import datetime, timezone
import json
from unittest.mock import patch
from . import local_vision
from .automate import check_media
from .free_sources import RESULTS
from .reel_report import rows


def main():
    data=json.loads((RESULTS/'discovery.json').read_text(encoding='utf8'))
    data.update(started=datetime.now(timezone.utc).isoformat(),
                mode='Isolated local backup check with primary unavailable')
    primary,backup=local_vision.BACKENDS
    absent=RESULTS/'simulate-missing-weights'
    if absent.exists():raise RuntimeError('Expected a nonexistent model folder')
    with patch.object(local_vision,'BACKENDS',((primary[0],absent),backup)):
        check_media(data,RESULTS)
    if data['vision_model']!=backup[0]:
        raise RuntimeError('Local backup did not take over')
    clips,picks=rows(data)
    data.update(ended=datetime.now(timezone.utc).isoformat(),shortlisted=len(clips))
    print(data['model_attempts'],len(picks),'of',len(data['intents']),'cues',len(clips),'clips')
    (RESULTS/'recovery-test.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
