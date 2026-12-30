"""Local video matching. Keep the source private and retain only the selected excerpt."""
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import threading
import time

import media
import reel_links
import script_brief
from media import check

FPS = 30
TTL = 3600
LOCK = threading.RLock()
SLOT = threading.BoundedSemaphore(1)
KEY = re.compile('[a-f0-9]{16}')
BUSY = set()
VISION = Path(os.environ.get('PARENTOLOGY_HOOK_VISION') or media.ROOT/'runtime/vision')


def prompts(turns):
    """Keep the opening question prominent and translate familiar bilingual cues."""
    lines = [t['text'] for t in turns]
    phrases = [q for q in script_brief.queries(turns) if not q.endswith('news report')]
    text = ' '.join(lines)
    extra = []
    for pattern, hint in (
        ('gajar|matar|गाजर|मटर', 'a child choosing carrots and green peas'),
        (r'\bro (?:raha|rahi|rha|rhi)|रो रह', 'crying little child in tears'),
        ('chup ho|yahin hoon|चुप हो', 'parent comforting an upset child'),
        ('chocolate|candy|mithai', 'child looking at sweets'),
        ('paani|पानी', 'child drinking water'),
    ):
        if re.search(pattern, text, re.I):
            extra.append(hint)
    return list(dict.fromkeys(extra + phrases[:4] + [lines[0], text[:400], lines[-1]]))[:8]


def rank_windows(times, similarities, light, contrast, movement, count, queries):
    """Rank contiguous moments, then suppress repeats. Similarities are not probabilities."""
    size = min(count, 105)
    if count > size and count < 3*size:
        size = max(90, count//3) if count >= 270 else min(count, 90)
    starts = list(range(0, count-size+1, 15))
    if starts[-1] != count-size:
        starts.append(count-size)
    candidates = []
    for start in starts:
        ids = [i for i,t in enumerate(times) if start <= t < start+size]
        if not ids:
            continue
        by_query = [sum(similarities[i][q] for i in ids)/len(ids) for q in range(len(queries))]
        best = max(range(len(queries)), key=lambda q: by_query[q])
        score = .67*by_query[best] + .20*by_query[0] + .13*sum(by_query)/len(by_query)
        for i in ids:
            penalty = .12 if light[i] < 14 or light[i] > 246 or contrast[i] < 6 else 0
            # Prefer visible motion, but avoid repeated jump cuts and flashes.
            weight = 1.4 if i == ids[0] else 1
            score += weight*(.008*min(movement[i]/11, 1)-.023*(movement[i]>56)-penalty)/len(ids)
        candidates.append((score, start, best))
    chosen = []
    for score,start,best in sorted(candidates, key=lambda v:(-v[0], v[1])):
        if all(abs(x['start']-start) >= size*.72 for x in chosen):
            chosen.append(dict(start=start,frames=size,cue=queries[best][:100]))
            if len(chosen)==3:
                break
    check(chosen, 'No usable frames. Please try a different video.')
    return chosen


def installed():
    return all((VISION/'models'/name).is_file() for name in
               ('tokenizer.json','vision_model_quantized.onnx','text_model_quantized.onnx'))


def match(path, count, turns, scratch):
    if not installed():
        raise ValueError('Local visual matching is not installed. Set up the offline vision model on this host.')
    # The optional dependencies are local wheels. Never download a model at runtime.
    if str(VISION) not in sys.path:
        sys.path.append(str(VISION))
    from research_lab import embeddings as vis
    np = vis.np
    model_dir = VISION/'models'
    tokenizer = vis.Tokenizer.from_file(str(model_dir/'tokenizer.json'))
    if hasattr(tokenizer,'compile'):
        tokenizer = tokenizer.compile()
    enc = vis.model('text',model_dir)
    queries = prompts(turns)
    vectors = []
    for q in queries:
        ids = tokenizer.encode('a photo of ' + q.lower()).ids
        ids = ids[:76]+ids[-1:] if len(ids)>77 else ids
        vectors.append(enc.run(None,{'input_ids':np.asarray([ids],dtype=np.int64)})[0][0])
    text = vis.norm(np.stack(vectors))
    del enc
    step = 15 if count <= 1800 else 30
    _ff(['-i',path,'-vf',f'select=not(mod(n\\,{step})),scale=252:448',
         '-fps_mode','vfr','-frames:v','181','-q:v','3',scratch/'frame-%04d.jpg'])
    images = sorted(scratch.glob('frame-*.jpg'))
    check(images, 'Could not read the video frames.')
    enc = vis.model('vision',model_dir)
    sims, light, contrast, motion = [], [], [], []
    previous = None
    for first in range(0,len(images),6):
        batch = []
        for frame in images[first:first+6]:
            pic, small = vis.features(frame,full_view=True)
            batch.append(pic)
            light.append(float(small.mean()))
            contrast.append(float(small.std()))
            motion.append(0 if previous is None else float(np.abs(small-previous).mean()))
            previous = small
        embeddings = vis.norm(enc.run(None,{'pixel_values':np.stack(batch)})[0])
        sims.extend((embeddings@text.T).tolist())
    return rank_windows([i*step for i in range(len(images))],sims,light,contrast,motion,count,queries)


def _ff(args):
    sp.run([media.FF,'-nostdin','-hide_banner','-loglevel','error','-y','-filter_threads','2',
            '-threads','2','-protocol_whitelist','file,pipe','-format_whitelist','mov,matroska,webm',
            *args],stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL,timeout=200,
           check=True,creationflags=media.HIDDEN)


def _convert(source, out, include_audio):
    raw = sp.check_output([media.PROBE,'-v','error','-protocol_whitelist','file,pipe',
        '-format_whitelist','mov,matroska,webm','-show_entries','stream=codec_type,width,height:format=duration',
        '-of','json',source],stderr=sp.DEVNULL,timeout=20,creationflags=media.HIDDEN)
    meta = json.loads(raw)
    streams = meta.get('streams',[])
    v = next((s for s in streams if s['codec_type']=='video'),None)
    check(v and 16<=v['width']<=4096 and 16<=v['height']<=4096, 'Choose a video up to 4K.')
    seconds = float(meta.get('format',{}).get('duration','0'))
    check(1<=seconds<=180.1, 'Choose a video between 1 second and 3 minutes.')
    audio = include_audio and any(s['codec_type']=='audio' for s in streams)
    sound = ['-map','0:a:0','-c:a','aac','-b:a','160k','-ar','48000','-ac','2'] if audio else ['-an']
    _ff(['-i',source,'-map','0:v:0','-map_metadata','-1','-map_chapters','-1',
         '-vf',r'fps=30,crop=min(iw\,ih*9/16):min(ih\,iw*16/9),scale=1080:1920,setsar=1',
         '-frames:v','5400','-t','180','-c:v','libx264','-preset','veryfast','-crf','20','-maxrate','8M',
         '-bufsize','12M','-threads','3','-g','30','-pix_fmt','yuv420p',*sound,'-movflags','+faststart',out])
    video = next(s for s in media.probe(out)['streams'] if s['codec_type']=='video')
    count = int(video['nb_frames'])
    check(30<=count<=5400,'Choose a video between 1 second and 3 minutes.')
    return count, audio


def _with_voice(preview, voice, frames):
    """Align a separate original AAC track to the Reel clock without re-encoding video."""
    combined = preview.with_name('with-voice.mp4')
    try:
        _ff(['-copyts','-i',preview,'-protocol_whitelist','file,pipe','-format_whitelist','mov','-i',voice,
             '-map','0:v:0','-map','1:a:0','-map_metadata','-1','-map_chapters','-1','-c:v','copy',
             '-af','aresample=48000:async=1:first_pts=0,apad','-ac','2','-c:a','aac','-b:a','128k',
             '-t',str(frames/FPS),'-movflags','+faststart',combined])
        streams=media.probe(combined)['streams']
        if not any(s['codec_type']=='audio' for s in streams):
            return False
        combined.replace(preview)
        return True
    except (OSError,ValueError,sp.SubprocessError):
        return False
    finally:
        combined.unlink(missing_ok=True)


def directory(key):
    check(isinstance(key,str) and KEY.fullmatch(key), 'Invalid hook reference.')
    return media.DATA/'hook-work'/key


def cleanup():
    base = media.DATA/'hook-work'
    if base.is_dir() and not base.is_symlink():
        for d in base.iterdir():
            if KEY.fullmatch(d.name) and not d.is_symlink() and d.is_dir() and d.name not in BUSY:
                if time.time()-d.stat().st_mtime > TTL:
                    shutil.rmtree(d, ignore_errors=True)


def _finish(key):
    with LOCK:
        BUSY.discard(key)
        SLOT.release()
    timer = threading.Timer(TTL+5,expire,args=(key,))
    timer.daemon = True
    timer.start()


def expire(key):
    with LOCK:
        d = directory(key)
        if key not in BUSY and d.is_dir() and not d.is_symlink():
            shutil.rmtree(d,ignore_errors=True)


def _analyze(key, url, turns, preview_voice=False):
    d = directory(key)
    raw = d/'input.bin'
    voice = d/'original.m4a'
    preview = d/'preview.mp4'
    result = dict(status='error',message='Could not analyze this video. Try a shorter MP4 or WebM.')
    try:
        embedded = not url
        if url:
            embedded = reel_links.download(url,raw,voice_dest=voice if preview_voice else None)
        with LOCK:
            media.write(d/'state.json',dict(status='working',message='Preparing the vertical preview'))
        total,audio = _convert(raw,preview,embedded)
        raw.unlink()
        if voice.is_file():
            audio = _with_voice(preview,voice,total)
            voice.unlink()
        media.write(d/'state.json',dict(status='working',message='Matching frames to your script'))
        picks = match(preview,total,turns,d)
        # Link audio is for trimming only. Only uploads can supply an intro soundtrack.
        result = dict(status='ready',id=key,total=total,audio=bool(audio and not url),
                      previewAudio=bool(audio),picks=picks)
    except (ImportError,ModuleNotFoundError):
        result['message']='Local visual matching is not installed on this host.'
    except ValueError as exc:
        if type(exc) is ValueError and str(exc).startswith(('Choose a','Only public','Use a public','Paste a','This link',
                'The video','No usable','Local visual','Could not read')):
            result['message']=str(exc)
    except Exception:
        pass
    finally:
        try:
            raw.unlink(missing_ok=True)
            voice.unlink(missing_ok=True)
            if result['status']=='error':
                preview.unlink(missing_ok=True)
            for img in d.glob('frame-*.jpg'):
                img.unlink(missing_ok=True)
            media.write(d/'state.json',result)
        finally:
            _finish(key)


def begin(form, upload, pool):
    url = form.get('url','').strip()
    check(form.get('permission')=='yes', 'Confirm you can use this video.')
    check(bool(url) != bool(upload), 'Choose one reel link or video file.')
    if url:
        reel_links._parse(url)
    else:
        check(Path(upload.filename).suffix.lower() in ('.mp4','.webm','.mov'),'Choose an MP4, WebM or MOV.')
    turns = script_brief.plan(form.get('script'),form.get('host','Both'))['turns']
    check(installed(),'Local visual matching is not installed on this host.')
    with LOCK:
        cleanup()
        check(SLOT.acquire(blocking=False), 'Another video is being matched. Try again shortly.')
        key=media.uid()
        BUSY.add(key)
    d = directory(key)
    try:
        d.mkdir(parents=True,exist_ok=False,mode=0o700)
        if upload:
            upload.save(d/'input.bin')
            check(0 < (d/'input.bin').stat().st_size <= reel_links.MAX_BYTES,'Choose a video under 120 MB.')
        result=dict(status='working',id=key,message='Reading your reel' if url else 'Checking the video')
        media.write(d/'state.json',result)
        pool.submit(_analyze,key,url,turns,form.get('previewVoice')=='yes')
        return result
    except BaseException:
        _finish(key)
        expire(key)
        raise


def state(key):
    d=directory(key)
    check((d/'state.json').is_file() and not d.is_symlink() and time.time()-d.stat().st_mtime<=TTL,
          'This preview expired. Import the reel again.')
    return media.read(d/'state.json')


def preview(key):
    check(state(key)['status']=='ready','The preview is not ready.')
    return directory(key)/'preview.mp4'


def clip(key, selection):
    with LOCK:
        meta=state(key)
        check(meta['status']=='ready' and isinstance(selection,dict),'Match the video first.')
        start,size,mode=(selection.get(k) for k in ('start','frames','mode'))
        check(type(start) is int and type(size) is int and 30<=size<=150 and 0<=start<=meta['total']-size,
              'Choose a valid interval between one and five seconds.')
        check(mode=='cover' or (mode=='intro' and meta['audio']), 'Use narration for this silent video.')
        file='hook-'+media.uid()+'.mp4'
        target=media.MEDIA/file
        try:
            _ff(['-ss',str(start/FPS),'-i',preview(key),'-t',str(size/FPS),'-map','0:v:0',
                '-vf','setpts=PTS-STARTPTS','-c:v','libx264','-crf','17','-preset','veryfast','-threads','3',
                *(['-map','0:a:0','-c:a','aac','-af','aresample=48000:async=1:first_pts=0,apad'] if mode=='intro' else ['-an']),
                '-movflags','+faststart',target])
            info = media.describe(target)
            check(abs(info['duration']-size/FPS)<.08, 'Could not trim the selected video.')
            result=dict(file=file,thumb=info['thumb'],frames=size,mode=mode,start=start)
            media.write(target.with_suffix('.json'),result)
            return result
        except Exception:
            for path in (target,target.with_suffix('.thumb.jpg'),target.with_suffix('.json')):
                path.unlink(missing_ok=True)
            raise ValueError('Could not trim this moment. Try another timestamp.') from None


def intro_frames(project):
    hook=project.get('videoHook')
    return hook['frames'] if isinstance(hook,dict) and hook.get('mode')=='intro' and type(hook.get('frames')) is int else 0


def validate(hook):
    check(isinstance(hook,dict) and isinstance(hook.get('file'),str) and
          type(hook.get('start')) is int and type(hook.get('frames')) is int and
          re.fullmatch('hook-[a-f0-9]{16}[.]mp4',hook['file']), 'Invalid opening clip.')
    asset=media.MEDIA/hook['file']
    meta=asset.with_suffix('.json')
    check(asset.is_file() and not asset.is_symlink() and meta.is_file() and not meta.is_symlink()
          and hook==media.read(meta), 'Opening clip unavailable. Select the video hook again.')
