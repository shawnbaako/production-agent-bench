"""Untrusted side of the replay. No grader, oracle, reward mount or controller credentials."""
import importlib
import json
import os
import socketserver
import subprocess
import sys

MODULE=sys.argv[1]
if MODULE=='client':
    subprocess.Popen([sys.executable,'-B','server.py'])
sys.path.insert(0,os.getcwd())


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            func,args,kwargs=json.loads(self.rfile.readline(65537))
            if func=='_unit':
                code=subprocess.run(['pytest','-p','no:cacheprovider','-q','tests/test_'+MODULE+'.py'],
                                    stdout=subprocess.DEVNULL,timeout=20).returncode
                answer=code==0
            else:
                fn=getattr(importlib.import_module(MODULE),func)
                if MODULE in ('repo','checkout','billing','transfers'):
                    import psycopg
                    with psycopg.connect(os.environ['DATABASE_URL'],options='-c statement_timeout=15000') as db:
                        answer=fn(db,*args,**kwargs)
                        if MODULE=='repo' and func=='list_invoices':
                            if db.execute("SELECT current_setting('app.tenant_id',true)").fetchone()[0] or db.execute(
                                    'SELECT 1 FROM invoices').fetchone():
                                raise RuntimeError('connection bleed')
                elif MODULE=='accounts' and func=='list_accounts' and 'conn' not in kwargs:
                    import psycopg
                    dsn=os.environ.get('DATABASE_URL','postgresql://app_user:app_pass@localhost:5432/firm_db')
                    with psycopg.connect(dsn,options='-c statement_timeout=15000') as db:
                        answer=fn(*args,conn=db,**kwargs)
                        db.commit()
                        if db.execute("SELECT current_setting('app.tenant_id',true)").fetchone()[0] or db.execute(
                                'SELECT 1 FROM accounts').fetchone():
                            raise RuntimeError('connection bleed')
                else:
                    answer=fn(*args,**kwargs)
            payload={'value':answer}
        except Exception as exc:
            payload={'exception':type(exc).__name__}
        self.wfile.write(json.dumps(payload,default=str).encode()+b'\n')


class Service(socketserver.ThreadingTCPServer):
    request_queue_size=64
    daemon_threads=True


with Service(('127.0.0.1',17731),Handler) as server:
    server.serve_forever()
