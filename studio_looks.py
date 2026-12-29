"""Approved portrait pairs. No client-supplied path or avatar ID."""
import hashlib
from functools import lru_cache

import media


# Only display names are shared with the client. The full-resolution portraits
# and the recording cache stay in private media.
LOOKS = media.read(media.ROOT/'studioLooks.json')
# A replacement requires deliberate approval and gets its own recording cache.
_PORTRAITS = {
    ('daylight', 'Vimal'): 'a3da02cafa53eeba02b13c55720e9fea5cec8d5e74d742ea0a73f8114f03902e',
    ('daylight', 'Navnidhi'): '146bbb99a5ce7d21eab2788c727a7417837c2a4c57e55302d673dd105b904caa',
    ('midnight', 'Vimal'): '7bdf235ef94df52a6369b1ae812be9442acbe4934e30ead24d8446699ecf3753',
    ('midnight', 'Navnidhi'): '0a39b47002fc48770f668e77eaffd13942d53eb65db5a11108b689fecce90ccc',
    ('school-mornings', 'Vimal'): 'afdc161f9283bd7349ee1d7a86201a615e5066e4386a01ae792d0ac35c7191f6',
    ('school-mornings', 'Navnidhi'): '2fdbbf99ccb203ba564601691cd67e48f21487f8e671f0a5ab43dfa665712205',
    ('after-bedtime', 'Vimal'): 'da4ee85bce357174897129a0516665df98ecbbf76b833c3310bd569923d4faf4',
    ('after-bedtime', 'Navnidhi'): '1df3ff8437dc12a6f42d7b2c2e6fd985b636d5f3f9d7f56eb0075720a8b469b3',
    ('ask-parentology', 'Vimal'): '5345e79ff4090632b4f449393167dc650a2544e7f45c1719a79a05d565befd47',
    ('ask-parentology', 'Navnidhi'): '7553efa76408f1d5a35261eefcc703d6754162a2d7a75a076f5c1138aa6993b9',
    ('weekend-parenting', 'Vimal'): 'bb1b4e598bd15940033a8f9ec166e65966910ad1e8dcd093d83dde9d772dea1d',
    ('weekend-parenting', 'Navnidhi'): 'e9da9f26ff7004a5a8c28305e1b330103bedd2cb11e72eb3a49d2165d519181f',
    ('podcast-studio', 'Vimal'): 'a15bce14d92120fc6c0bd932be0061e9b4ebf0cd1ba8163d28931129dc081196',
    ('podcast-studio', 'Navnidhi'): 'b5ff56096df8239fc1bbe4ab4592e9e890f39020d3153e9a170ce235aae61ece',
}


def known(look):
    return isinstance(look, str) and look in LOOKS


def label(look):
    media.check(known(look), 'Choose a studio look.')
    return LOOKS[look]


@lru_cache(maxsize=48)
def _matches(path, expected, size, mtime_ns, ctime_ns):
    # UI inventory only. Generation always verifies the bytes again in portrait().
    return hashlib.sha256(path.read_bytes()).hexdigest() == expected


def available(look):
    try:
        for speaker in ('Vimal', 'Navnidhi'):
            path = media.MEDIA / filename(look, speaker)
            stat = path.stat()
            if not _matches(path, digest(look, speaker), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns):
                return False
    except (OSError, ValueError):
        return False
    return True


def digest(look, speaker):
    media.check(known(look) and isinstance(speaker, str)
                and (look, speaker) in _PORTRAITS, 'Choose an approved look for Vimal and Navnidhi.')
    return _PORTRAITS[look, speaker]


def filename(look, speaker):
    digest(look, speaker)
    return f'studio-{look}-{speaker.lower()}.png'


def identity(look, speaker):
    return dict(studioLook=look, sha256=digest(look, speaker))


def portrait(look, speaker):
    """Read and verify the very bytes that will be uploaded, before speech is billed."""
    path = media.MEDIA / filename(look, speaker)
    message = f'Restore the approved {label(look)} portrait for {speaker} before recording.'
    try:
        image = path.read_bytes()
    except OSError:
        raise ValueError(message) from None
    media.check(hashlib.sha256(image).hexdigest() == digest(look, speaker), message)
    return image


def apply_look(project, look):
    """Retain a studio choice on recuts and leave pre-studio episodes unchanged."""
    if look is None:
        look = project.get('studioLook')
    if look is None:
        return project
    from providers import clear_take, performance
    for speaker in {turn['speaker'] for turn in project['turns']}:
        portrait(look, speaker)
    for turn in project['turns']:
        if turn.get('studioLook') != look:
            clear_take(turn)
        turn['studioLook'] = look
        turn['performance'] = performance(turn)
    project['studioLook'] = look
    return project
