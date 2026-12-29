"""Offline tests of the two approved sign-in methods. No CLI or API is contacted."""
import json
import os
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import models
import providers
import server


class Subscriptions(TestCase):
    def test_reject_retired_providers_on_desktop_and_in_worker(self):
        client=server.app.test_client()
        def post(path,body):
            return client.post('/api/'+path,base_url=server.ORIGIN,json=body,
                               headers={'Origin':server.ORIGIN,'X-Studio':'1'})
        with patch.object(server.workers,'submit') as jobs, patch.object(models,'runcli') as cli, \
                patch.object(models,'request') as api, patch.object(providers,'request') as media:
            for name in ['openai','anthropic','other',[],None]:
                for op in ['research','revise']:
                    self.assertEqual(post('jobs',dict(provider=name,op=op,confirmed=True)).status_code,400)
                self.assertEqual(post('productions',dict(provider=name,script='Vimal: Hi')).status_code,400)
                with self.assertRaises(ValueError):models.ask(name,'test')
                with self.assertRaises(ValueError):models.agent_request({'provider':name},'test',False)
            item=dict(source='Generated',kind='image',title='test')
            self.assertEqual(post('jobs',dict(op='import',confirmed=True,item=item)).status_code,400)
            with self.assertRaises(ValueError):providers.import_asset(item)
            for call in (jobs,cli,api,media):call.assert_not_called()

    def test_only_signin_types_no_account_details(self):
        with patch.object(models,'status',return_value='Sign in with your plan'), \
                patch.object(server.vault,'load',return_value={'access_token':'sensitive'}):
            response=server.app.test_client().get('/api/providers',base_url=server.ORIGIN)
            self.assertEqual(set(response.json),{'codex','claude','magnific','heygen'})
            self.assertNotIn(b'sensitive',response.data)

    def test_reject_key_or_unknown_auth_before_prompt(self):
        for name,out in [('codex','Logged in using an API key'),
                         ('claude',json.dumps(dict(loggedIn=True,authMethod='api_key',apiProvider='firstParty'))),
                         ('claude',json.dumps(dict(loggedIn=True,authMethod='claude.ai',apiProvider='other')))]:
            with patch.object(models,'runcli',return_value=SimpleNamespace(returncode=0,stdout=out,stderr='')) as cli:
                with self.assertRaises(ValueError):models.ask(name,'private script')
                self.assertEqual(cli.call_count,1)
                self.assertNotIn('private script',str(cli.call_args))

    def test_subprocess_environment_and_signin_checks(self):
        keys=dict(OPENAI_API_KEY='sample',ANTHROPIC_API_KEY='sample',CLAUDE_CODE_OAUTH_TOKEN='sample',
                  CODEX_API_KEY='sample',JJW_ANTHROPIC_API_KEY='sample',ANTHROPIC_BASE_URL='example')
        with patch.dict(os.environ,keys),patch.object(models.sp,'run') as run:
            for name in ('codex','claude'):
                auth='Logged in using ChatGPT' if name=='codex' else json.dumps(
                    dict(loggedIn=True,authMethod='claude.ai',apiProvider='firstParty'))
                run.side_effect=[SimpleNamespace(stdout=auth,stderr='',returncode=0),
                                 SimpleNamespace(stdout='result',returncode=0)]
                self.assertEqual(models.ask(name,'test'),'result')
                self.assertEqual(len(run.call_args_list),2)
                for call in run.call_args_list:
                    self.assertFalse(keys.keys() & call.kwargs['env'].keys())
                args=run.call_args.args[0]
                self.assertIn('forced_login_method="chatgpt"' if name=='codex' else '--safe-mode',args)
                self.assertIn('--ignore-user-config' if name=='codex' else '--setting-sources',args)
                run.reset_mock()
            models.limit_environment()
            self.assertFalse(keys.keys() & os.environ.keys())
