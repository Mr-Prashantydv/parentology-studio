"""Build a local review. Default and replay modes have no access to inference."""
import argparse
from director_lab.connected import write
from .episode import OUT,prepare,require,fingerprint
from .session import launch,replay
from .planner import return_to_director
from .offline import draft


def build(mode='local',*,approved=False):
    require(mode in ('local','hosts','replay','live'),'Unknown Creative mode')
    data=prepare()
    receipt=None
    path=OUT
    if mode=='live':
        choices,receipt=launch(data,approved=approved)
    elif mode=='replay':
        choices,receipt=replay(data)
    else:
        path=OUT.with_name(OUT.name+'-'+mode)
        choices=draft(data,hosts_only=mode=='hosts')
    board=initial_plan(data,choices,receipt['provider'] if receipt else mode)
    path.mkdir(parents=True,exist_ok=True)
    audit=dict(creative_session=receipt,mode=board['mode'],source=data['source'].name,
               storyboard_id=fingerprint(board),script_id=data['request']['script'],status=board['status'],
               payload_id=board['request_id'],director_request_id=board['director_request_id'],
               research_id=board['research_id'],visual_id=board['visual_id'],checks=board['checks'],
               pending_rights=board['pending_assets'],execute=False)
    write(path/'storyboard.json',board)
    write(path/'choices.json',choices)
    write(path/'audit.json',audit)
    from .report import publish
    publish(path,data,board,receipt)
    return path,audit


def initial_plan(data,choices,mode):
    """Build the checked picture and caption tracks without publishing a report."""
    board=return_to_director(data,choices,mode)
    board['assets']={k:data['assets'][k] for k in board['pending_assets']}
    board['research_folder']=data['source'].name
    stats=board['checks']
    stats.update(beats=len(board['beats']),available=len(data['assets']),
                 cue_decisions=len(choices['cue_decisions']),review_flags=len(board['review_flags']),
                 seconds=stats['frames']/stats['fps'])
    checks={a['id']:a['check'] for a in data['visuals']['items'] if 'check' in a}
    for asset in board['assets'].values():
        check=checks[asset['id'].split(':')[1]]
        require(check['played'] and check['width']*16==check['height']*9,'Expected a verified vertical preview')
    require([w['beat'] for w in board['review_flags']]==sorted(data['review']['unverified']),'Missing review flags')
    return board


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--replay',dest='mode',action='store_const',const='replay',help='Verify and replay the saved Creative response')
    group.add_argument('--presenter-only',dest='mode',action='store_const',const='hosts',help='Keep the original speakers throughout')
    group.add_argument('--approve-one-codex-session',dest='mode',action='store_const',const='live',
                       help='One explicitly authorized Codex call. Plan allowance and possible extra usage apply.')
    args=parser.parse_args()
    path,audit=build(args.mode or 'local',approved=args.mode=='live')
    print(path/'index.html')
    print(audit['mode'],audit['checks'])


if __name__=='__main__':
    main()

