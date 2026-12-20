"""Expose only the local replay to the loopback browser."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


class Replay(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!='/' or self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
            self.send_error(404)
            return
        payload = Path(__file__).with_name('explore.html').read_bytes()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__=='__main__':
    with HTTPServer(('127.0.0.1',0),Replay) as server:
        print(f'Local evidence replay at http://127.0.0.1:{server.server_port}/',flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
