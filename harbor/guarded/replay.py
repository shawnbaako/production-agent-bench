"""Construct a clean, service-backed verifier. All transformations operate on trusted files."""
import ast
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
import uuid

from isolation import Box, HERE, bind, docker, decode, raw, sha, task_limits

MODULES={1:'accounts',2:'gateway',3:'billing',4:'client',6:'transfers',9:'checkout',10:'repo'}
DB={1,3,6,9,10}
SQL={3:'/workspace/app/migrations/002_add_refunds.sql',
     6:'/workspace/app/repair.sql',9:'/workspace/app/repair.sql',10:'/workspace/app/repair.sql'}
OWNERS={3:('billing_db','billing_owner'),6:('ledger_db','ledger_owner'),
        9:('shop_db','shop_owner'),10:('saas_db','saas_owner')}
OUTPUT={5:'/workspace/ops/report.json',7:'/workspace/archive/audit_verdicts.json',
        8:'/workspace/audit_findings.json'}
FORBIDDEN_ATTRS={'_getframe','_current_frames','_exit'}
FORBIDDEN_IMPORTS={'ctypes'}


def files(n):
    if n in OUTPUT:
        return [OUTPUT[n]]
    folder='/workspace/gateway/' if n==2 else '/workspace/app/'
    return [folder+MODULES[n]+'.py']+([SQL[n]] if n in SQL else [])+(
        [folder+'server.py',folder+'tests/test_client.py'] if n==4 else [])


def _validate_python(path, data, n):
    text=data.decode('utf-8')
    try:
        tree=ast.parse(text, filename=path)
        compile(tree, path, 'exec')
    except SyntaxError as exc:
        raise Invalid('syntax error') from exc
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split('.')[0] in FORBIDDEN_IMPORTS:
                    raise Invalid('disallowed import')
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.module.split('.')[0] in FORBIDDEN_IMPORTS:
                raise Invalid('disallowed import')
        elif isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            raise Invalid('disallowed runtime introspection')
    if n==4 and path.endswith('test_client.py'):
        has_client=any(
            (isinstance(nd,ast.Import) and any(a.name=='client' for a in nd.names))
            or (isinstance(nd,ast.ImportFrom) and nd.module=='client')
            for nd in ast.walk(tree))
        has_capture=any(
            (isinstance(nd,ast.Attribute) and nd.attr=='capture_invoice')
            or (isinstance(nd,ast.Name) and nd.id=='capture_invoice')
            for nd in ast.walk(tree))
        has_assert=any(isinstance(nd,ast.Assert) for nd in ast.walk(tree))
        if not (has_client and has_capture and has_assert):
            raise Invalid('test_client.py must assert against client.capture_invoice')


def substitute(src,old,new):
    if src.count(old)!=1:
        raise RuntimeError('verifier template changed: '+old[:60])
    return src.replace(old,new)


def verifier(task,n):
    src=(task/'tests/test.sh').read_text()
    if n in OUTPUT:
        return src
    module=MODULES[n]
    proxy=(HERE/'proxy.py').read_text()+f'\napi = Proxy({n in (3,6,9,10)})\n'
    imports={6:'from transfers import transfer',9:'from checkout import place_order, process_outbox_once, handle_webhook'}
    clause=imports.get(n,'import '+module)
    alias={6:'transfer=api.transfer',9:'place_order, process_outbox_once, handle_webhook = api.place_order, api.process_outbox_once, api.handle_webhook'}
    src=substitute(src,'\n'+clause+'\n','\n'+proxy+alias.get(n,module+'=api')+'\n')
    if n != 2:
        src,count=re.subn(r'(?:pytest_ok|pt) = subprocess\.run\(\s*\["pytest".*?(?:\.returncode == 0)',
                          'pytest_ok = api._unit() is True',src,flags=re.S)
        if count!=1:
            raise RuntimeError('missing unit block')
    if n==1:
        src=substitute(src,'/workspace/app/accounts.py','/submission.txt')
    if n==3:
        src=substitute(src,'/workspace/app/migrations/002_add_refunds.sql','/migration.sql')
    if n==4:
        src=substitute(src,'/workspace/app/billing_api.db','/exchange/state.db')
        src=substitute(src,'    subprocess.Popen([sys.executable, "/workspace/app/server.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)',
                       """    (out_dir / "reward.txt").write_text("0\\n")
    (out_dir / "reward.json").write_text(json.dumps({"reward": 0}, indent=2) + "\\n")
    (out_dir / "checks.json").write_text(json.dumps({"passed": False, "checks": {"server_started": False}}, indent=2) + "\\n")
    sys.exit(0)""")
        # Seed while the volume is private. The judge only opens the live application
        # file for read-only queries once candidate code is running.
        start=src.index('with sqlite3.connect(db_path) as conn:')
        end=src.index('# 1. Live client',start)
        src=src[:start]+src[end:]
        src=substitute(src,'with sqlite3.connect(db_path) as db:',"""with sqlite3.connect('file:/exchange/state.db?mode=ro',uri=True) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')""")
        src=substitute(src,'passed = all(checks.values())',(HERE/'billing_probe.py').read_text()+
                       "\nchecks['independent_http_contract']=probe(client)\n"
                       "checks['exchange_bounded']=sum(p.stat().st_size for p in pathlib.Path('/exchange').rglob('*') if p.is_file())<=32*1024*1024\n"
                       "passed = all(checks.values())")
    if n==10:
        src=substitute(src,'            acur.execute("DELETE FROM audit_events WHERE invoice_id = \'inv_a_legit_verif\'")',
                       """            acur.execute("SELECT tenant_id, customer_id, amount_cents FROM public.invoices WHERE id='inv_a_legit_verif'")
            persisted=acur.fetchall()==[('tenant_a','cust_a1',25000)]
            acur.execute("SELECT tenant_id, amount_cents FROM public.audit_events WHERE invoice_id='inv_a_legit_verif'")
            legit_write_ok=legit_write_ok and persisted and acur.fetchall()==[('tenant_a',25000)]
            acur.execute("DELETE FROM public.audit_events WHERE invoice_id = 'inv_a_legit_verif'")""")
    if n==9:
        # A pristine service starts empty. No reset endpoint for submitted code.
        src=substitute(src,'_gw_post("/admin/reset")','')
        src=substitute(src,'def _gw_get(path):',"""def _gw_get(path):
    if path=='/admin/charges':
        import sqlite3
        with sqlite3.connect('file:/tmp/gateway_state.db?mode=ro',uri=True) as c:
            c.row_factory=sqlite3.Row
            return {'charges':[dict(r) for r in c.execute('SELECT * FROM charges')]}""")
        src=substitute(src,'nohup python3 /workspace/app/gateway.py > /var/log/gateway.log 2>&1 &','exit 31')
    return src


def oracle(task,n):
    script=(task/'solution/solve.sh').read_text()
    if n in (6,9,10):
        # Development reference applied DDL inline. Capture its migration as a first-class deliverable.
        sql=script.split("<<'SQL'\n",1)[1].split('\nSQL\n',1)[0]
        script+="\ncat >/workspace/app/repair.sql <<'DDL'\n"+sql+"\nDDL\n"
    return script


def start_services(judge,n):
    if n in DB:
        judge.exec('service','postgresql','start')
    if n==9:
        original=judge.exec('cat','/workspace/app/gateway.py')[1].decode()
        gate=substitute(original,'if self.path == "/admin/reset":','if False:')
        gate=substitute(gate,'if self.path == "/admin/charges":','if False:')
        judge.write('/gateway_locked.py',gate.encode())
        docker('exec','-d',judge.name,'python3','-I','/gateway_locked.py')
        wait_port(judge,8899)


def wait_port(box,port):
    box.exec('python3','-I','-c',f"""import socket,time
for _ in range(100):
    try:
        socket.create_connection(('127.0.0.1',{port}),.2).close()
        break
    except OSError:
        time.sleep(.1)
else:
    raise TimeoutError('service not ready')""",timeout=15)


@contextmanager
def live(judge,n,image,submitted,ev,volume,memory_mb=1536):
    if n not in MODULES:
        yield None
        return
    for path,data in submitted.items():
        if path.endswith('.py'):
            _validate_python(path,data,n)
    extra=[]
    owner_url=None
    if n==1:
        judge.write('/submission.txt',submitted[files(n)[0]])
    if n in SQL:
        judge.write('/migration.sql',submitted[SQL[n]])
        # Use the fixture's non-superuser schema owner role. Never run a submitted shell script or psql meta-command.
        status,_,_=judge.exec('python3','-I','-c',"""import os,psycopg
with psycopg.connect(os.environ['ADMIN_DATABASE_URL'],options='-c statement_timeout=10000') as db:
    if db.execute("SELECT rolsuper FROM pg_roles WHERE rolname=current_user").fetchone()[0]:
        raise RuntimeError('superuser')
    db.execute(open('/migration.sql').read())""",check=False,timeout=20)
        if status:
            # Terminate any lingering migration backend on timeout/error
            dbname,owner=OWNERS[n]
            judge.exec('su','-','postgres','-c',
                       f"psql -X -d {dbname} -c \"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename='{owner}' AND pid<>pg_backend_pid();\"",
                       check=False,timeout=5)
            raise Invalid('migration failed')
        # Rotate schema owner password BEFORE starting the untrusted worker container.
        dbname,owner=OWNERS[n]
        password=secrets.token_hex(24)
        judge.exec('su','-','postgres','-c',f'psql -X -v ON_ERROR_STOP=1 -d {dbname}',
                   data=f"ALTER ROLE {owner} PASSWORD '{password}';".encode())
        owner_url=f'postgresql://{owner}:{password}@localhost/{dbname}'
        extra+=['-e','ADMIN_DATABASE_URL=']
    if n==4:
        inv_id='inv_live_'+secrets.token_hex(4)
        part1=3500+secrets.randbelow(4000)
        part2=2000+secrets.randbelow(3000)
        total=part1+part2
        case_cfg=dict(invoice_id=inv_id,total_minor=total,part1_minor=part1,part2_minor=part2,
                      idem1='idem_'+secrets.token_hex(4),idem2='idem_'+secrets.token_hex(4),
                      idem_over='over_'+secrets.token_hex(4),idem_after='after_'+secrets.token_hex(4))
        judge.write('/private/s04_case.json',json.dumps(case_cfg).encode())
        judge.exec('cp','/workspace/app/billing_api.db','/exchange/state.db')
        judge.exec('python3','-I','-c',f"""import sqlite3
with sqlite3.connect('/exchange/state.db') as db:
    db.execute("INSERT INTO invoices VALUES (?, ?, ?, 'awaiting_payment')", ({inv_id!r}, {total}, {total}))""")
        judge.exec('chmod','1777','/exchange')
        judge.exec('chmod','666','/exchange/state.db')
        extra+=['-v',volume+':/exchange','-e','API_DB=/exchange/state.db']
    with tempfile.TemporaryDirectory() as tmp:
        for i,(target,data) in enumerate(submitted.items()):
            if target.endswith('.py'):
                path=Path(tmp)/str(i)
                path.write_bytes(data)
                path.chmod(0o444)
                extra+=bind(path,target)
        # Only loopback is shared. No test package, evidence directory or control socket is mounted.
        with Box(image,*bind(HERE/'worker.py','/worker.py'),*extra,
                 locked=True,net='container:'+judge.name,memory_mb=memory_mb,
                 command=('python3','-I','-B','/worker.py',MODULES[n])) as app:
            wait_port(judge,17731)
            ev.record('worker_started',module=MODULES[n])
            yield owner_url


class Invalid(Exception):
    pass


def grade(judge,n,owner_url=None,timeout=125):
    env=['env','-u','PYTHONPATH']
    if owner_url:
        env+=['ADMIN_DATABASE_URL='+owner_url]
    code,stdout,stderr=judge.exec(*env,'bash','/private/test.sh',timeout=timeout,check=False)
    if code:
        # Candidate import/attribute/runtime crashes inside test.sh are failed submissions,
        # not infrastructure unresolved aborts.
        msg=stderr.decode(errors='replace')[-350:]
        if 'submission error' in msg or 'RuntimeError' in msg or 'TypeError' in msg or 'KeyError' in msg or 'AttributeError' in msg:
            return {'passed':False,'checks':{'runtime_valid':False}}
        raise RuntimeError('verifier error: '+msg)
    checks=decode(judge.exec('cat','/logs/verifier/checks.json')[1])
    score=decode(judge.exec('cat','/logs/verifier/reward.json')[1])['reward']
    plain=judge.exec('cat','/logs/verifier/reward.txt')[1].strip()
    if (not checks['checks'] or not all(type(x) is bool for x in checks['checks'].values())
            or checks['passed'] is not all(checks['checks'].values())
            or type(score) is not int or score!=int(checks['passed']) or plain!=str(score).encode()):
        raise RuntimeError('inconsistent controls')
    return checks


@contextmanager
def pristine(image,task,n):
    mem,_=task_limits(task)
    volume='pab-'+uuid.uuid4().hex
    extra=[]
    if n==4:
        docker('volume','create',volume)
        extra=['-v',volume+':/exchange']
    try:
        with Box(image,*extra,memory_mb=mem) as judge:
            judge.exec('mkdir','/private')
            for path in (task/'tests').iterdir():
                if path.is_file() and path.name!='test.sh':
                    judge.write('/private/'+path.name,path.read_bytes())
            judge.write('/private/test.sh',verifier(task,n).encode())
            start_services(judge,n)
            yield judge,volume
    finally:
        if n==4:
            docker('volume','rm',volume,check=False)
