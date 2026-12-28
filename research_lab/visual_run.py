"""Independent visual trial. --automate-saved runs without a subscription or API."""
import argparse
from pathlib import Path

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    choice=parser.add_mutually_exclusive_group()
    choice.add_argument('--approved-once',action='store_true')
    choice.add_argument('--automate-saved',action='store_true',help='Public discovery and local verification only. No CLI invocation.')
    choice.add_argument('--reels',action='store_true',help='Search and verify 9:16 B-roll for the saved script without running a CLI model.')
    args=parser.parse_args()
    if args.reels:
        from .automate import reels
        from .reel_report import build
        build(reels())
        raise SystemExit(0)
    if args.automate_saved:
        from .automate import pipeline
        pipeline()
        raise SystemExit(0)
    from . import session
    session.OUT=session.DATA/'visual-research'
    session.OUT.mkdir(exist_ok=True)
    session.PROMPT=Path(__file__).with_name('visual_research.md').read_text(encoding='utf8')
    if args.approved_once:
        if (session.OUT/'session.json').exists():
            parser.error('Session receipt already present. Use --automate-saved for a local replay.')
        session.launch()
        from .automate import pipeline
        pipeline()
    else:
        p=session.prepare()
        print('No model call. Script sections',len(p['beats']))

