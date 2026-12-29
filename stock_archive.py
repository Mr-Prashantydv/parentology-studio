"""Offline importer for an existing Magnific broll folder.

Run python stock_archive.py PATH_TO_BROLL [--notes notes.json]. The folder must
contain picks.json (slug -> {id, title}), media/broll-<slug>.mp4 and optionally
pairs.txt (space-separated slug=id confirmations). Editorial notes can override
title, tags, inPoint, focusX and focusY by numeric stock ID. No provider access
or rights clearance is implied. Keep data/ private.
"""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from media import DATA, MEDIA, check, ff, probe, read, write

MANIFEST = DATA / 'magnific-archive.json'


def _records():
    if not MANIFEST.is_file():
        return []
    return [a for a in read(MANIFEST)
            if isinstance(a, dict) and a.get('source') == 'Magnific'
            and re.fullmatch(r'magnific-\d+-[a-f0-9]{16}\.mp4', a.get('file', ''))
            and a.get('thumb') == a['file'][:-4] + '.thumb.jpg']


def entries():
    """Return ready-to-use clips, leaving the regular media library untouched."""
    return [a for a in _records() if (MEDIA / a['file']).is_file() and (MEDIA / a['thumb']).is_file()]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def ingest(folder, notes=None):
    """Add validated media without modifying files referenced by existing cuts."""
    folder = Path(folder).resolve()
    picks = read(folder / 'picks.json')
    check(isinstance(picks, dict) and picks
          and all(isinstance(pick, dict) and 'id' in pick for pick in picks.values()), 'Invalid stock picks.')
    proof = folder / 'pairs.txt'
    if proof.is_file():
        expected = [f'{slug}={item["id"]}' for slug, item in picks.items()]
        check(sorted(proof.read_text(encoding='utf-8-sig').split()) == sorted(expected),
              'Stock IDs do not agree with pairs.txt.')
    current = {item['stockId']: item for item in _records()}
    seen = set()
    for slug, pick in picks.items():
        stock = str(pick.get('id', ''))
        check(re.fullmatch(r'[a-zA-Z0-9_-]{1,100}', slug) and re.fullmatch(r'[1-9][0-9]{0,19}', stock),
              'Invalid clip name or stock ID.')
        check(stock not in seen, 'A stock ID occurs more than once.')
        seen.add(stock)
        src = (folder / 'media' / f'broll-{slug}.mp4').resolve()
        check(src.is_relative_to(folder) and src.is_file(), f'Missing local footage for {slug}.')
        sha = digest(src)
        previous = current.get(stock, {})
        if previous.get('sha256') != sha:
            previous = {}
        edit = {**previous, **(notes or {}).get(stock, {})}
        title = edit.get('title') or pick.get('title')
        tags = edit.get('tags', [])
        check(isinstance(title, str) and title.strip(), f'Add a descriptive title for {slug}.')
        check(isinstance(tags, list) and all(isinstance(t, str) for t in tags), 'Invalid stock tags.')
        info = probe(src)
        v = next((s for s in info['streams'] if s['codec_type'] == 'video'), None)
        check(v and v['width'] > 0 and v['height'] > 0, f'No video track in {slug}.')
        duration = float(v.get('duration', info['format']['duration']))
        x, y = (float(edit.get(key, .5)) for key in ('focusX', 'focusY'))
        start = float(edit.get('inPoint', 0))
        check(0 <= x <= 1 and 0 <= y <= 1 and .4 <= duration <= 900 and 0 <= start <= duration-.35,
              f'Invalid framing or timing for {slug}.')
        key = hashlib.sha256(f'Magnific:{stock}'.encode()).hexdigest()[:16]
        target = MEDIA / f'magnific-{stock}-{sha[:16]}.mp4'
        thumb = target.with_suffix('.thumb.jpg')
        if target.exists():
            check(digest(target) == sha, f'The existing copy of {slug} has changed.')
        if not target.exists() or not thumb.is_file() or previous.get('inPoint') != start:
            with TemporaryDirectory(dir=MEDIA) as tmp:
                frame = Path(tmp) / thumb.name
                ff(['-ss', str(min(duration-.15, start+.6)), '-i', src, '-frames:v', '1',
                    '-vf', 'scale=270:480:force_original_aspect_ratio=increase,crop=270:480', frame])
                check(frame.exists() and frame.stat().st_size, f'No thumbnail for {slug}.')
                if not target.exists():
                    copy = Path(tmp) / target.name
                    shutil.copyfile(src, copy)
                    check(digest(copy) == sha, f'Local footage changed during import of {slug}.')
                    copy.replace(target)
                frame.replace(thumb)
        current[stock] = dict(id=key, source='Magnific', stockId=stock, title=title.strip(),
                              tags=tags, file=target.name, kind='video', duration=duration,
                              thumb=thumb.name, width=v['width'], height=v['height'],
                              focusX=x, focusY=y, inPoint=start, sha256=sha)
    items = list(current.values())
    if not MANIFEST.is_file() or read(MANIFEST) != items:
        write(MANIFEST, items)
    return entries()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--notes', type=Path)
    args = parser.parse_args()
    saved = ingest(args.folder, read(args.notes) if args.notes else None)
    print(f'{len(saved)} archived Magnific clips ready locally.')
