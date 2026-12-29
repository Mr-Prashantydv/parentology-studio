"""Offline narration. This optional process has neither network tools nor an API fallback."""
import json
import os
from pathlib import Path
import sys
import subprocess as sp
import tempfile

HOME=Path(os.environ.get('PARENTOLOGY_SPEECH_HOME') or Path(__file__).resolve().parent/'runtime/speech')
MODEL=HOME/'kokoro-v1.0.onnx'
VOICES=HOME/'voices-v1.0.bin'

def installed():
    return MODEL.is_file() and VOICES.is_file() and (HOME/'lib/kokoro_onnx').is_dir()

def make_takes(turns,directory,ffmpeg,describe,uid,hidden,environment):
    if not installed():
        raise ValueError('Install offline speech on the host or import recorded speaker takes.')
    if not turns:return []
    with tempfile.TemporaryDirectory(prefix='studio-narration-') as tmp:
        payload=[dict(text=t['text'],speaker=t['speaker']) for t in turns]
        env=dict(environment,PARENTOLOGY_SPEECH_HOME=str(HOME.resolve()))
        result=sp.run([sys.executable,'-B','-X','utf8',str(Path(__file__).resolve()),tmp],
                      input=json.dumps(payload).encode(),capture_output=True,env=env,
                      creationflags=hidden,timeout=120+sum(len(t['text']) for t in turns))
        if result.returncode:
            raise ValueError('Offline speech failed. Check the local model, voices and script language.')
        clips=[]
        for i,t in enumerate(turns):
            target=directory/(uid()+'.mp4')
            wav=Path(tmp)/f'{i}.wav'
            # The backing track carries only audio and a plain matte. The same React composition
            # draws the visible footage, typography and graphics in both playback and export.
            sp.run([ffmpeg,'-nostdin','-loglevel','error','-y','-f','lavfi','-i',
                    'color=c=0x10392F:s=360x640:r=30','-i',wav,'-shortest','-c:v','libx264',
                    '-preset','ultrafast','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k',
                    '-ar','48000','-movflags','+faststart',target],creationflags=hidden,
                   check=True,timeout=100,capture_output=True)
            meta=json.loads(wav.with_suffix('.json').read_text(encoding='utf8'))
            clips.append(dict(**describe(target,True),voiceOnly=True,narrator=meta['voice'],
                              words=meta['words'],timing='estimated from local audio'))
        return clips

def synthesize(items,folder):
    import wave,re
    sys.path.insert(0,str(HOME/'lib'))
    import numpy as np
    from kokoro_onnx import Kokoro
    k=Kokoro(str(MODEL),str(VOICES))
    for idx,item in enumerate(items):
        text=item['text']
        male=item['speaker']=='Vimal'
        hindi=bool(re.search(r'[\u0900-\u097f]',text))
        name=(('hm_omega' if male else 'hf_alpha') if hindi else ('am_michael' if male else 'af_heart'))
        lang='hi' if hindi else 'en-us'
        audio,sr=k.create(text,voice=name,speed=1.01,lang=lang)
        sounding=np.nonzero(np.abs(audio)>.004)[0]
        if not len(sounding):raise ValueError('Empty audio')
        audio=audio[max(0,sounding[0]-int(.05*sr)):sounding[-1]+int(.06*sr)]
        audio=audio/max(.0001,max(abs(audio)))*.86
        # Approximate token boundaries using phoneme lengths, punctuation and low-energy gaps.
        words=text.split()
        weights=np.array([max(2,len(k.tokenizer.phonemize(w,lang)))+
                          (4 if re.search(r'[.!?,।]$',w) else 1) for w in words])
        secs=len(audio)/sr
        points=[0.]
        for s in np.cumsum(weights)[:-1]/weights.sum()*secs:
            lo=max(points[-1]+.05,s-.123)
            hi=min(secs-.045,s+.123)
            choices=np.arange(lo,hi,.009)
            def score(v):
                window=audio[int(v*sr):int((v+.026)*sr)]
                return float(np.abs(window).mean())+abs(v-s)*.24
            points.append(min(choices,key=score) if len(choices) else float(s))
        points.append(secs)
        times=[dict(word=w,start=round(float(points[j]),4),end=round(float(points[j+1]),4)) for j,w in enumerate(words)]
        dst=folder/f'{idx}.wav'
        audio=np.pad(audio,(0,int(sr*(.31 if idx==len(items)-1 else .17))))
        with wave.open(str(dst),'wb') as out:
            out.setparams((1,2,sr,0,'NONE','NONE'))
            out.writeframes((audio*32767).astype('<i2').tobytes())
        dst.with_suffix('.json').write_text(json.dumps(dict(voice=name,words=times)),encoding='utf8')

if __name__=='__main__':
    synthesize(json.loads(sys.stdin.buffer.read()),Path(sys.argv[1]))
