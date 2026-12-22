"""Run the local warehouse viewer with Python."""

import json
import sys
import webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qsl

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from warehouse_live.replay import build

FILES = {"/": ("index.html", "text/html"), "/dashboard.js": ("dashboard.js", "text/javascript"),
         "/styles.css": ("styles.css", "text/css")}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/frames":
            try:
                params = {k: v if k in ("first", "second") else int(v)
                          for k, v in parse_qsl(url.query, max_num_fields=12)}
                data = json.dumps(build(**params)).encode()
                mime = "application/json"
            except (TypeError, ValueError):
                self.send_error(400, "Invalid simulation controls")
                return
        elif url.path in FILES:
            filename, mime = FILES[url.path]
            data = (ROOT / filename).read_bytes()
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        address = f"http://127.0.0.1:{server.server_port}/"
        print(address, flush=True)
        if "--no-browser" not in sys.argv:
            webbrowser.open(address)
        server.serve_forever()
