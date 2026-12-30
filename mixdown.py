"""Frame-aligned speech and subtle, locally synthesized foley for vertical reels."""
import array
import math
from pathlib import Path
import random
import re
import subprocess
import tempfile

from media import FF, MEDIA, HIDDEN, check, probe

FPS = 30
RATE = 48000
SPF = RATE // FPS
PCM = ['-f', 'f32le', '-ar', str(RATE), '-ac', '2']
TARGET = -16


def _run(args, output=subprocess.DEVNULL, log='error'):
    try:
        job = subprocess.run([FF, '-nostdin', '-y', '-hide_banner', '-nostats', '-v', log, *args],
                             stdout=output, stderr=subprocess.PIPE, creationflags=HIDDEN,
                             timeout=360, check=True)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ValueError('Could not mix audio. Check the presenter recordings and render.') from exc
    return job.stderr.decode('utf8', errors='replace')


def _measure(inputs, filters='anull'):
    # R128 requires at least 400 ms. Padding a short response avoids an empty meter.
    report = _run([*inputs, '-map', '0:a:0', '-af',
                   filters + ',apad=whole_len=24000,ebur128=peak=true:framelog=verbose',
                   '-f', 'null', '-'], log='info')
    level = re.findall(r'\bI:\s+([-\d.inf]+) LUFS', report)
    peak = re.findall(r'Peak:\s+([-\d.inf]+) dBFS', report)
    check(level and peak and float(level[-1]) > -65, 'The presenter audio is silent or too quiet.')
    return float(level[-1]), float(peak[-1])


def _layout(p):
    from video_hooks import intro_frames
    cursor = intro_frames(p)
    if cursor:
        yield dict(file=p['videoHook']['file'],speed=1),0,cursor
    for turn in p['turns']:
        frames = max(1, math.floor(FPS * turn['duration'] / turn['speed'] + .5))
        yield turn, cursor, cursor + frames
        cursor += frames


def _speech(layout, file, start, stop):
    # Each take is normalized as a whole even if the preview starts halfway through it.
    # atempo preserves pitch. Rounding is performed once per turn, as in the renderer.
    with file.open('wb') as sink:
        for turn, first, end in layout:
            if first >= stop or end <= start:
                continue
            name = turn.get('file', '')
            check((re.fullmatch(r'[\w-]+\.(mp4|webm)', name) or
                   (turn.get('voiceOnly') and re.fullmatch(r'voice-[a-f0-9]{24}\.m4a',name))) and (MEDIA / name).is_file(),
                  'Missing presenter recording.')
            path = MEDIA / name
            track = next((s for s in probe(path)['streams'] if s['codec_type'] == 'audio'), None)
            check(track, 'The presenter recording has no audio track.')
            n = (end - first) * SPF
            speed = float(turn['speed'])
            filters = 'aresample=48000:async=1:first_pts=0,aformat=channel_layouts=stereo,highpass=f=55'
            if speed != 1:
                filters += f',atempo={speed}'
            filters += (f',apad=whole_len={n},atrim=end_sample={n},afade=t=in:ns=160,'
                        f'afade=t=out:ss={n-320}:ns=320')
            level, _ = _measure(['-i', path], filters)
            left, right = max(0, start-first)*SPF, (min(stop, end)-first)*SPF
            filters += (f',atrim=start_sample={left}:end_sample={right},'
                        f'volume={TARGET-level:.2f}dB:precision=float')
            _run(['-i', path, '-map', '0:a:0', '-af', filters, *PCM, '-'], sink)
    check(file.stat().st_size == (stop-start)*SPF*8, 'Unexpected length of the presenter audio.')
    # A preview may be entirely silent even though the full recording contains dialogue.
    _measure([*PCM, '-i', file])


def _accent(kind, seed, strength):
    """A short burst of filtered noise with paper, tap or air envelopes."""
    tap = kind in ('clock', 'check', 'spark')
    paper = kind in ('kite', 'book', 'question', 'speech')
    size = int(RATE * (.11 if tap else .29 if paper else .36))
    rng = random.Random(seed)
    pan = rng.uniform(-.19, .19)
    # Narrow air sweeps carry less energy than a broadband tap.
    strength *= 1 if tap else 1.12 if paper else 1.75
    fast = slow = 0.
    data = array.array('h')
    for i in range(size):
        u = i / size
        fast += (.48 if paper or tap else .1) * (rng.uniform(-1, 1) - fast)
        slow += (.09 if paper or tap else .018) * (fast - slow)
        env = math.sin(math.pi*u)**2
        if tap:
            env = 2.6 * (1 - math.exp(-95*u)) * math.exp(-6*u)
        elif paper:
            env *= .52 + .34 * math.sin(78*u)
        sample = strength * env * (fast - slow)
        data.append(round(sample*(1-pan)))
        data.append(round(sample*(1+pan)))
    return data.tobytes()


def _effects(p, layout, file, start, stop):
    mode = p.get('sound', 'soft')
    check(mode in ('none', 'soft', 'bold'), 'Choose a sound setting.')
    if mode == 'none':
        return False
    cues = []
    for turn, first, end in layout:
        events = [(cut['at'], 'air') for cut in turn.get('cuts', [])]
        if p.get('motion', True):
            events += [(g['at'], g['kind']) for g in turn.get('graphics', [])]
        for at, kind in events:
            frame = first + math.floor(at*FPS/turn['speed']+.5)
            if first <= frame < end:
                cues.append((frame, kind))
    previous = -FPS
    with file.open('wb') as sink:
        for frame, kind in sorted(cues):
            if frame - previous < 21:
                continue
            previous = frame
            at = (frame-start)*SPF - (RATE//8 if kind == 'air' else 0)
            n = (stop-start)*SPF
            if at >= n or at+RATE//2 <= 0:
                continue
            # PCM stereo with zero-filled gaps. Cues are spaced farther apart than their tails.
            sound = _accent(kind, frame, 3150 if mode == 'bold' else 1480)
            piece = sound[max(0, -at)*4:(n-at)*4]
            if piece:
                sink.seek(max(at, 0)*4)
                sink.write(piece)
    return file.stat().st_size > 0


def finish(p, out: Path, start_frame: int, frame_count: int):
    """Replace only audio, after validating a complete mix in a sibling temporary folder."""
    if p.get('editStyle') != 'signature':
        return
    out = Path(out)
    layout = list(_layout(p))
    stop = start_frame + frame_count
    check(layout and start_frame >= 0 and frame_count > 0 and stop <= layout[-1][2],
          'The audio range is outside the episode.')
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        speech, effects, result = (Path(tmp) / f for f in ('speech.raw', 'effects.raw', 'mix.mp4'))
        _speech(layout, speech, start_frame, stop)
        inputs = ['-i', out, *PCM, '-i', speech]
        mix = '[1:a]'
        if _effects(p, layout, effects, start_frame, stop):
            inputs += ['-f', 's16le', '-ar', str(RATE), '-ac', '2', '-i', effects]
            mix += '[2:a]amix=inputs=2:duration=first:normalize=0,'
        # Limit on a 4x oversampled signal before AAC. Compensate lookahead to keep lips in sync.
        n = frame_count*SPF
        filters = (mix + 'aresample=192000,alimiter=limit=.72:level=false:latency=true:attack=5:release=70,'
                   f'aresample=48000,apad=whole_len={n},atrim=end_sample={n},'
                   f'afade=t=in:ns=160,afade=t=out:ss={n-320}:ns=320[mix]')
        _run([*inputs, '-filter_complex', filters, '-map', '0:v:0', '-map', '[mix]',
              '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-ar', str(RATE),
              '-movflags', '+faststart', result])
        streams = probe(result)['streams']
        for kind in ('video', 'audio'):
            stream = next((s for s in streams if s['codec_type'] == kind), None)
            check(stream and abs(float(stream['duration']) - frame_count/FPS) < .03,
                  'The final audio and video lengths differ.')
        _, peak = _measure(['-i', result])
        check(peak <= -1.5, 'Encoded audio exceeds the peak limit. Review the presenter recordings.')
        result.replace(out)
