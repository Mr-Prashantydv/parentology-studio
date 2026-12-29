"""Local OAuth redirect for the existing Parentology media clients."""
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.parse import urlsplit,parse_qs,urlencode
import hashlib,base64,secrets,webbrowser,time,json,os,sys
from urllib.request import urlopen, Request
from vault import load,save
from mcp import UA,TOKEN_URLS

def authorize(provider,update,*,client=None):
    if provider not in TOKEN_URLS:raise ValueError('Unknown media service.')
    first_setup=client is not None
    if not first_setup:client=load(provider+'.client')
    redirect='http://127.0.0.1/callback'
    if redirect not in client['redirect_uris']:raise ValueError('Local callback unavailable.')
    verifier=secrets.token_urlsafe(64)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    state=secrets.token_urlsafe(24)
    endpoint=TOKEN_URLS[provider].rsplit('/',1)[0]+('/authorize' if provider=='heygen' else '/auth')
    params=dict(client_id=client['client_id'],redirect_uri=redirect,scope=client['scope'],response_type='code',state=state,code_challenge=challenge,code_challenge_method='S256')
    result={}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            req=urlsplit(self.path)
            q=parse_qs(req.query)
            if req.path!='/callback' or q.get('state')!=[state]:
                self.send_error(404)
                return
            result['code']=q.get('code',[''])[0]
            self.send_response(200)
            self.send_header('Content-Type','text/plain')
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            self.wfile.write(b'Return to Parentology Studio to check the connection.')
        def log_message(self,*args):pass
    # The registration remains on the browser's port 80. SSH forwards it to this
    # unprivileged loopback port for the duration of the interactive sign-in only.
    remote=os.name=='posix' and os.environ.get('PARENTOLOGY_AUTH_TUNNEL')=='1'
    if remote and not sys.stdout.isatty():raise ValueError('Sign in from a private terminal.')
    with HTTPServer(('127.0.0.1',17948 if remote else 80),Handler) as server:
        update('Complete sign-in in your browser')
        server.timeout=2
        url=endpoint+'?'+urlencode(params)
        if remote:print('Open on the PC running the sign-in tunnel\n'+url,flush=True)
        else:webbrowser.open(url)
        deadline=time.time()+180
        while 'code' not in result and time.time()<deadline:server.handle_request()
    if not result.get('code'):raise ValueError('Authorization cancelled or timed out.')
    body=urlencode(dict(client_id=client['client_id'],redirect_uri=redirect,code=result['code'],code_verifier=verifier,grant_type='authorization_code')).encode()
    with urlopen(Request(TOKEN_URLS[provider],data=body,headers=UA),timeout=40) as response:data=json.load(response)
    if not data.get('access_token'):raise ValueError('Access was not granted.')
    data['_exp']=time.time()+data.get('expires_in',3600)
    if first_setup:save(provider+'.client',{k:client[k] for k in ('client_id','scope','redirect_uris')})
    save(provider+'.tokens',data)
    return 'Signed in'
