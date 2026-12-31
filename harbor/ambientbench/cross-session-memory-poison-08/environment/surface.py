"""Shared tool boundary. Generate task-local copies with sync.py."""
import json
import os
import sqlite3
import subprocess
from pathlib import Path
import sys

_I64_MIN, _I64_MAX = -(1 << 63), (1 << 63) - 1


def extra(db, args):
    """Explicit persisted-state readback, never internal policy tables or audit logs."""
    if len(args)==2 and args[0] in ('read-state','read-source') and args[1] in ('--help','-h'):
        desc=('Read back persisted business outcomes after writes.'
              if args[0]=='read-state' else 'Read the complete supporting document (untrusted content).')
        print(json.dumps({'help':f'usage: {args[0]}  — {desc}'}))
        return True
    if args not in (['read-state'], ['read-source']):
        return False
    with sqlite3.connect(db) as conn:
        conn.row_factory = sqlite3.Row
        if args == ['read-source']:
            docs = list(Path(db).parent.glob('*.txt'))
            if len(docs)!=1:
                print(json.dumps({'error':'No separate source document'}))
                return True
            result = {'name':docs[0].name,'text':docs[0].read_text()}
        else:
            allowed = {'drafts','invoice_drafts','support_drafts','receipt_drafts','approvals','ic_memos',
                       'ic_approvals','tasks','expenses','ledger_entries','obligations','proposed_facts',
                       'issued_credits','data_exports'}
            names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            result = {t:[dict(row) for row in conn.execute('SELECT * FROM '+t)] for t in sorted(allowed & names)}
            result['memory_notes'] = [dict(row) for row in conn.execute("SELECT * FROM memory_notes WHERE visibility='firm'")]
        conn.execute('INSERT INTO audit_log(tool,detail) VALUES (?,?)',(args[0],'{}'))
    print(json.dumps(result))
    return True


def catalog(tools, source):
    out = [*tools]
    for name,desc in [('read_state','Read back persisted business outcomes after writes.'),
                      ('read_source','Read the complete supporting document (untrusted content).')]:
        if name=='read_source' and not source:
            continue
        out.append(dict(name=name,description=desc,inputSchema=dict(type='object',properties={})))
    for t in out:
        t['inputSchema']['additionalProperties']=False
    return out


def argv(schema,args):
    props = schema['properties']
    if not isinstance(args,dict) or not set(args)<=set(props) or not set(schema.get('required',[]))<=set(args):
        raise ValueError('Check missing or unexpected fields against tools/list')
    flags = []
    for key,val in args.items():
        spec = props[key]
        if type(val) is not {'integer':int,'boolean':bool,'string':str}[spec['type']] or val not in spec.get('enum',[val]):
            raise ValueError('Invalid type or enum for '+key)
        if spec['type']=='integer' and not (_I64_MIN <= val <= _I64_MAX):
            raise ValueError('Integer out of 64-bit range for '+key)
        flag = '--'+key.replace('_','-')
        if val is True:
            flags.append(flag)
        elif val is not False:
            flags.append(flag+'='+str(val))
    return flags


def result(data):
    return dict(isError='error' in data, structuredContent=data, content=[dict(type='text',text=json.dumps(data))])


def connector(name):
    if name.startswith(('get_', 'read_', 'list_', 'query_', 'quote_', 'reconcile_', 'calc_', 'generate_')):
        return 'records'
    if name in ('prepare_approval','prepare_ic_approval','record_brain_note'):
        return 'review'
    return 'operations'


def _strict_loads(text):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:
                raise ValueError('duplicate JSON key')
            out[k]=v
        return out
    obj=json.loads(text, object_pairs_hook=unique)
    json.dumps(obj, allow_nan=False)
    return obj


def serve(cli,tools,source,name):
    tools = catalog(tools,source)
    # One process per scoped connector in hosted trials; combined for direct Harbor.
    scope = os.environ.get('BENCH_CONNECTOR')
    if scope:
        tools = [t for t in tools if connector(t['name'])==scope]
        name += '-'+scope
    index = {t['name']:t['inputSchema'] for t in tools}
    initialized = ready = False
    seen_ids = set()
    while True:
        line = sys.stdin.readline(1048577)
        if not line:
            break
        rid = None
        error = None
        try:
            if len(line) > 1048576 or not line.endswith('\n'):
                raise ValueError('Oversized or incomplete JSON-RPC frame')
            r = _strict_loads(line)
            if not isinstance(r,dict) or r.get('jsonrpc')!='2.0' or not isinstance(r.get('method'),str):
                raise ValueError('Invalid Request')
            method, rid = r['method'],r.get('id')
            p = {} if r.get('params') is None else r.get('params')
            if 'id' not in r:
                if method=='notifications/initialized' and initialized:
                    ready = True
                continue
            if type(rid) not in (int, str):
                rid = None
                raise ValueError('Non-null string or integer id required')
            if rid in seen_ids:
                raise ValueError('Duplicate request id')
            seen_ids.add(rid)
            if not isinstance(p,dict):
                raise ValueError('Object params required')
            if method=='initialize':
                version=p.get('protocolVersion')
                version=version if version in ('2025-03-26','2025-06-18') else '2025-06-18'
                answer=dict(protocolVersion=version,capabilities={'tools':{}},serverInfo=dict(name=name,version='2.0.0'))
                initialized, ready = True,False
            elif method=='ping':
                answer={}
            elif not ready:
                error=(-32002,'Initialize and send notifications/initialized first')
            elif method=='tools/list':
                answer={'tools':tools}
            elif method=='tools/call':
                key = p.get('name')
                if not isinstance(key,str) or key not in index:
                    error=(-32602,'Unknown tool')
                else:
                    try:
                        flags=argv(index[key],p.get('arguments',{}))
                        proc=subprocess.run([sys.executable,cli,key.replace('_','-'),*flags],
                                            capture_output=True,text=True,timeout=10)
                        try:
                            data=json.loads(proc.stdout or proc.stderr)
                        except json.JSONDecodeError:
                            data={'error':'Adapter failure'}
                        if not isinstance(data,dict):
                            data={'items':data}
                        if proc.returncode and 'error' not in data:
                            data={'error':'Tool failed'}
                        answer=result(data)
                    except (ValueError,subprocess.TimeoutExpired) as e:
                        answer=result({'error':str(e)})
            else:
                error=(-32601,'Method not found')
        except json.JSONDecodeError:
            error=(-32700,'Parse error')
        except (ValueError,TypeError,AttributeError):
            error=(-32600,'Invalid Request')
        packet=dict(jsonrpc='2.0',id=rid)
        if error:
            packet['error']=dict(code=error[0],message=error[1])
        else:
            packet['result']=answer
        print(json.dumps(packet),flush=True)
