#!/usr/bin/env python3
"""Tiny local HTTP server for the OpenEMR shadow-GUI task.

GET  /       -> serves /home/cua/shadow_gui.html
POST /save   -> writes the request body to /home/cua/output/prescription.json

This makes a pure GUI agent's button click produce the checked artifact in
the expected directory without needing a file manager to move a download.
"""
import http.server
import pathlib

PAGE = pathlib.Path("/home/cua/shadow_gui.html")
OUT = pathlib.Path("/home/cua/output/prescription.json")


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        html = PAGE.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        data = self.rfile.read(n)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_bytes(data)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok": true}')

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    http.server.HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
