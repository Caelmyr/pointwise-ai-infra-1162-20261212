from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sqlite3
from urllib.parse import urlsplit

from ..mill.contracts import Absent, OPERATIONS
from ..mill.service import apply

MAX_BODY = 2_500_000


@dataclass(frozen=True)
class Reply:
    code: int
    body: dict


def dispatch(store, method, target, value=None):
    path = urlsplit(target).path
    if method == 'GET':
        if path == '/healthz':
            return Reply(200, {'status': 'ready'})
        if path == '/routes':
            return Reply(200, {'post': [f'/stock/{name}' for name in OPERATIONS]})
        if path == '/mounts':
            from .service import shop_report

            return Reply(200,shop_report(store))
        if path == '/shop':
            return Reply(200, {'series': store.series()})
    action = path.removeprefix('/stock/')
    if action == path or action not in OPERATIONS:
        return Reply(404, {'error':'unknown endpoint'})
    if method != 'POST':
        return Reply(405, {'error':'use POST for stock operations'})
    try:
        return Reply(200, apply(store,action,value))
    except Absent as exc:
        return Reply(404, {'error':str(exc)})
    except ValueError as exc:
        return Reply(422, {'error':str(exc)})
    except sqlite3.Error:
        return Reply(503, {'error':'shop log unavailable'})


def endpoint(store):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def log_message(self, format, *args):
            return

        def send(self, result):
            raw = json.dumps(result.body, separators=(',',':')).encode('utf-8')
            self.send_response(result.code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            self.send(dispatch(store, 'GET', self.path))

        def do_POST(self):
            if self.headers.get_content_type() != 'application/json':
                self.send(Reply(415, {'error':'expected JSON'}))
                return
            try:
                length = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                length = -1
            if not 0 < length <= MAX_BODY:
                self.send(Reply(413, {'error':'body size outside shop limits'}))
                return
            try:
                body = json.loads(self.rfile.read(length))
            except (ValueError, OSError):
                self.send(Reply(400, {'error':'invalid JSON body'}))
                return
            self.send(dispatch(store, 'POST', self.path, body))

    return Handler


def serve(store, host, port):
    with ThreadingHTTPServer((host, port), endpoint(store)) as server:
        server.serve_forever()
