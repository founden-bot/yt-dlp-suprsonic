"""The key stays on this side: a program under test gets a key that opens nothing and a plugin that asks here instead of
at suprsonic.ai, and only the one video of the test is passed on, with the real key."""
import http.server
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
import zipfile

HERE, REAL = 'http://172.17.0.1:9800/v1/video/', 'https://suprsonic.ai/v1/video/'  # download, and info for a length or captions
KEPT_OUT = {'host', 'authorization', 'content-length', 'accept-encoding', 'connection'}


class Forward(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers['Content-Length']))
        if os.environ['VIDEO'] not in json.loads(body)['url']:
            return self.answer(400, b'{"detail": "This test asks for one video only."}')
        headers = {k: v for k, v in self.headers.items() if k.lower() not in KEPT_OUT}
        headers['Authorization'] = f'Bearer {os.environ["REAL_KEY"]}'
        try:
            with urllib.request.urlopen(urllib.request.Request(REAL + self.path.rpartition('/')[2], body, headers), timeout=150) as answer:
                self.answer(answer.status, answer.read())
        except urllib.error.HTTPError as refusal:
            self.answer(refusal.code, refusal.read())

    def answer(self, status, body):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if sys.argv[1] == 'plugin':  # forward.py plugin <the plugin's zip> <the one for the test>
    with zipfile.ZipFile(sys.argv[2]) as given, zipfile.ZipFile(sys.argv[3], 'w') as made:
        for name in given.namelist():
            text = given.read(name)
            if name.endswith('/suprsonic.py'):
                text, found = re.subn(rb"(?m)^((?:DETAILS_)?API = ')https://suprsonic\.ai/v1/video/", rb'\1' + HERE.encode(), text)
                assert found == 2
            made.writestr(name, text)
    pathlib.Path(sys.argv[3]).chmod(0o644)
else:
    http.server.ThreadingHTTPServer(('0.0.0.0', 9800), Forward).serve_forever()
