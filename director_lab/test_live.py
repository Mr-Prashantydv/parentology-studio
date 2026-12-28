"""Offline checks. The CLI process and even the login check are simulated."""
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
import json
from . import live_test as trial


class LiveLimits(TestCase):
    def test_approval_and_reuse_gate(self):
        with TemporaryDirectory() as folder,patch.object(trial.models,'status',return_value='ChatGPT login') as status, \
             patch.object(trial,'run') as runner:
            for flag in (False,1,'yes'):
                with self.assertRaises(ValueError):trial.live(approved=flag,directory=Path(folder))
            status.assert_not_called()
            with self.assertRaises(FileExistsError):trial.live(approved=True,directory=Path(folder))
            runner.assert_not_called()

    def test_missing_login_cannot_launch(self):
        with TemporaryDirectory() as folder,patch.object(trial.models,'status',return_value='Sign in'), \
             patch.object(trial.subprocess,'run') as call:
            with self.assertRaises(ValueError):
                trial.transport_for(Path(folder))('codex','sample',web=False,model='')
            call.assert_not_called()

    def test_two_separate_scopes_and_no_repeat(self):
        def fake(args,**kwargs):
            self.assertIn('forced_login_method="chatgpt"',args)
            self.assertIn('features.shell_tool=false',args)
            self.assertIn('--ignore-user-config',args)
            self.assertIn('read-only',args)
            self.assertNotIn('OPENAI_API_KEY',kwargs['env'])
            self.assertEqual('--search' in args,'web_search="live"' in args)
            events=['agent_message']
            if '--search' in args:events.append('web_search')
            for item in events:
                msg=dict(type='item.completed',item={'type':item})
                kwargs['stdout'].write((json.dumps(msg)+'\n').encode())
            Path(args[args.index('-o')+1]).write_text('{}',encoding='utf8')
            return SimpleNamespace(returncode=0)
        with TemporaryDirectory() as folder,patch.object(trial.models,'status',return_value='ChatGPT login'), \
             patch.object(trial.subprocess,'run',side_effect=fake) as call:
            send=trial.transport_for(Path(folder))
            for web in (False,True):
                self.assertEqual(send('codex','sample',web=web,model=''),'{}')
                with self.assertRaises(FileExistsError):send('codex','sample',web=web,model='')
            self.assertEqual(call.call_count,2)

