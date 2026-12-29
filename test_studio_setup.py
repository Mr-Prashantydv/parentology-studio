from unittest import TestCase
from unittest.mock import patch
import studio_setup as setup


class StudioSetup(TestCase):
    def test_public_registration_only(self):
        fields=dict(client_id='demo',scope='stock',redirect_uris=[setup.REDIRECT],
                    token_endpoint_auth_method='none',registration_access_token='sensitive')
        self.assertEqual(setup.public_client(fields),dict(client_id='demo',scope='stock',redirect_uris=[setup.REDIRECT]))
        for invalid in (dict(client_secret='value'),dict(redirect_uris=['https://example.org']),
                        dict(token_endpoint_auth_method='client_secret_basic')):
            with self.assertRaises(ValueError):
                setup.public_client({**fields,**invalid})

    def test_only_presenter_preset_fields(self):
        rows={n[0]:dict(name=n,look='portrait',voice='voice',speed=1,motion='nod',extra='private') for n in ('Vimal','Navnidhi')}
        self.assertEqual(set(setup.presenter_settings(rows)['V']),{'name','look','voice','speed','motion'})
        with self.assertRaises(ValueError):setup.presenter_settings({})

    def test_sign_in_preserves_existing_client(self):
        fields=dict(client_id='demo',scope='stock',redirect_uris=[setup.REDIRECT])
        with patch('vault.load',return_value=fields),patch('connect.authorize',return_value='ok') as auth,patch('builtins.print'):
            setup.sign_in('magnific')
            self.assertIsNone(auth.call_args.kwargs['client'])
