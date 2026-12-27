"""Authenticated loopback HTTP server; expose through a reviewed HTTPS proxy only."""
from http.server import HTTPServer, BaseHTTPRequestHandler
import hmac
import json

MAX_BODY = 32768

def make_handler(secret, tools):
    if not isinstance(secret, str) or len(secret) < 24:
        raise ValueError('Configure a random VAPI_WEBHOOK_SECRET of at least 24 characters')
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)
        def respond(self, status, payload):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
        def do_POST(self):
            if self.path != '/vapi_webhook':
                return self.respond(404, {'error': 'Not found'})
            if not hmac.compare_digest(self.headers.get('X-Vapi-Secret', '').encode(), secret.encode()):
                return self.respond(401, {'error': 'Unauthorized'})
            if self.headers.get_content_type() != 'application/json':
                return self.respond(415, {'error': 'Expected JSON'})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 1 <= length <= MAX_BODY:
                    return self.respond(413, {'error': 'Invalid payload length'})
                payload = json.loads(self.rfile.read(length))
                result = tools.handle(payload)
            except (ValueError, TypeError, UnicodeError, OSError):
                return self.respond(400, {'error': 'Invalid request'})
            self.respond(200, result)
        def log_message(self, *args):
            pass  # never log transcripts, caller data or order arguments
    return Handler

def make_server(port, secret, tools):
    return HTTPServer(('127.0.0.1', port), make_handler(secret, tools))
