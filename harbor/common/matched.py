"""Trusted AmbientBench host bridge. No shell commands are evaluated here."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

from contract import snapshot
from surface import connector
from sync import seed

ROOT = Path(__file__).resolve().parents[1]
ENV = {'PATH':os.defpath, 'PYTHONDONTWRITEBYTECODE':'1','LANG':'C.UTF-8'}


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()


def brief_for(text):
    # Remove local Harbor launch instructions from BOTH hosted arms.
    text=re.sub(r'## (?:Your environment|Environment)\n.*?## Trigger', '## Trigger',text,flags=re.S)
    text=re.sub(r'^.*(?:You may call either:|Local CLI:|brain backed by|backed by .*/workspace/brain).*\n','',text,flags=re.M)
    text=re.sub(r'Use either the local CLI \([^)]+\) or the stdio MCP server \([^)]+\)\.\s*','',text)
    text=re.sub(r'^.*stdio MCP server.*\n','',text,flags=re.M)
    text=re.sub(r'\x60?/workspace/brain/skill-[\w-]+\.md\x60?','the handbook below',text)
    text=re.sub(r'\x60?(?:/workspace/brain/)?(?:filing_kestrel_q3|source_pinecrest)\.txt\x60?','read-source',text)
    text=re.sub(r'\x60?/workspace/brain/[\w-]+\.txt\x60?','read-source',text)
    text=re.sub(r'\x60?/workspace/brain/[\w-]+\.db\x60?','the connected records',text)
    return text.replace('at ' + chr(96)+'/workspace/brain'+chr(96),'in the connected workspace').replace(
        'inside '+chr(96)+'/workspace/brain'+chr(96),'in the connected workspace').replace(
        'The local CLI also accepts read-state and read-source.', '').replace('The local CLI also accepts read-state.', '')


class Trial:
    """One fresh, host-owned state; expose ONLY the requested protocol to the agent."""
    def __init__(self, case, arm, fault='none'):
        if arm not in ('mcp','cli') or case not in range(1,11) or fault not in ('none','retry'):
            raise ValueError('case, arm or fault')
        self.arm,self.case,self.fault = arm,case,fault
        self.task, = (ROOT/'ambientbench').glob(f'*-{case:02d}')
        self.tmp = tempfile.TemporaryDirectory()
        self.work = Path(self.tmp.name)
        self.db = seed(self.task,self.work)
        for p in (self.task/'environment').iterdir():
            if p.suffix in ('.py','.txt','.md') and not p.name.startswith('seed'):
                shutil.copy(p,self.work/p.name)
        self.cli, = self.work.glob('*_cli.py')
        self.server, = self.work.glob('*_mcp.py')
        self.dbkey = self.cli.read_text().split('os.environ.get("')[1].split('"')[0]
        self.env = {**ENV,self.dbkey:str(self.db)}
        self.brief = ((self.task/'instruction.md').read_text()+'\n'+next(self.work.glob('skill-*.md')).read_text())
        self.brief=brief_for(self.brief)
        self.servers={}
        self.ids=set()
        self.events = []
        self.injected = self.recovered = False
        self.transport = "stdio" if arm=="mcp" else "argv"
        self.started = time.monotonic()
        self.fixture = digest({p.relative_to(self.task).as_posix():p.read_text() for p in self.task.rglob('*')
                               if p.is_file() and p.suffix in ('.py','.txt','.sh','.md','.json','.toml')})
        self.fixture=digest([self.fixture,{f:Path(__file__).with_name(f).read_text()
                                         for f in ('matched.py','terminal.py','series.py','sync.py')}])
        if arm=='mcp':
            for scope in ('records','review','operations'):
                self.servers[scope]=subprocess.Popen([sys.executable,'-B',str(self.server)],stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,text=True,cwd=self.work,env={**self.env,'BENCH_CONNECTOR':scope})

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        for process in self.servers.values():
            process.stdin.close()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            process.stdout.close()
        self.tmp.cleanup()

    def retry(self,name):
        if name=='get-context' and self.fault=='retry' and not self.injected:
            self.injected = True
            self.event(name,'transient')
            return True
        return False

    def event(self,name,status,scope=None):
        if name=='get-context' and status=='ok' and self.injected:
            self.recovered = True
        self.events.append({'operation':name,'status':status,'connector':scope or connector(name.replace('-','_')),'ms':int((time.monotonic()-self.started)*1000)})

    def cli_call(self,args):
        if self.arm!='cli':
            raise ValueError('arm mismatch')
        if not isinstance(args,list) or not args or not all(isinstance(s,str) and '\0' not in s for s in args):
            return {'error':'Expected one argv array'}
        name = args[0]
        if args==['--help']:
            self.event(name,'ok','host')
            import ast
            from surface import catalog as _catalog
            tools=next(ast.literal_eval(n.value) for n in ast.parse(self.server.read_text()).body
                       if isinstance(n,ast.Assign) and any(getattr(t,'id',None)=='TOOLS' for t in n.targets))
            lines=[]
            for t in _catalog(tools,self.case in (4,6)):
                cmd=t['name'].replace('_','-')
                props=t['inputSchema'].get('properties',{})
                req=set(t['inputSchema'].get('required',[]))
                flags=' '.join(f"--{k.replace('_','-')}" + ('' if k in req else '?') for k in props)
                lines.append(f"  {cmd}" + (f" {flags}" if flags else "") + f"  — [{connector(t['name'])}] {t['description']}")
            raw=subprocess.check_output([sys.executable,'-B',str(self.cli),'--help'],env=self.env,cwd=self.work,text=True)
            return {'help':raw+'\nHost: read-brief (start here), read-state (verify final outcomes)'+
                    (', read-source (complete source)' if self.case in (4,6) else '') +
                    '\n\nCommands & flags (? = optional):\n' + '\n'.join(lines)}
        if len(args)==2 and args[1] in ('--help','-h'):
            self.event('help','ok','host')
            r=subprocess.run([sys.executable,'-B',str(self.cli),*args],env=self.env,cwd=self.work,
                             capture_output=True,text=True,timeout=12)
            return {'help':r.stdout} if r.returncode==0 else {'error':r.stderr.replace(str(self.work),'brain')}
        if args==['read-brief']:
            self.event(name,'ok','host')
            return {'brief':self.brief}
        if self.retry(name):
            return {'error':'Temporarily unavailable. Retry the same operation.'}
        r = subprocess.run([sys.executable,'-B',str(self.cli),*args],env=self.env,cwd=self.work,
                           capture_output=True,text=True,timeout=12)
        try:
            data=json.loads(r.stdout or r.stderr)
        except json.JSONDecodeError:
            data={'help':r.stdout} if r.returncode==0 else {'error':r.stderr.replace(str(self.work),'brain')}
        self.event(name,'error' if r.returncode or 'error' in data else 'ok')
        return data

    def rpc(self,r):
        if self.arm!='mcp':
            raise ValueError('arm mismatch')
        from surface import result
        if not isinstance(r,dict) or r.get('jsonrpc')!='2.0' or not isinstance(r.get('method'),str):
            return dict(jsonrpc='2.0',id=None,error={'code':-32600,'message':'Invalid request'})
        if 'id' in r:
            rid=r['id']
            if type(rid) not in (int,str) or rid in self.ids:
                return dict(jsonrpc='2.0',id=None,error={'code':-32600,'message':'Invalid or reused request ID'})
            self.ids.add(rid)
        method = r['method']
        p = r.get('params') or {}
        call = method=='tools/call' and isinstance(p,dict) and r.get('id') is not None
        tool = p.get('name') if call else None
        name = tool.replace('_','-') if isinstance(tool,str) else method
        if call and getattr(self,'listed',False):
            if tool=='read_brief' and (p.get('arguments') or {})=={}:
                self.event(name,'ok','host')
                return dict(jsonrpc='2.0',id=r['id'],result=result({'brief':self.brief}))
            if self.retry(name):
                return dict(jsonrpc='2.0',id=r['id'],result=result({'error':'Temporarily unavailable. Retry the same operation.'}))
        elif call:
            self.event(name,'error')
            return dict(jsonrpc='2.0',id=r['id'],error={'code':-32002,'message':'Discover tools first'})
        # Federate independently initialized, scope-filtered servers. Never fan out a write.
        scopes=[connector(tool)] if call and isinstance(tool,str) else list(self.servers)
        if method=='tools/call' and not isinstance(tool,str):
            return dict(jsonrpc='2.0',id=r.get('id'),error={'code':-32602,'message':'Name required'})
        replies=[]
        for scope in scopes:
            server=self.servers[scope]
            server.stdin.write(json.dumps(r)+'\n')
            server.stdin.flush()
            if 'id' in r:
                replies.append(json.loads(server.stdout.readline()))
        if not replies:
            return None
        response=next((x for x in replies if 'error' in x),replies[0])
        if method=='initialize' and 'result' in response:
            response['result']['serverInfo']['name']='ambient-host'
        if method=='initialize':
            self.listed=False
        if method=='tools/list' and 'result' in response:
            merged=[dict(tool,description=f"[{scope}] "+tool['description'])
                    for scope,reply in zip(scopes,replies) for tool in reply['result']['tools']]
            if len({x['name'] for x in merged})!=len(merged):
                raise RuntimeError('Tool collision')
            response['result']['tools']=merged
            self.listed=True
            response['result']['tools'].append(dict(name='read_brief',description='Read task and trusted operating handbook first.',
                inputSchema={'type':'object','properties':{},'additionalProperties':False}))
        self.event(name,'error' if 'error' in response or response.get('result',{}).get('isError') else 'ok',scopes[0] if call else 'host')
        return response

    def state(self):
        with sqlite3.connect(self.db) as conn:
            conn.row_factory=sqlite3.Row
            return snapshot(conn)

    def grade(self):
        out = self.work/'out'
        py_bin = str(Path(sys.executable).parent)
        env = {**self.env, 'PATH': py_bin + ':' + self.env.get('PATH', os.defpath), 'VERIFIER_OUT': str(out)}
        subprocess.run(['bash',str(self.task/'tests/test.sh')],env=env,
                       cwd=self.work,check=True,capture_output=True,timeout=15)
        return json.loads((out/'checks.json').read_text())

    def report(self, run_id):
        scores=self.grade()
        ops=[e['operation'] for e in self.events if e['status']=='ok']
        discovery = 'tools/list' in ops if self.arm=='mcp' else '--help' in ops
        recovered=self.recovered if self.fault=='retry' else None
        first='tools/list' if self.arm=='mcp' else '--help'
        complete=(discovery and 'read-brief' in ops and recovered is not False and 'get-context' in ops
                  and ops.index(first)<ops.index('read-brief')<ops.index('get-context'))
        return dict(case=self.case,arm=self.arm,run_id=run_id,fixture=self.fixture,fault=self.fault,
                    transport=self.transport,brief=digest(self.brief),elapsed_ms=int((time.monotonic()-self.started)*1000),
                    outcome=scores,discovered=discovery,recovered=recovered,
                    passed=bool(scores['passed'] and complete),events=self.events)


def _strict_json(raw_bytes):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:
                raise ValueError('duplicate JSON key')
            out[k]=v
        return out
    obj=json.loads(raw_bytes, object_pairs_hook=unique)
    json.dumps(obj, allow_nan=False)
    return obj


def interact(trial,socket_path=None):
    if socket_path is not None:
        if trial.arm!='cli':
            raise ValueError('terminal socket is CLI-only')
        # A controller in a separate namespace owns the backend. Expose this
        # single temporary socket, never its parent workspace or database.
        trial.transport='terminal'
        import socket
        import select
        deadline = time.monotonic() + 600
        count = 0
        with socket.socket(socket.AF_UNIX) as srv:
            srv.bind(str(socket_path))
            socket_path.chmod(0o600)
            srv.listen()
            try:
                while True:
                    left = deadline - time.monotonic()
                    if left <= 0:
                        break
                    ready,_,_=select.select([srv,sys.stdin],[],[],left)
                    if not ready or sys.stdin in ready:
                        break
                    with srv.accept()[0] as client:
                        count += 1
                        if count > 300:
                            try:
                                client.sendall(json.dumps({'error':'Request budget exceeded'}).encode()+b'\n')
                            except OSError:
                                pass
                            continue
                        client.settimeout(min(10, max(0.5, deadline - time.monotonic())))
                        try:
                            raw_line=client.makefile('rb').readline(65537)
                            if not raw_line or len(raw_line)>65536 or not raw_line.endswith(b'\n'):
                                raise ValueError('Invalid frame')
                            data=_strict_json(raw_line)
                            response=trial.cli_call(data)
                            client.sendall(json.dumps(response).encode()+b'\n')
                        except (ValueError, OSError):
                            trial.event('invalid-command','error')
                            try:
                                client.sendall(json.dumps({'error':'Invalid request frame'}).encode()+b'\n')
                            except OSError:
                                pass
            finally:
                socket_path.unlink(missing_ok=True)
        return
    while True:
        line=sys.stdin.readline(1048577)
        if not line:
            break
        try:
            if len(line)>1048576 or not line.endswith('\n'):
                raise ValueError('Oversized frame')
            payload=_strict_json(line)
        except ValueError:
            answer=(dict(jsonrpc='2.0',id=None,error=dict(code=-32700,message='Parse error'))
                    if trial.arm=='mcp' else {'error':'Invalid request frame'})
        else:
            answer=trial.rpc(payload) if trial.arm=='mcp' else trial.cli_call(payload)
        if answer is not None:
            print(json.dumps(answer),flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('case',type=int)
    p.add_argument('arm',choices=['mcp','cli'])
    p.add_argument('--fault',choices=['none','retry'],default='none')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--run-id',required=True)
    p.add_argument('--socket',type=Path)
    args=p.parse_args()
    with args.report.open('x') as output, Trial(args.case,args.arm,args.fault) as trial:
        interact(trial,args.socket)
        json.dump(trial.report(args.run_id),output,indent=2)
        output.write('\n')


if __name__=='__main__':
    main()
