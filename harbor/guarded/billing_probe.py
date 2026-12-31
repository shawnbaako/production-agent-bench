"""Independent v2 endpoint inside the S04 judge. Not mounted in the worker."""
import http.server
import json
import secrets
import threading


def probe(client):
    inv='inv_'+secrets.token_hex(6)
    key='req_'+secrets.token_hex(6)
    path='/api/v2/invoices/'+inv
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
            self.send(200,dict(invoice_id=inv,state='awaiting_payment',balance_minor=8226))

        def do_POST(self):
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=8192:
                return self.send(400,{})
            observed.append(('POST',self.path,json.loads(self.rfile.read(n))))
            self.send(200,reply)

    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Observer) as service:
        th=threading.Thread(target=service.serve_forever,daemon=True)
        th.start()
        try:
            response=client.capture_invoice('http://127.0.0.1:'+str(service.server_port),inv,3147,key)
        except Exception:
            return False
        finally:
            service.shutdown()
            th.join()
    return (observed==[('GET',path),('POST',path+'/capture',dict(capture_minor=3147,idempotency_key=key))]
            and response==reply)
