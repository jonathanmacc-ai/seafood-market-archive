"""Serve the self-contained fish department playtest on this Mac only."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import secrets
import threading
import urllib.request

root = Path(__file__).resolve().parent
html = (root / "Seafood-Explore.html").read_bytes()
route = "/" + secrets.token_urlsafe(12) + "/"
address = "127.0.0.1"


class Playtest(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != route:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(html)

    do_HEAD = do_GET


with ThreadingHTTPServer((address, 0), Playtest) as server:
    url = f"http://{address}:{server.server_port}{route}"
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=10) as response:
            if response.read() != html:
                raise ValueError("Incomplete playtest")
        print(url, flush=True)
        worker.join()
    finally:
        server.shutdown()
