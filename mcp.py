import json, time, urllib.parse, urllib.request
from pathlib import Path

from vault import load, save
URLS = {'heygen': 'https://mcp.heygen.com/mcp/v1/', 'magnific': 'https://mcp.magnific.com'}
UA = {'User-Agent': 'python-httpx/0.27.0'}  # urllib's default UA is blocked (403) by the auth WAF
TOKEN_URLS = {'heygen': 'https://api2.heygen.com/v1/oauth/token',
              'magnific': 'https://auth.magnific.com/realms/mcp/protocol/openid-connect/token'}


def refresh(provider):
    tf = provider+'.tokens'
    tokens = load(tf)
    if tokens.get('_exp', 0) > time.time() + 120:
        return tokens['access_token']
    client_id = load(provider+'.client')['client_id']
    data = urllib.parse.urlencode({'grant_type': 'refresh_token', 'client_id': client_id,
                                   'refresh_token': tokens['refresh_token']}).encode()
    with urllib.request.urlopen(urllib.request.Request(TOKEN_URLS[provider], data=data, headers=UA), timeout=30) as r:
        tokens.update(json.loads(r.read().decode()))
    if tokens.get('expires_in'):
        tokens['_exp'] = int(time.time() + tokens['expires_in'])
    save(tf,tokens)
    return tokens['access_token']


def call(provider, method, params):
    url, token, session = URLS[provider], refresh(provider), {}

    def request(name, arguments, request_id=None):
        body = {'jsonrpc': '2.0', 'method': name, 'params': arguments}
        if request_id is not None:
            body['id'] = request_id
        headers = {'Authorization': 'Bearer ' + token, 'Accept': 'application/json, text/event-stream',
                   'Content-Type': 'application/json', **UA, **session}
        with urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers), timeout=180) as r:
            if r.headers.get('mcp-session-id'):
                session['mcp-session-id'] = r.headers['mcp-session-id']
            text = r.read().decode()
            if not text:
                return {}
            if 'text/event-stream' in (r.headers.get('content-type') or ''):
                msgs = [json.loads(line[5:]) for line in text.splitlines() if line.startswith('data:')]
                return next((m for m in msgs if m.get('id') == request_id), {})
            return json.loads(text)

    request('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 'parentology-local', 'version': '1'}}, 1)
    request('notifications/initialized', {})
    result = request(method, params, 2)
    if 'error' in result:
        raise RuntimeError(result['error'])
    return result['result']
