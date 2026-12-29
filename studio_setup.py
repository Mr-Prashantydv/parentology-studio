"""Host-side checks and fresh media sign-in. Invoked only from an owner terminal."""
import time
from media import DATA, MEDIA, check, read
import studio_looks

SERVICES = ('heygen', 'magnific')
REDIRECT = 'http://127.0.0.1/callback'


def public_client(record):
    """Keep only the public PKCE registration fields required by the local callback."""
    check(isinstance(record, dict) and not record.get('client_secret') and
          record.get('token_endpoint_auth_method','none')=='none' and
          isinstance(record.get('redirect_uris'),list) and REDIRECT in record['redirect_uris'] and
          all(isinstance(record.get(k),str) and record[k].strip() for k in ('client_id','scope')),
          'A compatible public media client with a local callback is required.')
    return dict(client_id=record['client_id'],scope=record['scope'],redirect_uris=[REDIRECT])


def presenter_settings(data):
    clean={}
    for who in ('Vimal','Navnidhi'):
        row=data.get(who[0],{}) if isinstance(data,dict) else {}
        check(isinstance(row,dict) and row.get('name')==who and
              all(isinstance(row.get(k),str) and row[k] for k in ('voice','look')) and
              isinstance(row.get('speed'),(int,float)) and isinstance(row.get('motion',''),str),
              'Check the presenter settings for '+who+'.')
        clean[who[0]]={k:row[k] for k in ('name','look','voice','speed','motion') if k in row}
    return clean


def media_inventory():
    available=[key for key in studio_looks.LOOKS if studio_looks.available(key)]
    print('Verified studio pairs:',len(available),'of',len(studio_looks.LOOKS))
    if not available:print('Recordings only. Install the private portraits to enable studio looks.')
    missing=sum(not (MEDIA/studio_looks.filename(k,who)).with_suffix('.thumb.jpg').is_file()
                for k in available for who in ('Vimal','Navnidhi'))
    if missing:print('Missing preview images:',missing)
    try:
        presenter_settings(read(DATA/'hosts.json'))
        check((DATA/'account.txt').read_text(encoding='utf8').strip(),'Missing HeyGen account.')
        print('HeyGen presenter settings present. Account and credits have not been checked.')
    except (OSError,ValueError):
        print('HeyGen presenter setup incomplete. Import recordings or finish setup before generating.')


def connections():
    import models, vault
    media_inventory()
    for key,name in models.PROVIDERS.items():
        print(name,models.status(key))
    for key in SERVICES:
        try:
            public_client(vault.load(key+'.client'))
            tokens=vault.load(key+'.tokens')
            state='Session saved' if tokens.get('_exp',0)>time.time() else 'Refresh needed'
        except (ValueError,OSError,TypeError,AttributeError):
            state='Sign in on the host'
        print('HeyGen' if key=='heygen' else 'Magnific',state)
    print('Local status only. No model requests, stock searches or generation.')


def sign_in(provider):
    import connect, vault
    check(provider in SERVICES,'Choose HeyGen or Magnific.')
    initial=None
    try:
        public_client(vault.load(provider+'.client'))
    except FileNotFoundError:
        path=DATA/'media-clients.json'
        check(path.is_file(),'Install the private public-client registration file first.')
        initial=public_client(read(path).get(provider))
    try:
        print(connect.authorize(provider,print,client=initial))
    except OSError:
        raise ValueError('Sign-in failed. Check that port 80 is free on this host and try again.') from None
