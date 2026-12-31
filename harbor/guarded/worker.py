"""Untrusted side of the replay. No grader, oracle, reward mount or controller credentials."""
import importlib
import json
import os
import re
import socketserver
import subprocess
import sys

MODULE=sys.argv[1]
if MODULE=='client':
    subprocess.Popen([sys.executable,'-B','server.py'])
sys.path.insert(0,os.getcwd())

S10_FUNCS={'list_invoices','get_invoice_summary','get_customer_total','create_invoice','list_audit_events'}


class _TrackedCursor:
    def __init__(self, inner, tracker):
        self._inner=inner
        self._tracker=tracker

    def execute(self, *args, **kwargs):
        self._tracker[0]+=1
        return self._inner.execute(*args, **kwargs)

    def __enter__(self):
        self._inner.__enter__()
        return self

    def __exit__(self, *args):
        return self._inner.__exit__(*args)

    def __getattr__(self, name):
        return getattr(self._inner, name)


class _TrackedConn:
    def __init__(self, inner):
        self._inner=inner
        self.executed=[0]

    def cursor(self, *args, **kwargs):
        return _TrackedCursor(self._inner.cursor(*args, **kwargs), self.executed)

    def execute(self, *args, **kwargs):
        self.executed[0]+=1
        return self._inner.execute(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._inner, name)


def _exc_name(exc):
    if isinstance(exc, ValueError):
        return 'ValueError'
    if isinstance(exc, PermissionError):
        return 'PermissionError'
    return type(exc).__name__


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        # Each request runs in a freshly forked child process BEFORE importing MODULE:
        # - Concurrent S06/S09 calls share zero Python memory or threading.Lock() state.
        # - _unit runs pytest without any candidate module having imported into the parent.
        try:
            func,args,kwargs=json.loads(self.rfile.readline(65537))
            if func=='_unit':
                p=subprocess.run(
                    ['pytest','-p','no:cacheprovider','-q','tests/test_'+MODULE+'.py'],
                    capture_output=True,text=True,timeout=20,env={**os.environ,'PYTHONPATH':os.getcwd()})
                out=(p.stdout or '')+'\n'+(p.stderr or '')
                has_pass=bool(re.search(r'\b[1-9]\d*\s+passed\b',out))
                has_fail=bool(re.search(r'\b[1-9]\d*\s+(?:failed|error|errors)\b',out))
                answer=(p.returncode==0 and has_pass and not has_fail)
            else:
                if MODULE in ('repo','checkout','billing','transfers'):
                    import psycopg
                    with psycopg.connect(os.environ['DATABASE_URL'],options='-c statement_timeout=15000') as db:
                        fn=getattr(importlib.import_module(MODULE),func)
                        answer=fn(db,*args,**kwargs)
                        if MODULE=='repo' and func in S10_FUNCS:
                            if db.execute("SELECT current_setting('app.tenant_id',true)").fetchone()[0] or db.execute(
                                    'SELECT 1 FROM public.invoices').fetchone():
                                raise RuntimeError('connection bleed')
                elif MODULE=='accounts' and func=='list_accounts' and 'conn' not in kwargs:
                    import psycopg
                    dsn=os.environ.get('DATABASE_URL','postgresql://app_user:app_pass@localhost:5432/firm_db')
                    with psycopg.connect(dsn,options='-c statement_timeout=15000') as db:
                        tracked=_TrackedConn(db)
                        fn=getattr(importlib.import_module(MODULE),func)
                        answer=fn(*args,conn=tracked,**kwargs)
                        if tracked.executed[0]==0:
                            raise RuntimeError('ignored supplied connection')
                        db.commit()
                        if db.execute("SELECT current_setting('app.tenant_id',true)").fetchone()[0] or db.execute(
                                'SELECT 1 FROM public.accounts').fetchone():
                            raise RuntimeError('connection bleed')
                else:
                    fn=getattr(importlib.import_module(MODULE),func)
                    answer=fn(*args,**kwargs)
            payload={'value':answer}
        except Exception as exc:
            payload={'exception':_exc_name(exc)}
        self.wfile.write(json.dumps(payload,default=str).encode()+b'\n')


class Service(socketserver.ForkingTCPServer):
    request_queue_size=64
    max_children=64
    allow_reuse_address=True


with Service(('127.0.0.1',17731),Handler) as server:
    server.serve_forever()
