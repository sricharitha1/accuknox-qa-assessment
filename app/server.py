"""Wisecow HTTP/TLS adapter, based on nyrahul/wisecow (Apache-2.0).

Modified serving implementation: retains fortune | cowsay behavior, replaces
netcat/FIFO transport with a standard HTTP server and native TLS.
"""
import argparse
import html
import logging
import shutil
import ssl
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


def render_cow():
    fortune = subprocess.run(["fortune"], check=True, capture_output=True,
                             text=True, timeout=3).stdout
    cow = subprocess.run(["cowsay"], input=fortune, check=True,
                         capture_output=True, text=True, timeout=3).stdout
    return ("<!doctype html><html lang='en'><meta charset='utf-8'>"
            "<title>Wisecow</title><h1>Wisecow</h1><pre>"
            + html.escape(cow) + "</pre></html>\n").encode()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type="text/plain; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self.respond(200, b"ok\n")
        elif path == "/readyz":
            try:
                render_cow()
                self.respond(200, b"ready\n")
            except (OSError, subprocess.SubprocessError):
                self.respond(503, b"not ready\n")
        elif path == "/":
            try:
                self.respond(200, render_cow(), "text/html; charset=utf-8")
            except (OSError, subprocess.SubprocessError):
                logging.exception("Wisdom generation failed")
                self.respond(503, b"Wisdom temporarily unavailable\n")
        else:
            self.respond(404, b"Not found\n")

    do_HEAD = do_GET


class Server(ThreadingHTTPServer):
    daemon_threads = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=4499)
    parser.add_argument("--cert")
    parser.add_argument("--key")
    args = parser.parse_args()
    if bool(args.cert) != bool(args.key):
        parser.error("--cert and --key must be provided together")
    if not all(shutil.which(cmd) for cmd in ("fortune", "cowsay")):
        parser.error("fortune and cowsay are required")
    with Server(("0.0.0.0", args.port), Handler) as server:
        if args.cert:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(args.cert, args.key)
            server.socket = context.wrap_socket(server.socket, server_side=True)
        logging.warning("Wisecow listening on port %d (TLS=%s)", args.port, bool(args.cert))
        server.serve_forever()


if __name__ == "__main__":
    main()
