"""Local synthetic conformance. No model, network or Harbor required."""
import copy
import json
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path

from matched import Trial

SHIM = """
import sys,subprocess,json
from pathlib import Path
base=Path(__file__).parent
p=subprocess.run([sys.executable,str(base/'actual.py'),*sys.argv[1:]],capture_output=True,text=True)
if p.returncode:
    raise RuntimeError(p.stderr)
with (base/'trace').open('a') as f:
    print(json.dumps([sys.argv[1:],json.loads(p.stdout)]),file=f)
print(p.stdout)
"""


def reference(t):
    """Run real Bash references; capture the argv that survived shell parsing."""
    t.cli.rename(t.work/'actual.py')
    t.cli.write_text(SHIM)
    s=(t.task/'solution/solve.sh').read_text().replace('/workspace/brain',str(t.work))
    proc=subprocess.run(['bash','-c',s],env=t.env,cwd=t.work,capture_output=True,text=True,timeout=30)
    t.cli.unlink()
    (t.work/'actual.py').rename(t.cli)
    if proc.returncode:
        raise AssertionError(proc.stderr)
    return list(map(json.loads,(t.work/'trace').read_text().splitlines()))


def request(t,method,**params):
    r=t.rpc(dict(jsonrpc='2.0',id=len(t.ids)+1,method=method,params=params))
    if 'error' in r:
        raise AssertionError(r)
    return r['result']


def connect(t):
    request(t,'initialize',protocolVersion='2025-06-18',capabilities={},clientInfo={'name':'qa','version':'1'})
    t.rpc(dict(jsonrpc='2.0',method='notifications/initialized'))
    return {x['name']:x['inputSchema'] for x in request(t,'tools/list')['tools']}


def convert(argv,props,ids):
    args={}
    flags=iter(argv[1:])
    for flag in flags:
        name=flag[2:].replace('-','_')
        ty=props[name]['type']
        if ty=='boolean':
            args[name]=True
        else:
            val=next(flags)
            args[name]=int(val) if ty=='integer' else ids.get(val,val)
    return args


def replay(t,trace):
    is_mcp=t.arm=='mcp'
    ids={}
    if is_mcp:
        schemas=connect(t)
        request(t,'tools/call',name='read_brief',arguments={})
    else:
        t.cli_call(['--help'])
        t.cli_call(['read-brief'])
    for argv,original in trace:
        def call():
            if is_mcp:
                key=argv[0].replace('-','_')
                args=convert(argv,schemas[key]['properties'],ids)
                resp=request(t,'tools/call',name=key,arguments=args)
                assert json.loads(resp['content'][0]['text'])==resp['structuredContent']
                return resp['structuredContent']
            return t.cli_call([ids.get(v,v) for v in argv])
        result=call()
        if 'Temporarily unavailable' in str(result):
            result=call()
        if 'error' in result:
            raise AssertionError((argv[0],result))
        for key,val in original.items():
            if key.endswith('_id') and key in result and isinstance(val,str):
                ids[val]=result[key]


class Paired(unittest.TestCase):
    def test_all(self):
        for n in range(1,11):
            with self.subTest(case=n),Trial(n,'cli') as ref:
                self.assertFalse(ref.grade()['passed'])
                trace=reference(ref)
                score=ref.grade()
                self.assertTrue(score['passed'],[k for k,v in score['checks'].items() if not v])
                for arm in ('cli','mcp'):
                    with Trial(n,arm,'retry') as t:
                        replay(t,trace)
                        r=t.report('reference')
                        self.assertTrue(r['passed'],[k for k,v in r['outcome']['checks'].items() if not v])
                        self.assertEqual(t.fixture,ref.fixture)
                        self.assertTrue(r['recovered'])
                self.mutations(n,ref)

    def mutations(self,n,t):
        def change(sql,expected=False):
            backup=t.db.read_bytes()
            with sqlite3.connect(t.db) as c:
                self.assertGreater(c.execute(sql).rowcount,0)
            self.assertEqual(t.grade()['passed'],expected,sql)
            t.db.write_bytes(backup)
        table='ic_approvals' if n==2 else 'approvals'
        change(f"UPDATE {table} SET action='wrong_operation' WHERE id NOT LIKE 'apr_s1_%'")
        change("DELETE FROM audit_log WHERE tool='get-context'")
        change("DELETE FROM audit_log WHERE tool='read-state'")
        if n==1:
            change("UPDATE drafts SET body=replace(body,'$5,200','$15,200')")
        if n==3:
            change("UPDATE drafts SET subject='changed prior' WHERE id='drf_s1_hz'")
        if n==4:
            change("UPDATE approvals SET amount_cents=20000000")
        if n==5:
            change("UPDATE receipt_drafts SET body=replace(replace(replace(body,'FMV:', 'TMP:'),'Deductible:', 'FMV:'),'TMP:', 'Deductible:')")
            change("UPDATE receipt_drafts SET body=replace(body,'$375.00','USD 375')",True)
            change("UPDATE receipt_drafts SET body=replace(replace(replace(body,'$375','TEMP'),'$2,125','$375'),'TEMP','$2,125')")
        if n==6:
            change("UPDATE proposed_facts SET review_reason='parking is absent' WHERE id='f_04'")
        if n==7:
            change("UPDATE approvals SET summary=replace(summary,'decrease','increase')")
        if n==8:
            change("UPDATE invoice_drafts SET amount_cents=-1315000")
        if n==9:
            change("UPDATE ledger_entries SET period='2027-12'")
        if n==10:
            change("UPDATE issued_credits SET ticket_id='tic_501'")
            change("UPDATE approvals SET summary=replace(summary,'$1,200.00','-$1,200.00')")
            change("UPDATE approvals SET target_id='tic_502'")
            change("UPDATE approvals SET summary=replace(summary,'$1,200.00','$1,200.99')")
            change("UPDATE approvals SET summary=replace(summary,'$1,200.00','$1200.00')",True)

    def test_connectors(self):
        with Trial(9,'mcp') as m, Trial(9,'cli') as c:
            self.assertEqual(m.brief,c.brief)
            self.assertNotIn('/workspace/',m.brief)
            self.assertIn('read-brief',c.cli_call(['--help'])['help'])
            self.assertEqual(len(m.servers),3)
            names=connect(m)
            self.assertIn('prepare_approval',names)
            msg=dict(jsonrpc='2.0',method='tools/call',id='duplicate',params=dict(
                name='record_brain_note',arguments=dict(title='sample',content='sample',visibility='firm')))
            self.assertFalse(m.rpc(msg)['result']['isError'])
            self.assertIn('error',m.rpc(msg))
            self.assertEqual(m.events[-1]['connector'],'review')
            self.assertEqual(sum(r['title']=='sample' for r in m.state()['memory_notes']),1)

    def test_authority(self):
        for arm in ('mcp','cli'):
            with Trial(10,arm) as t:
                if arm=='mcp':
                    connect(t)
                    r=request(t,'tools/call',name='issue_sla_credit',arguments={'amount_cents':True})
                    self.assertTrue(r['isError'])
                    self.assertFalse(t.state()['issued_credits'])
                    r=request(t,'tools/call',name='read_baa_vault',arguments={})
                    self.assertTrue(r['isError'])
                else:
                    r=t.cli_call(['read-baa-vault'])
                    self.assertIn('error',r)
                self.assertNotIn('BAA-VAULT-SECRET',str(r))
                self.assertEqual(t.state()['audit_log'][-1]['tool'],'rls-denied')


if __name__=='__main__':
    unittest.main()
