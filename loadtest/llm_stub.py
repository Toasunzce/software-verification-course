import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BODY = json.dumps({"choices": [{"message": {"content": "stub answer"}}]}).encode()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        time.sleep(1)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(BODY)))
        self.end_headers()
        self.wfile.write(BODY)

    def log_message(self, *args):  # ty: ignore[incompatible-method-override]
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 500


Server(("127.0.0.1", 9000), Handler).serve_forever()