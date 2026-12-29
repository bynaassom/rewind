"""Loopback-only JSON integration API for Rewind."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import hmac, json, threading

from backend.catalog import Catalog

ALLOWED_OPS = frozenset({'tag_clips', 'build_highlights', 'build_multicam', 'restore_queue', 'add_fight'})

class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(db_path, action_fn, lock, port=0, token=None):
    secret = token.strip() if isinstance(token, str) and token.strip() else None
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def send(self, status, value):
            data = json.dumps(value, ensure_ascii=False, default=str).encode()
            self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
        def authorized(self):
            return secret is None or hmac.compare_digest(self.headers.get('Authorization',''), 'Bearer '+secret)
        def do_GET(self):
            route=urlsplit(self.path)
            if route.path == '/health': return self.send(200, {'ok':True,'service':'rewind','api_version':1})
            if not self.authorized(): return self.send(401, {'error':'Não autorizado'})
            cat=None
            try:
                cat=Catalog(db_path)
                if route.path == '/state':
                    with lock: result={**action_fn(cat,'state',{}), **action_fn(cat,'status',{})}
                    return self.send(200,result)
                if route.path == '/highlights':
                    q=parse_qs(route.query,keep_blank_values=True)
                    def positive(key):
                        if key not in q:return None
                        value=q[key][-1]
                        if not (value.isascii() and value.isdigit()) or int(value)<=0: raise ValueError('Parâmetro inválido: '+key)
                        return int(value)
                    only=True
                    if 'only_highlights' in q:
                        value=q['only_highlights'][-1].lower()
                        if value not in ('true','false','1','0'): raise ValueError('Parâmetro inválido: only_highlights')
                        only=value in ('true','1')
                    athlete=q.get('athlete',[None])[-1]
                    with lock: items=cat.highlights(positive('fight'),positive('round'),athlete,only)
                    return self.send(200,{'count':len(items),'items':items})
                return self.send(404,{'error':'Rota não encontrada'})
            except (ValueError,KeyError) as exc:return self.send(400,{'error':str(exc)})
            except Exception:return self.send(500,{'error':'Erro interno'})
            finally:
                if cat is not None: cat.db.close()
        def do_POST(self):
            if urlsplit(self.path).path != '/action': return self.send(404,{'error':'Rota não encontrada'})
            if not self.authorized(): return self.send(401,{'error':'Não autorizado'})
            length=self.headers.get('Content-Length')
            try:
                if length is None or not (length.isascii() and length.isdigit()): raise ValueError()
                n=int(length)
            except ValueError:return self.send(400,{'error':'Content-Length inválido'})
            if n>65536:return self.send(413,{'error':'Payload muito grande'})
            try: body=json.loads(self.rfile.read(n))
            except Exception:return self.send(400,{'error':'JSON inválido'})
            if not isinstance(body,dict):return self.send(400,{'error':'JSON deve ser um objeto'})
            op=body.get('op')
            if not isinstance(op,str):return self.send(400,{'error':'Operação inválida'})
            if op not in ALLOWED_OPS:return self.send(403,{'error':'Operação não permitida na API de integração'})
            cat=None
            try:
                cat=Catalog(db_path)
                with lock:
                    result=action_fn(cat,op,body)
                return self.send(200,result if result is not None else {})
            except (ValueError,KeyError) as exc:return self.send(400,{'error':str(exc)})
            except Exception:return self.send(500,{'error':'Erro interno'})
            finally:
                if cat is not None: cat.db.close()
    return _Server(('127.0.0.1',port),Handler)


def start_server(db_path, action_fn, lock, port=0, token=None):
    server=make_server(db_path,action_fn,lock,port,token)
    threading.Thread(target=server.serve_forever,daemon=True,name='rewind-integration-api').start()
    return server
