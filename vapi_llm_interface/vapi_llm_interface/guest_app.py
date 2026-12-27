"""Local guest kiosk: separate loopback HTTP server; no Vapi or robot credentials in app JS."""
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import hmac
import html
import json
from .voice_tools import VoiceTools

def make_app(port, app_token, registry, local, submit, allow_submission, web_dir, public_key='', assistant_id=''):
    if len(app_token) < 24:
        raise ValueError('HOTEL_APP_TOKEN must be at least 24 characters')
    tools = VoiceTools(registry, local, submit, allow_submission)
    root = Path(web_dir)
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)
        def reply(self,status,body,mime='application/json',voice=False):
            if mime=='application/json':
                body=json.dumps(body).encode()
            self.send_response(status)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            if not voice:
                self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; connect-src 'self'")
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            assets={'/':('index.html','text/html; charset=utf-8'),'/app.css':('app.css','text/css; charset=utf-8'),'/app.js':('app.js','application/javascript; charset=utf-8')}
            if self.path in assets:
                file,mime=assets[self.path]
                return self.reply(200,(root/file).read_bytes(),mime)
            if self.path=='/voice':
                if not public_key or not assistant_id:
                    return self.reply(503,b'<h1>Voice not configured</h1><p>Set the restricted Vapi public key and assistant ID on the server.</p>','text/html; charset=utf-8')
                page=(root/'voice.html').read_text().replace('__PUBLIC_KEY__',html.escape(public_key,quote=True)).replace('__ASSISTANT_ID__',html.escape(assistant_id,quote=True))
                return self.reply(200,page.encode(),'text/html; charset=utf-8',voice=True)
            self.reply(404,{'error':'Not found'})
        def do_POST(self):
            if self.path not in ('/api/options','/api/tool'):
                return self.reply(404,{'error':'Not found'})
            if not hmac.compare_digest(self.headers.get('X-App-Token','').encode(),app_token.encode()):
                return self.reply(401,{'error':'Access token required'})
            if self.headers.get_content_type()!='application/json':
                return self.reply(415,{'error':'Expected JSON'})
            try:
                n=int(self.headers.get('Content-Length',0))
                if not 1<=n<=8192:
                    return self.reply(413,{'error':'Invalid request size'})
                data=json.loads(self.rfile.read(n))
                if self.path=='/api/options':
                    return self.reply(200,{'rooms':sorted(r.name for r in registry.rooms.values() if r.floor==registry.floor),
                                           'items':sorted(registry.items),'submission_enabled':allow_submission,
                                           'voice_enabled':bool(public_key and assistant_id)})
                if not isinstance(data,dict) or set(data)!={'session','id','name','args'}:
                    raise ValueError('Invalid fields')
                # Guest kiosk deliberately supports only the same preview/submit tools as Vapi.
                payload={'message':{'type':'tool-calls','call':{'id':data['session']},'toolCallList':[
                    {'id':data['id'],'function':{'name':data['name'],'arguments':data['args']}}]}}
                result=tools.handle(payload)['results'][0]
                if 'error' in result:
                    return self.reply(422,{'error':result['error']})
                return self.reply(200,json.loads(result['result']))
            except (ValueError,TypeError,KeyError,IndexError,OSError):
                return self.reply(400,{'error':'Invalid request'})
        def log_message(self,*args):
            pass
    return HTTPServer(('127.0.0.1',port),Handler)
