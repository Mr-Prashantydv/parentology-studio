"""Serve just the selected files to a single local Remotion job."""
from contextlib import contextmanager
import secrets
import threading
from flask import Flask, abort, send_from_directory
from werkzeug.serving import make_server, WSGIRequestHandler


class PrivateLog(WSGIRequestHandler):
    def log(self, *args, **kwargs):
        # The temporary path is a credential. Keep it out of the access log.
        pass


@contextmanager
def source_url(project, directory):
    files = {item['file'] for turn in project['turns'] for item in [turn, *turn['cuts']] if item.get('file')}
    if project.get('videoHook'):
        files.add(project['videoHook']['file'])
        files.add(project['videoHook']['thumb'])
    prefix = '/' + secrets.token_urlsafe(32) + '/'
    app = Flask(__name__, static_folder=None)

    @app.get(prefix + '<name>')
    def media(name):
        if name not in files or (directory / name).resolve().parent != directory.resolve():
            abort(404)
        response = send_from_directory(directory, name, conditional=True)
        response.headers['Access-Control-Allow-Origin'] = '*'
        response.headers['Cache-Control'] = 'no-store'
        return response

    with make_server('127.0.0.1', 0, app, threaded=True, request_handler=PrivateLog) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}{prefix}'
        finally:
            server.shutdown()
            thread.join(timeout=5)

