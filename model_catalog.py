"""Read the subscription CLIs' local model menus without opening a session."""
import json
import re
from pathlib import Path

from models import require_plan


# Public model names for fresh installs and hosts where the CLI runs headless.
# Never merge these with a subscription menu that may intentionally omit models.
_CLAUDE = (
    ('claude-opus-5-6', 'Opus 5.6'), ('claude-fable-5-2', 'Fable 5.2'),
    ('claude-sonnet-5-6', 'Sonnet 5.6'), ('claude-haiku-5-5', 'Haiku 5.5'),
    ('claude-opus-5-5', 'Opus 5.5'), ('claude-sonnet-5-5', 'Sonnet 5.5'),
    ('claude-fable-5-1', 'Fable 5.1'), ('claude-haiku-4-5-20251001', 'Haiku 4.5'),
    ('claude-sonnet-5', 'Sonnet 5'), ('claude-opus-5', 'Opus 5'),
    ('claude-fable-5', 'Fable 5'), ('claude-opus-4-8', 'Opus 4.8'),
    ('claude-opus-4-7', 'Opus 4.7'), ('claude-opus-4-6', 'Opus 4.6'),
)
_CODEX = ('gpt-6.3-astra', 'gpt-6.2-astra', 'gpt-6.2-sol', 'gpt-6.1-terra',
          'gpt-6.1-sol', 'gpt-6-astra', 'gpt-6-sol', 'gpt-6-luna', 'gpt-5.6-luna')


def _read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        return {}
    data = json.loads(path.read_bytes())
    return data if isinstance(data, dict) else {}


def _choices(rows, provider):
    choices = {}
    if not isinstance(rows, list):
        return []
    for row in rows:
        if not isinstance(row, dict):
            continue
        if provider == 'codex':
            if row.get('visibility') != 'list':
                continue
            key, name = row.get('slug'), row.get('display_name')
        else:
            if row.get('section') not in ('main', 'overflow') or row.get('hidden'):
                continue
            key, name = row.get('id'), row.get('name')
        if not isinstance(key, str) or not re.fullmatch(r'[a-zA-Z0-9][\w.-]{0,90}', key):
            continue
        if not isinstance(name, str) or not name.strip() or len(name) > 96 or not name.isprintable():
            name = key
        choices.setdefault(key, dict(id=key, name=name))
    return list(choices.values())


def listing(provider):
    require_plan(provider)
    home = Path.home()
    try:
        if provider == 'codex':
            entries = _read(home / '.codex' / 'models_cache.json')
            models = _choices(entries.get('models'), provider)
            if models:
                return dict(source='cli', models=models)
        else:
            folder = home / '.claude' / 'cache' / 'model-catalog'
            for path in sorted(folder.glob('*-cc.json'), key=lambda p: p.stat().st_mtime, reverse=True):
                try:
                    catalog = _read(path)['catalog']
                    if catalog['surface'] != 'cc':
                        continue
                    models = _choices(catalog['config']['models'], provider)
                    if models:
                        return dict(source='cli', models=models)
                except (KeyError, TypeError, OSError, ValueError):
                    continue
    except (OSError, ValueError):
        pass
    pairs = _CLAUDE if provider == 'claude' else [(key, key.title().replace('Gpt-', 'GPT-')) for key in _CODEX]
    return dict(source='fallback', models=[dict(id=key, name=name) for key, name in pairs])
