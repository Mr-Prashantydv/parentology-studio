"""Single-owner deployment behind an HTTPS proxy or an explicit private SSH tunnel."""
import argparse
import getpass
import os
from pathlib import Path
import sys
import warnings
from waitress import serve

from owner_auth import Owner, TUNNEL, origin

ROOT = Path(__file__).resolve().parent
PORT = 17946


def configure(owner, rotate):
    if not sys.stdin.isatty():
        raise ValueError('Use an interactive terminal on the host. No passwords are read from arguments or files.')
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        password = getpass.getpass('New owner password (at least 15 characters) ')
        if password != getpass.getpass('Repeat password '):
            raise ValueError('The passwords did not match.')
    owner.set_password(password, rotate=rotate)
    print('Password set for owner. Previous sessions revoked.')


def keep_private_tunnel(app, owner):
    """Dispatch the fixed SSH origin separately, sharing the owner and job queue."""
    from server import create_app
    local = create_app(owner, TUNNEL)
    https = app.wsgi_app

    def dispatch(environ, start_response):
        if (environ.get('REMOTE_ADDR') == '127.0.0.1'
                and environ.get('wsgi.url_scheme') == 'http'
                and environ.get('HTTP_HOST') == TUNNEL
                and not environ.get('HTTP_X_FORWARDED_PROTO')):
            return local(environ, start_response)
        return https(environ, start_response)

    app.wsgi_app = dispatch


def application(owner, site):
    from server import create_app
    from media import NODE, FF, PROBE
    for binary in (NODE, FF, PROBE):
        if not binary.is_file() or not os.access(binary, os.X_OK):
            raise RuntimeError('Missing executable '+str(binary))
    for file in ['dist/index.html','templates/signin.html','src/render.jsx','render.cjs',
                 'src/signature/fonts/anton.woff2','src/signature/fonts/fraunces.woff2',
                 'src/signature/fonts/dm-sans.woff2','render_signature.mjs','export_notes.cjs',
                 'src/signature/draw.mjs','src/signature/narration.mjs','src/signature/kitchen.mjs',
                 'src/signature/picture.mjs','studioLooks.json','studio_looks.py','script_brief.py']:
        if not (ROOT / file).is_file():
            raise RuntimeError('Missing service dependency '+file)
    import re
    assets = re.findall(r'(?:src|href)="/(assets/[^"]+)"', (ROOT/'dist/index.html').read_text(encoding='utf8'))
    if not assets or not all((ROOT/'dist'/name).is_file() for name in assets):
        raise RuntimeError('Rebuild the editor. Its compiled files are missing.')
    app = create_app(owner, site)
    if site != TUNNEL and os.environ.get('STUDIO_KEEP_TUNNEL') == '1':
        keep_private_tunnel(app, owner)
    return app


def main():
    import models
    models.limit_environment()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['init','rotate','check','serve','connections','connect-heygen','connect-magnific'])
    args = parser.parse_args()
    if args.operation=='connections':
        from studio_setup import connections
        return connections()
    if args.operation.startswith('connect-'):
        from studio_setup import sign_in
        return sign_in(args.operation.split('-',1)[1])
    account = Owner(ROOT / 'data' / 'owner.sqlite3')
    if args.operation in ('init','rotate'):
        return configure(account, args.operation=='rotate')
    site = os.environ.get('STUDIO_DOMAIN','').strip().lower()
    app = application(account, site)
    if args.operation=='check':
        client = app.test_client()
        url = origin(site)
        checks = [('/healthz',200),('/signin',200),('/',303),('/api/state',401),('/api/sessions',401),
                  ('/media/check.mp4',401),('/media/voice-'+'0'*24+'.m4a',401),
                  ('/exports/'+'0'*16+'.mp4',401),('/exports/'+'0'*16+'.srt',401),('/exports/'+'0'*16+'.csv',401)]
        for path, expected in checks:
            if client.get(path,base_url=url).status_code != expected:
                raise RuntimeError('Access check failed for '+path)
        if site != TUNNEL and os.environ.get('STUDIO_KEEP_TUNNEL') == '1':
            if client.get('/api/state',base_url=origin(TUNNEL)).status_code != 401:
                raise RuntimeError('Private tunnel access check failed.')
        print('Owner and application checks passed. Public DNS and TLS have not been tested.')
        from studio_setup import media_inventory
        media_inventory()
        return
    from server import pipeline
    pipeline.recover()
    proxy = {} if site == TUNNEL else dict(trusted_proxy='127.0.0.1', trusted_proxy_headers={'x-forwarded-proto'})
    serve(app, host='127.0.0.1', port=PORT, threads=8, **proxy, clear_untrusted_proxy_headers=True,
          max_request_body_size=360*1024**2, channel_timeout=180)


if __name__=='__main__':
    try:
        main()
    except (ValueError, RuntimeError, getpass.GetPassWarning) as error:
        raise SystemExit(str(error))

