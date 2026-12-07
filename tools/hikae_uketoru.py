#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Receives the results of tools/hikae.py over HTTP, on a machine other than the
backup machine, so they can be seen from outside it. Kept apart from hikae.py,
which runs as root on the backup machine and should stay small.

    python3 hikae_uketoru.py --out DIR --token-file FILE [--host 127.0.0.1] [--port 8430]

POST /report with "Authorization: Bearer <token>" writes DIR/toru.json,
DIR/kurabe.json or DIR/kensa.json (the last result) and DIR/<day>-<kind>.json; GET /report gives
toru.json back. A timer on the same machine runs
`hikae.py miru --dir DIR --max-age-hours 26 --notify` to tell a person when
the backups stop. Only the standard library is used.
"""
import argparse
import hmac
import http.server
import json
import os
import re

DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KINDS = ("toru", "kurabe", "kensa")


def serve(out, token, host, port):
    os.makedirs(out, exist_ok=True)

    def write(name, data):
        with open(os.path.join(out, name + ".tmp"), "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(os.path.join(out, name + ".tmp"), os.path.join(out, name))

    class Handler(http.server.BaseHTTPRequestHandler):
        def allowed(self):
            return hmac.compare_digest(self.headers.get("Authorization", "").encode(), f"Bearer {token}".encode())

        def answer(self, code, body=b""):
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if not self.allowed():
                return self.answer(403)
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 1_000_000:
                return self.answer(413)
            try:
                record = json.loads(self.rfile.read(n))
            except ValueError:
                return self.answer(400)
            kind = record.get("kind")
            if kind not in KINDS:
                return self.answer(400)
            data = json.dumps(record, ensure_ascii=False, indent=1)
            write(f"{kind}.json", data)
            if DAY.match(str(record.get("day", ""))):
                write(f"{record['day']}-{kind}.json", data)
            self.answer(200, b'{"ok":true}')

        def do_GET(self):
            if not self.allowed():
                return self.answer(403)
            try:
                with open(os.path.join(out, "toru.json"), "rb") as f:
                    self.answer(200, f.read())
            except OSError:
                self.answer(404)

        def log_message(self, *a):
            pass

    print(f"報告を {host}:{port} で受け、{out} に書きます", flush=True)
    http.server.ThreadingHTTPServer((host, port), Handler).serve_forever()


def main():
    ap = argparse.ArgumentParser(description="hikae.py の結果を HTTP で受ける")
    ap.add_argument("--out", required=True, help="結果を書くフォルダー")
    ap.add_argument("--token-file", required=True, help="鍵のファイル(控えの機械の report_token_file と同じ値)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8430)
    a = ap.parse_args()
    with open(a.token_file) as f:
        serve(a.out, f.read().strip(), a.host, a.port)


if __name__ == "__main__":
    main()
