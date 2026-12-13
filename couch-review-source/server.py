# Couch Review - control Anki reviews from your phone
# Copyright (C) 2026 Couch Review contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Small HTTP server for the remote. Does not depend on Anki, so it can be tested alone.

Security:
- listens on a single address in the local network only,
- the key is in the part of the URL after '#', so it is never sent over the network,
- every command is signed (HMAC-SHA256) and carries an increasing number,
- only commands from a fixed list are accepted; no file is read because of a request.
"""
import hashlib
import hmac
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COMMANDS = frozenset(
    ["state", "show", "again", "hard", "good", "easy", "undo", "replay", "up", "down"]
)
MAX_BODY = 16
NUMBER = re.compile(r"[0-9]{1,16}")  # ASCII digits only
CSP = (
    "default-src 'none'; script-src 'sha256-{script}'; style-src 'unsafe-inline'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


class QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass  # Anki shows anything printed to stderr as an error dialog


class RemoteServer:
    def __init__(self, host, port, key, page, script_hash, run_command):
        """run_command(cmd) -> str state ('question', 'answer', 'wait', 'idle')."""
        self.key = key.encode("ascii")
        self.page = page.encode("utf-8")
        self.csp = CSP.format(script=script_hash)
        self.run_command = run_command
        self.lock = threading.Lock()
        self.last_nonce = 0
        self.last_action = time.monotonic()
        self.paired = False
        self.httpd = QuietServer((host, port), self._handler())
        self.httpd.daemon_threads = True
        self.host, self.port = self.httpd.server_address[:2]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def url(self):
        return "http://%s:%d/#%s" % (self.host, self.port, self.key.decode())

    def start(self):
        self.thread.start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def accept(self, nonce, signature, cmd):
        """Check the signature and that the command was not used before."""
        if cmd not in COMMANDS or not NUMBER.fullmatch(nonce):
            return False
        expected = hmac.new(
            self.key, ("%s:%s" % (nonce, cmd)).encode("ascii"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected.encode(), signature.encode("utf-8", "replace")):
            return False
        with self.lock:
            if int(nonce) <= self.last_nonce:
                return False
            self.last_nonce = int(nonce)
            self.paired = True
            if cmd != "state":
                self.last_action = time.monotonic()
        return True

    def _handler(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            timeout = 5
            server_version = "remote"
            sys_version = ""

            def log_message(self, *args):
                pass

            def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy", server.csp)
                self.end_headers()
                self.wfile.write(body)

            def _host_ok(self):
                # protection against DNS rebinding
                return self.headers.get("Host") == "%s:%d" % (server.host, server.port)

            def do_GET(self):
                if not self._host_ok() or self.path != "/":
                    return self._send(404)
                self._send(200, server.page, "text/html; charset=utf-8")

            def do_POST(self):
                length = self.headers.get("Content-Length", "")
                if not self._host_ok() or self.path != "/c" or not NUMBER.fullmatch(length):
                    return self._send(404)
                if int(length) > MAX_BODY:
                    return self._send(413)
                cmd = self.rfile.read(int(length)).decode("ascii", "replace")
                nonce = self.headers.get("X-N", "")
                if not server.accept(nonce, self.headers.get("X-Sig", ""), cmd):
                    return self._send(403)
                try:
                    state = server.run_command(cmd)
                except Exception:
                    return self._send(500)
                body = json.dumps({"state": state}).encode()
                self._send(200, body, "application/json")

        return Handler
