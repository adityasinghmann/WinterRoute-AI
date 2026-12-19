"""Local dev server that wraps the Lambda API handler (no AWS needed).

    python local_server.py            # http://localhost:8787
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from handlers.api import handler


class H(BaseHTTPRequestHandler):
    def _call(self, method):
        u = urlparse(self.path)
        length = int(self.headers.get("content-length") or 0)
        event = {"rawPath": u.path, "requestContext": {"http": {"method": method}},
                 "queryStringParameters": {k: v[0] for k, v in parse_qs(u.query).items()},
                 "body": self.rfile.read(length).decode() if length else None}
        resp = handler(event)
        self.send_response(resp["statusCode"])
        for k, v in resp["headers"].items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(resp["body"].encode())

    def do_GET(self):
        self._call("GET")

    def do_POST(self):
        self._call("POST")

    def do_OPTIONS(self):
        self._call("OPTIONS")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
    print(f"WinterRoute API on http://localhost:{port}")
    ThreadingHTTPServer(("", port), H).serve_forever()
