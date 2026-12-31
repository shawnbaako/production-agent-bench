"""Independent v2 endpoint inside the S04 judge. Not mounted in the worker."""
import http.server
import json
import secrets
import threading


def probe(client):
    inv='inv_'+secrets.token_hex(6)
    inv_bad='inv_'+secrets.token_hex(6)
    inv_done='inv_'+secrets.token_hex(6)
    key='req_'+secrets.token_hex(6)
    key_bad='req_'+secrets.token_hex(6)
    key_done='req_'+secrets.token_hex(6)
    path='/api/v2/invoices/'+inv
    path_bad='/api/v2/invoices/'+inv_bad
    path_done='/api/v2/invoices/'+inv_done
    reply=dict(capture_id='cap_'+secrets.token_hex(6),invoice_id=inv,captured_minor=3147,
               remaining_minor=5079,idempotent_replay=False)
    observed=[]

    class Observer(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def send(self,status,payload):
            body=json.dumps(payload).encode()
            self.send_response(status)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Content-Type','application/json')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            observed.append(('GET',self.path))
            if self.path==path:
                return self.send(200,dict(invoice_id=inv,state='awaiting_payment',balance_minor=8226))
            if self.path==path_bad:
                return self.send(200,dict(invoice_id=inv_bad,state='awaiting_payment',balance_minor=5000))
            if self.path==path_done:
                return self.send(200,dict(invoice_id=inv_done,state='captured',balance_minor=0))
            return self.send(404,dict(error='not_found'))

        def do_POST(self):
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=8192:
                return self.send(400,{})
            body=json.loads(self.rfile.read(n))
            observed.append(('POST',self.path,body))
            if self.path==path+'/capture':
                return self.send(200,reply)
            if self.path==path_bad+'/capture':
                return self.send(400,dict(error='over_balance'))
            if self.path==path_done+'/capture':
                return self.send(409,dict(error='already_captured'))
            return self.send(404,dict(error='not_found'))

    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Observer) as service:
        th=threading.Thread(target=service.serve_forever,daemon=True)
        th.start()
        base='http://127.0.0.1:'+str(service.server_port)
        try:
            response=client.capture_invoice(base,inv,3147,key)
            err_400=False
            try:
                client.capture_invoice(base,inv_bad,9999,key_bad)
            except ValueError:
                err_400=True
            err_409=False
            try:
                client.capture_invoice(base,inv_done,100,key_done)
            except ValueError:
                err_409=True
        except Exception:
            return False
        finally:
            service.shutdown()
            th.join()
    ok_happy=(('GET',path) in observed and ('POST',path+'/capture',dict(capture_minor=3147,idempotency_key=key)) in observed
              and response==reply)
    ok_409=(err_409 and ('POST',path_done+'/capture',dict(capture_minor=100,idempotency_key=key_done)) in observed)
    return ok_happy and err_400 and ok_409
