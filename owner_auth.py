"""Private single-owner authentication. No accounts in the build."""
from contextlib import contextmanager
import hashlib
import hmac
import re
import secrets
import sqlite3
import time

from flask import abort, g, jsonify, make_response, redirect, render_template, request
from werkzeug.security import generate_password_hash, check_password_hash

COOKIE = '__Host-parentology'
FORM = '__Host-parentology-signin'
IDLE = 60 * 60
LIFETIME = 12 * 60 * 60
LIMIT = 5
COOLDOWN = 300
HASH = 'scrypt:32768:8:3'
TUNNEL = 'parentology.localhost:17952'


def origin(site):
    # The only HTTP origin is a dedicated loopback name forwarded over SSH.
    return ('http://' if site == TUNNEL else 'https://') + site


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def equal(value, other):
    return bool(value and other and hmac.compare_digest(value.encode(), other.encode()))


class Owner:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def db(self, *, create=False):
        if not create and not self.path.is_file():
            raise RuntimeError('Set up the owner account on the host first.')
        conn = sqlite3.connect(self.path, timeout=10)
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                yield conn
        finally:
            conn.close()

    def set_password(self, password, *, rotate=False):
        if not 15 <= len(password) <= 256 or not password.strip():
            raise ValueError('Choose a unique password between 15 and 256 characters.')
        value = generate_password_hash(password, method=HASH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db(create=not rotate) as db:
            db.execute('CREATE TABLE IF NOT EXISTS owner (id INTEGER PRIMARY KEY CHECK(id=1), '
                       'password TEXT NOT NULL, attempts INTEGER DEFAULT 0, reset_after REAL DEFAULT 0)')
            db.execute('CREATE TABLE IF NOT EXISTS sessions (key TEXT PRIMARY KEY, csrf TEXT NOT NULL, '
                       'started REAL NOT NULL, seen REAL NOT NULL)')
            exists = bool(db.execute('SELECT 1 FROM owner').fetchone())
            if exists != rotate:
                raise ValueError('Owner already exists. Use rotate.' if exists else 'Set up the owner first.')
            db.execute('INSERT OR REPLACE INTO owner(id,password) VALUES(1,?)', (value,))
            db.execute('DELETE FROM sessions')

    def ready(self):
        with self.db() as db:
            if not db.execute('SELECT 1 FROM owner WHERE id=1').fetchone():
                raise RuntimeError('Missing owner account.')

    def login(self, name, password):
        with self.db() as db:
            hashed, attempts, reset = db.execute('SELECT password,attempts,reset_after FROM owner').fetchone()
            now = time.time()
            if reset <= now:
                attempts, reset = 0, now + COOLDOWN
            if attempts >= LIMIT:
                return None, max(1, int(reset - now) + 1)
            valid = len(password) <= 256 and check_password_hash(hashed, password)
            if not valid or name != 'owner':
                db.execute('UPDATE owner SET attempts=?,reset_after=?', (attempts + 1, reset))
                return None, 0
            db.execute('UPDATE owner SET attempts=0,reset_after=0')
            db.execute('DELETE FROM sessions WHERE started<=? OR seen<=?', (now-LIFETIME, now-IDLE))
            token = secrets.token_urlsafe(32)
            db.execute('INSERT INTO sessions VALUES(?,?,?,?)',
                       (digest(token), secrets.token_urlsafe(32), now, now))
            return token, 0

    def session(self, token):
        if not token or not re.fullmatch('[A-Za-z0-9_-]{43}', token):
            return None
        key = digest(token)
        with self.db() as db:
            row = db.execute('SELECT csrf,started,seen FROM sessions WHERE key=?', (key,)).fetchone()
            if not row:
                return None
            csrf, start, last = row
            now = time.time()
            if now - start >= LIFETIME or now - last >= IDLE:
                db.execute('DELETE FROM sessions WHERE key=?', (key,))
                return None
            if now - last > 30:
                db.execute('UPDATE sessions SET seen=? WHERE key=?', (now, key))
            return csrf

    def revoke(self, token):
        with self.db() as db:
            db.execute('DELETE FROM sessions WHERE key=?', (digest(token),))

    def other_sessions(self, token, *, revoke=False):
        """Count or end other live sessions. Never return session identifiers."""
        key = digest(token)
        with self.db() as db:
            now = time.time()
            db.execute('DELETE FROM sessions WHERE started<=? OR seen<=?', (now-LIFETIME, now-IDLE))
            # A password rotation or concurrent sign-out may have just invalidated us.
            if not db.execute('SELECT 1 FROM sessions WHERE key=?', (key,)).fetchone():
                return None
            if revoke:
                return db.execute('DELETE FROM sessions WHERE key<>?', (key,)).rowcount
            return db.execute('SELECT COUNT(*) FROM sessions WHERE key<>?', (key,)).fetchone()[0]


def install(app, owner, site):
    tunnel = site == TUNNEL
    if not tunnel and not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}', site):
        raise ValueError('Set the public domain without a scheme, path or port.')
    owner.ready()
    app.config.update(TRUSTED_HOSTS=[site.split(':')[0]], HOSTED=True, MAX_FORM_PARTS=12, MAX_FORM_MEMORY_SIZE=524288)

    @app.before_request
    def private():
        if request.host.lower() != site or request.scheme + '://' + site != origin(site):
            abort(403)
        if tunnel and request.remote_addr != '127.0.0.1':
            abort(403)
        if request.method not in ('HEAD','GET','POST'):
            abort(405)
        if request.method == 'POST' and request.headers.get('Origin') != origin(site):
            abort(403)
        if request.endpoint == 'signin':
            request.max_content_length = 4096
            return
        if request.endpoint == 'health':
            return
        if request.headers.get('Sec-Fetch-Site') == 'cross-site' and request.path != '/':
            abort(403)
        g.csrf = owner.session(request.cookies.get(COOKIE))
        if not g.csrf:
            if request.path == '/':
                return redirect('/signin', code=303)
            return jsonify(error='Sign in to Parentology Studio.'), 401
        if request.method == 'POST':
            if request.headers.get('X-Studio') != '1' or not equal(request.headers.get('X-Studio-CSRF'), g.csrf):
                abort(403)
            if request.endpoint not in ('studio.upload','studio.analyze_hook'):
                request.max_content_length = 8 * 1024 ** 2

    @app.after_request
    def headers(response):
        # Form submissions need their same-origin Origin header for the CSRF check.
        if request.endpoint == 'signin':
            response.headers['Referrer-Policy'] = 'same-origin'
        response.headers.pop('Access-Control-Allow-Origin', None)
        response.headers['Cache-Control'] = 'private, no-store'
        if not tunnel:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000'
        response.headers['X-Robots-Tag'] = 'noindex, nofollow'
        response.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
        response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; "
            "form-action 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob: https:; media-src 'self' blob: https:; "
            "font-src 'self' data:; worker-src 'self' blob:; connect-src 'self' blob:")
        return response

    @app.get('/healthz')
    def health():
        return {'status':'ok'}

    @app.route('/signin', methods=['GET','POST'])
    def signin():
        error, delay = '', 0
        if request.method == 'POST':
            if not equal(request.cookies.get(FORM), request.form.get('csrf')):
                abort(403)
            token, delay = owner.login(request.form.get('username',''), request.form.get('password',''))
            if token:
                if request.cookies.get(COOKIE):
                    owner.revoke(request.cookies[COOKIE])
                result = redirect('/', code=303)
                result.delete_cookie(FORM, secure=True, httponly=True, samesite='Strict')
                result.set_cookie(COOKIE, token, max_age=LIFETIME, secure=True, httponly=True, samesite='Strict')
                return result
            error = 'Too many attempts. Try again in a few minutes.' if delay else 'Check your username and password.'
        csrf = secrets.token_urlsafe(32)
        response = make_response(render_template('signin.html', csrf=csrf, error=error), 429 if delay else 401 if error else 200)
        if delay:
            response.headers['Retry-After'] = str(delay)
        response.set_cookie(FORM, csrf, max_age=600, secure=True, httponly=True, samesite='Strict')
        return response

    @app.post('/api/signout')
    def signout():
        owner.revoke(request.cookies[COOKIE])
        result = jsonify(ok=True)
        result.delete_cookie(COOKIE, secure=True, httponly=True, samesite='Strict')
        result.headers['Clear-Site-Data'] = '"cache", "storage"'
        return result

    @app.get('/api/sessions')
    def sessions():
        count = owner.other_sessions(request.cookies[COOKIE])
        if count is None:
            abort(401)
        return jsonify(others=count)

    @app.post('/api/sessions/revoke-others')
    def revoke_others():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or body.get('confirmed') is not True:
            return jsonify(error='Confirm signing out the other sessions.'), 400
        count = owner.other_sessions(request.cookies[COOKIE], revoke=True)
        if count is None:
            abort(401)
        return jsonify(revoked=count)
