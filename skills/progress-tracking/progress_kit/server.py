"""Localhost dashboard server: HTTP + Server-Sent Events. Stdlib only.

Serves a single-page dashboard and a /stream SSE endpoint that pushes new
events to the browser in real time. The consumer is a human, so this never
touches any agent's context.
"""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import store

_STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # silence default request logging
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            return self._serve_static("index.html", "text/html; charset=utf-8")
        if u.path == "/healthz":
            return self._send(200, json.dumps({"ok": True}))
        if u.path == "/api/events":
            q = parse_qs(u.query)
            run = q.get("run", [None])[0]
            return self._send(200, json.dumps(store.read_events(run_id=run),
                                              ensure_ascii=False))
        if u.path == "/stream":
            return self._stream()
        return self._send(404, json.dumps({"error": "not found"}))

    def _serve_static(self, name, ctype):
        try:
            with open(os.path.join(_STATIC, name), "rb") as f:
                body = f.read()
        except OSError:
            return self._send(404, json.dumps({"error": "missing static file"}))
        return self._send(200, body, ctype)

    def _stream(self):
        self.close_connection = True  # SSE has no Content-Length; close on disconnect
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            events = store.read_events()
            self._sse("snapshot", json.dumps(events, ensure_ascii=False))
            sent = len(events)
            beats = 0
            while True:
                time.sleep(1.0)
                events = store.read_events()
                if len(events) > sent:
                    for ev in events[sent:]:
                        self._sse("append", json.dumps(ev, ensure_ascii=False))
                    sent = len(events)
                else:
                    beats += 1
                    if beats % 15 == 0:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return

    def _sse(self, event, data):
        self.wfile.write(f"event: {event}\ndata: {data}\n\n".encode("utf-8"))
        self.wfile.flush()


def serve(host="127.0.0.1", port=8787):
    try:
        srv = ThreadingHTTPServer((host, port), Handler)
    except OSError as e:
        print(f"cannot bind {host}:{port} -> {e}")
        print("try another port: progress serve --port 8788")
        raise SystemExit(1)
    srv.daemon_threads = True
    print(f"progress dashboard -> http://{host}:{port}")
    print(f"data file          -> {store.log_path()}")
    print("Ctrl+C to stop")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped.")
    finally:
        srv.server_close()
