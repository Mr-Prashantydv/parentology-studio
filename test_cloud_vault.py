"""Offline storage checks using disposable keys only."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
import vault


class Storage(TestCase):
    def test_rejects_other_credentials(self):
        for key in ('../other', 'codex.tokens', 'claude.tokens', 'openai.key'):
            with self.assertRaises(ValueError):
                vault.save(key, {})

    @skipUnless(os.name == 'posix', 'Linux service only')
    def test_isolated_key_required(self):
        from cryptography.fernet import Fernet
        with TemporaryDirectory() as folder:
            key=Path(folder)/'key'
            store=Path(folder)/'private'
            with patch.object(vault,'KEY_PATH',key), patch.object(vault,'vault',store):
                name='heygen.tokens'
                item={'test':'private-placeholder'}
                with self.assertRaises(FileNotFoundError):
                    vault.save(name,item)
                key.write_bytes(Fernet.generate_key())
                key.chmod(0o644)
                with self.assertRaises(ValueError):
                    vault.save(name,item)
                key.chmod(0o640)
                vault.save(name,item)
                self.assertEqual(item,vault.load(name))
                self.assertEqual((store/name).stat().st_mode & 0o777,0o600)
                self.assertNotIn(b'private-placeholder',(store/name).read_bytes())
                key.write_bytes(Fernet.generate_key())
                with self.assertRaises(ValueError):
                    vault.load(name)
