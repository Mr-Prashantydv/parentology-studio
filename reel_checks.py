"""Offline checks of the delivered media, including opener isolation."""
import json
import math
import re
import subprocess

from media import check, FF, PROBE, HIDDEN
from openers import FRAMES


def inspect_export(path):
    command = [FF,'-nostdin','-hide_banner','-nostats','-i',path,
               '-vf','scale=270:-2,blackdetect=d=0.2:pix_th=0.08,freezedetect=n=-60dB:d=0.65',
               '-af','silencedetect=noise=-42dB:d=0.8,ebur128=peak=true:framelog=verbose',
               '-f','null','-']
    run = subprocess.run(command,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                         creationflags=HIDDEN,timeout=600)
    check(run.returncode==0,'Could not decode the completed reel.')
    report = run.stderr.decode('utf8','replace')
    def positions(event):
        return [round(float(x),3) for x in re.findall(r'\b'+event+r':\s*([\d.]+)',report)][:20]
    def last(key,unit):
        values = re.findall(key+r':\s+([-\d.inf]+) '+unit,report)
        if values and math.isfinite(float(values[-1])):
            return float(values[-1])
    stats = dict(black=positions('black_start'),freezes=positions('freeze_start'),
                 pauses=positions('silence_start'),lufs=last(r'\bI','LUFS'),peak=last('Peak','dBFS'))
    warnings=[]
    for k,label in [('black','black picture'),('freezes','held image'),('pauses','pause in the audio')]:
        if stats[k]:
            warnings.append('Review a possible '+label+' at '+str(stats[k][0])+'s.')
    if stats['peak'] is not None and stats['peak'] >= 0:
        warnings.append('Review the audio peak before posting.')
    subs = path.with_suffix('.srt')
    if subs.exists():
        def seconds(s):
            h,m,s,ms=map(int,re.split('[:,]',s))
            return 3600*h+60*m+s+ms/1000
        spans=re.findall(r'^([\d:,]+) --> ([\d:,]+)',subs.read_text(encoding='utf-8-sig'),re.M)
        stats['quickCaptions']=sum(seconds(b)-seconds(a)<.599 for a,b in spans)
        if stats['quickCaptions']:
            warnings.append('Check the readability of short captions under 0.6s.')
    return dict(stats,warnings=warnings)


def _packets(path):
    data=subprocess.check_output([PROBE,'-v','error','-show_packets','-show_data_hash','sha256',
        '-show_entries','packet=codec_type,pts_time,duration_time,data_hash','-of','json',path],
        creationflags=HIDDEN,timeout=120)
    tracks={'audio':[],'video':[]}
    for packet in json.loads(data)['packets']:
        k=packet['codec_type']
        if k in tracks:
            tracks[k].append((packet['pts_time'],packet.get('duration_time'),packet['data_hash']))
    return tracks


def verify_pair(first,second):
    a,b=_packets(first),_packets(second)
    check(a['audio'] and a['audio']==b['audio'],'The two audio tracks differ.')
    check(first.with_suffix('.srt').read_bytes()==second.with_suffix('.srt').read_bytes(),
          'The two subtitle tracks differ.')
    x,y=a['video'],b['video']
    check(len(x)>FRAMES and x[:FRAMES]!=y[:FRAMES] and x[FRAMES:]==y[FRAMES:],
          'The opening comparison did not isolate the first 1.1 seconds.')
