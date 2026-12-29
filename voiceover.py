"""Audio-only takes for visual storytelling. No portrait or avatar operations."""
from pathlib import Path
import array
import hashlib
import json
import re
import time
import tempfile

import media
import providers
from media import check, read, write


def _settings(turn):
    check(turn['speaker'] in ('Vimal', 'Navnidhi'), 'Choose a presenter voice.')
    path = media.DATA/'hosts.json'
    check(path.is_file(), 'Set up the HeyGen speaker voices on the host first.')
    speaker = read(path).get(turn['speaker'][0], {})
    check(speaker.get('name') == turn['speaker'] and speaker.get('voice'), 'Check the selected voice.')
    text = turn['text'].strip()
    check(0 < len(text) < 4000, 'Check the script length for this voice.')
    speech = dict(voice_id=speaker['voice'], speed=float(speaker.get('speed',1)), text=text, **providers.SPEECH)
    key = hashlib.sha256(json.dumps([speaker['name'], speech], sort_keys=True).encode()).hexdigest()[:24]
    return speaker, speech, 'voice-'+key


def _extract(source, dest, words, origin):
    with tempfile.TemporaryDirectory(dir=media.JOBS) as temp:
        output = Path(temp)/'speech.m4a'
        # Keep the original AAC packets and speech clock on a saved host take.
        copy = origin=='saved' and next((s.get('codec_name') for s in media.probe(source)['streams']
                                         if s.get('codec_type')=='audio'),None)=='aac'
        codec = ['-c:a','copy'] if copy else ['-ar','48000','-ac','1','-c:a','aac','-b:a','160k']
        media.ff(['-i',source,'-map','0:a:0','-vn','-map_metadata','-1',*codec,'-movflags','+faststart',output])
        info = media.probe(output)
        duration = float(info['format']['duration'])
        check(.1 < duration <= 900 and [s['codec_type'] for s in info['streams']] == ['audio'],
              'The voice recording could not be validated.')
        audio = array.array('h', media.ff(['-i',output,'-ar','4000','-ac','1','-f','s16le','-']))
        check(any(audio), 'The voice recording is silent.')
        step = max(1, len(audio)//max(1,round(duration*15)))
        peaks = [max(map(abs,audio[i:i+step])) for i in range(0,len(audio),step)]
        peak = max(peaks)
        output.replace(dest)
    return dict(file=dest.name, kind='audio', voiceOnly=True, narrator='HeyGen', voiceSource=origin,
                duration=duration, words=providers.speech_marks(words),
                wave=[round(100*(a/peak)**.55) for a in peaks])


def _cached(key):
    receipt = media.JOBS/(key+'.receipt')
    if receipt.exists():
        record = read(receipt)
        result = record.get('audio', {})
        if result.get('file') == key+'.m4a' and (media.MEDIA/result['file']).is_file():
            return result
    return None


def reuse(turns, history):
    """Extract audio only from an exact recorded line with the same verified voice settings."""
    for turn in turns:
        check(not turn.get('studioLook'), 'Voice-only episodes do not use studio portraits.')
        turn['voiceOnly'] = True
        if turn.get('file'):continue
        speaker, speech, key = _settings(turn)
        with providers.lock:
            saved = _cached(key)
            if saved:
                turn.update(saved)
                continue
            for prior in (t for p in history for t in p['turns']):
                if prior.get('speaker') != turn['speaker'] or prior.get('text','').strip() != speech['text']:
                    continue
                if prior.get('voiceOnly') or not re.fullmatch(r'[a-f0-9]{24}\.mp4',prior.get('file') or ''):
                    continue
                if 'speed' not in speaker or not (prior.get('studioLook') or speaker.get('look')):continue
                take = providers.take_key(speaker,speech['text'],providers.performance(prior),prior.get('studioLook'))
                if prior['file'] != take+'.mp4' or prior.get('takeKey') != take:continue
                path = media.MEDIA/prior['file']
                if not path.is_file():continue
                result = _extract(path,media.MEDIA/(key+'.m4a'),prior.get('words'), 'saved')
                if prior.get('estimatedWords'):result['estimatedWords']=True
                receipt=media.JOBS/(key+'.receipt')
                before=read(receipt) if receipt.exists() else {}
                write(receipt,dict(before,audio=result))
                turn.update(result)
                break


def generate(turn, update):
    """Called after one explicit speech approval. An uncertain submission is never repeated."""
    check(turn.get('voiceOnly') is True and not turn.get('studioLook'), 'Expected a voice-only line.')
    speaker, speech, key = _settings(turn)
    with providers.lock:
        result = _cached(key)
        if result:return result
        receipt = media.JOBS/(key+'.receipt')
        check(not receipt.exists(), 'Previous speech request unresolved. Check HeyGen before continuing.')
        update('Checking HeyGen subscription')
        headers = providers.heygen_session()
        update('Recording '+speaker['name']+' in HeyGen')
        state = dict(speechSent=True, started=time.time())
        write(receipt,state)
        response = providers.request('https://api.heygen.com/v3/voices/speech', speech, headers)
        data = response.get('data',response)
        with tempfile.TemporaryDirectory(dir=media.JOBS) as temp:
            audio = Path(temp)/'voice.audio'
            audio.write_bytes(providers.download(data['audio_url']))
            state['audio'] = _extract(audio,media.MEDIA/(key+'.m4a'),data.get('word_timestamps'), 'generated')
        write(receipt,state)
        return state['audio']
