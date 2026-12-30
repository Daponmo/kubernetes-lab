import hmac
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = os.environ["TASK_TOKEN"]
if not TOKEN:
    raise ValueError("TASK_TOKEN cannot be empty")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            self.reply(200, {"status": "ok"})
        elif self.path == "/":
            self.reply(200, {"pod": socket.gethostname(), "version": os.getenv("VERSION", "v1")})
        elif self.path == "/tasks":
            auth = self.headers.get("Authorization", "").encode()
            if hmac.compare_digest(auth, f"Bearer {TOKEN}".encode()):
                self.reply(200, {"tasks": ["deploy", "scale", "rollback"]})
            else:
                self.reply(401, {"error": "unauthorized"})
        else:
            self.reply(404, {"error": "not found"})

    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
