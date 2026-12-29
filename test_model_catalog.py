import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import model_catalog


class ModelCatalog(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for guard in (patch.object(Path, 'home', return_value=self.root),
                      patch('subprocess.run', side_effect=AssertionError('Unexpected CLI session'))):
            guard.start()
            self.addCleanup(guard.stop)

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding='utf8')

    def test_codex_only_shows_listed_choices(self):
        self.write('.codex/models_cache.json', dict(secret='private', models=[
            dict(slug='one', display_name='One', visibility='list', instructions='private'),
            dict(slug='one', display_name='Duplicate', visibility='list'),
            dict(slug='two', visibility='hide'), dict(slug='-three', visibility='list'),
            dict(slug='four', visibility='list')]))
        self.assertEqual(model_catalog.listing('codex'), dict(source='cli', models=[
            dict(id='one', name='One'), dict(id='four', name='four')]))

    def test_claude_both_sections_and_no_background_agents(self):
        folder = '.claude/cache/model-catalog/'
        self.write(folder+'account-cc.json', dict(catalog=dict(surface='cc', config=dict(models=[
            dict(id='claude-a', name='A', section='main', description='private'),
            dict(id='claude-b', name='B', section='overflow'),
            dict(id='retired', section='deprecated'), dict(id='internal', section='main', hidden=True)]))))
        self.write(folder+'account-ccd.json', dict(catalog=dict(surface='cc', config=dict(models=[
            dict(id='desktop', section='main')]))))
        self.write(folder+'broken-cc.json', dict(catalog=None))
        self.assertEqual(model_catalog.listing('claude'), dict(source='cli', models=[
            dict(id='claude-a', name='A'), dict(id='claude-b', name='B')]))

    def test_fresh_or_incomplete_catalog_uses_labeled_choices(self):
        self.write('.codex/models_cache.json', dict(models=None))
        for provider in ('claude', 'codex'):
            result = model_catalog.listing(provider)
            self.assertEqual(result['source'], 'fallback')
            self.assertGreater(len(result['models']), 1)
        with self.assertRaises(ValueError):
            model_catalog.listing('other')
