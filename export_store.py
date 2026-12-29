"""Owner-only export management. Call under production.mutex, like project saves."""
from collections import defaultdict
from contextlib import ExitStack
from copy import deepcopy
import re
import stat
import time

from media import check, read, write


_ID = re.compile(r'[0-9a-f]{16}')
_PROJECT = re.compile(r'[a-z0-9]{1,32}')
_FILES = {'mp4': 'url', 'srt': 'subtitles', 'csv': 'shots'}


def _folder(path):
    # The hosted installation links data/ to a private volume. Its individual
    # projects, production and exports directories must never redirect elsewhere.
    info = path.lstat()
    check(stat.S_ISDIR(info.st_mode) and not _redirect(info), 'Check the studio storage folders.')


def _redirect(info):
    return hasattr(info, 'st_file_attributes') and info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT


def _regular(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    check(stat.S_ISREG(info.st_mode) and not _redirect(info) and info.st_nlink == 1,
          'A linked or invalid file cannot be managed here.')
    return info


def downloadable(exports, name):
    if not isinstance(name, str) or not re.fullmatch(r'[a-f0-9]{16}\.(?:mp4|srt|csv)', name):
        return False
    try:
        _folder(exports)
        return _regular(exports / name) is not None
    except (ValueError, OSError):
        return False


def _project(projects, key):
    check(isinstance(key, str) and _PROJECT.fullmatch(key), 'Invalid project.')
    _folder(projects)
    path = projects / (key + '.json')
    saved = read(path) if _regular(path) else {}
    check(not saved or saved.get('id') == key, 'Project record does not match.')
    return path, saved


def merge_saved(project, projects):
    """An editor save can edit metrics, but never add, retarget or lose files."""
    _, saved = _project(projects, project['id'])
    changes = {x['id']: x['insights'] for x in project.get('exports', [])
               if isinstance(x.get('id'), str) and 'insights' in x}
    if 'exports' in project or 'exports' in saved:
        project['exports'] = saved.get('exports', [])
        for item in project['exports']:
            if item.get('id') in changes:
                item['insights'] = changes[item['id']]


def _files(folder, item):
    key = item.get('id')
    check(isinstance(key, str) and _ID.fullmatch(key), 'Invalid export ID.')
    files = {}
    for ext, field in _FILES.items():
        name = key + '.' + ext
        # Stored URLs may corroborate a filename, never supply it.
        check((field not in item and ext != 'mp4') or item.get(field) == '/exports/' + name,
              'Export record does not match the file.')
        info = _regular(folder / name)
        if info:
            files[ext] = info
    check('mp4' in files, 'This video is no longer available.')
    return files


def record_manual(project_id, result, projects, exports):
    """Save an editor render even if its browser goes away before polling."""
    path, project = _project(projects, project_id)
    check(project, 'Save the project before exporting.')
    _folder(exports)
    _files(exports, result)
    result.setdefault('created', time.time())
    project.setdefault('exports', []).insert(0, result)
    write(path, project)


def _records(folder):
    _folder(folder)
    for path in folder.iterdir():
        if path.suffix == '.json' and _regular(path):
            doc = read(path)
            check(isinstance(doc, dict) and doc.get('id') == path.stem, 'Check the studio records.')
            yield path, doc


def _references(item):
    """Even a legacy row with a mismatched key can still link to another video."""
    if isinstance(item, dict):
        key = item.get('id')
        if isinstance(key, str) and _ID.fullmatch(key):
            yield key
        for ext, field in _FILES.items():
            value = item.get(field)
            if isinstance(value, str):
                match = re.fullmatch(r'/exports/([0-9a-f]{16})\.' + ext, value)
                if match:
                    yield match[1]


def _snapshot(projects, exports, runs, jobs, target=None):
    """Require a unique project claim and no other project or unfinished run."""
    _folder(exports)
    owners = defaultdict(set)
    active = set()
    candidates = {}
    affected = []
    for path, project in _records(projects):
        owner = project['id']
        for item in project.get('exports', []):
            for key in _references(item):
                owners[key].add(owner)
                if key == item.get('id') and _PROJECT.fullmatch(owner) and (not target or key == target):
                    candidates[key] = path, project, item
    for path, run in _records(runs):
        owner = run['project']
        if run.get('status') not in ('done', 'cancelled'):
            active.add(owner)
        references = [run.get('output'), *(run.get('outputs') or []),
                      *((run.get('draft') or {}).get('exports') or [])]
        ids = {key for out in references for key in _references(out)}
        if isinstance(run.get('version'), str):
            ids.add(run['version'])
        for key in ids:
            owners[key].add(owner)
        if target and target in ids:
            affected.append((path, run))
    for key, job in jobs.copy().items():
        if job.get('op') == 'export':
            owners[key].add(job.get('project'))
            if job.get('status') == 'busy':
                active.add(job.get('project'))
    for key, (path, project, item) in candidates.items():
        if len(owners[key]) != 1:
            continue
        try:
            files = _files(exports, item)
        except (ValueError, FileNotFoundError):
            continue
        yield path, project, item, files, affected, project['id'] in active


def _number(value, fallback=0):
    return value if type(value) in (int, float) and 0 <= value < 1e12 else fallback


def listing(projects, exports, runs, jobs):
    items = []
    for _, project, out, files, _, locked in _snapshot(projects, exports, runs, jobs):
        items.append(dict(id=out['id'], project=project['id'], title=project.get('title') or 'Untitled',
                          created=_number(out.get('created'), files['mp4'].st_mtime),
                          duration=_number(out.get('duration')), quality=out.get('quality', ''),
                          opening=out.get('opening', ''), bytes=sum(f.st_size for f in files.values()),
                          files=list(files), locked=locked))
    items.sort(key=lambda i: i['created'], reverse=True)
    return dict(items=items, bytes=sum(i['bytes'] for i in items))


def _without(items, key, pair):
    kept = [item for item in items if item.get('id') != key]
    for other in kept:
        if pair and other.get('pair') == pair:
            other.pop('pair')
            other.pop('openerSeconds', None)
    return kept


def _clean_run(run, key, pair):
    draft = run.get('draft') or {}
    if 'exports' in draft:
        draft['exports'] = _without(draft['exports'], key, pair)
    outputs = run.get('outputs') or ([run['output']] if run.get('output') else [])
    if run.get('version') != key and not any(item.get('id') == key for item in outputs):
        return
    kept = _without(outputs, key, pair)
    run.pop('outputs', None)
    run['compareOpenings'] = False
    if kept:
        run.update(output=kept[0], version=kept[0]['id'])
    else:
        run.pop('output', None)
        run.pop('version', None)
        run.update(status='cancelled', message='Export deleted. Your project is still editable.')


def remove(identifier, body, projects, exports, runs, jobs):
    check(isinstance(identifier, str) and _ID.fullmatch(identifier), 'Invalid export ID.')
    check(isinstance(body, dict) and set(body) == {'confirmed', 'project'}
          and body['confirmed'] is True and isinstance(body['project'], str)
          and _PROJECT.fullmatch(body['project']), 'Confirm the video and project before deleting.')
    try:
        found = next(_snapshot(projects, exports, runs, jobs, identifier), None)
        check(found and found[1]['id'] == body['project'],
              'Video unavailable, shared or still being edited. Refresh the list and try again.')
        path, project, item, files, affected, locked = found
        check(not locked, 'Finish or stop the current production before deleting the video.')
        pair = item.get('pair')
        edited = deepcopy(project)
        edited['exports'] = _without(edited['exports'], identifier, pair)
        updates = [(path, project, edited)]
        for source, run in affected:
            changed = deepcopy(run)
            _clean_run(changed, identifier, pair)
            updates.append((source, run, changed))
        # Commit by unlinking the MP4 last. Restore the small sidecars and
        # original records on a failed save or a locked video, without needing
        # enough free space for a second copy of the actual movie.
        with ExitStack() as rollback:
            for source, before, after in updates:
                write(source, after)
                rollback.callback(write, source, before)
            for ext in ('srt', 'csv', 'mp4'):
                if ext not in files:
                    continue
                source = exports / (identifier + '.' + ext)
                check(_regular(source) == files[ext], 'The export changed. Please refresh.')
                if ext != 'mp4':
                    data = source.read_bytes()
                source.unlink()
                if ext != 'mp4':
                    rollback.callback(source.write_bytes, data)
            rollback.pop_all()
    except OSError:
        raise ValueError('Could not delete the export. Close any open downloads and try again.') from None
    if jobs.get(identifier, {}).get('op') == 'export':
        jobs.pop(identifier)
    return dict(deleted=identifier, freed=sum(f.st_size for f in files.values()))
