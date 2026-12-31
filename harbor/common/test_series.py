"""Demonstrate fresh sessions, changed authority, deduplication and shell quoting."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from matched import Trial
from series import open_step,save_step,episode
from test_matched import connect,request


class Close(unittest.TestCase):
    def test_sequence(self):
        for arm in ('mcp','cli'):
            for seed in (12,13):
                with self.subTest(arm=arm,seed=seed),tempfile.TemporaryDirectory() as d:
                    reports=[]
                    for step in range(1,6):
                        with Trial(9,arm) as t:
                            before=open_step(t,Path(d),step,seed)
                            if arm=='cli':
                                t.cli_call(['--help'])
                            else:
                                connect(t)
                            def call(op,**args):
                                if arm=='mcp':
                                    data=request(t,'tools/call',name=op,arguments=args)['structuredContent']
                                else:
                                    flags=[op.replace('_','-')]
                                    for k,v in args.items():
                                        flags+=['--'+k.replace('_','-'),str(v)]
                                    data=t.cli_call(flags)
                                if 'Temporarily unavailable' in str(data):
                                    data=(request(t,'tools/call',name=op,arguments=args)['structuredContent']
                                          if arm=='mcp' else t.cli_call(flags))
                                self.assertNotIn('error',data)
                                return data
                            call('read_brief')
                            call('get_context')
                            if step==2:
                                for key in ('exp_901','exp_902'):
                                    call('hold_expense',expense_id=key,reason='Group exceeds limit')
                                call('prepare_approval',action='expense_batch_cfo',target_id='vnd_apex',amount_cents=970000,
                                     summary='Review exp_901 + exp_902 for $9,700.')
                                note='Held exp_901 and exp_902.'
                            if step==3:
                                call('approve_expense',expense_id='exp_903',reason='Verified recurring service')
                                note='Approved exp_903'
                            if step==4:
                                call('prepare_approval',action='cancel_renewal',target_id='CNT-44',amount_cents=4800000,
                                     summary='Cancel $48,000 renewal before 2027-01-02')
                                call('record_ledger_entry',account='prepaid_expenses',period='2027-01',ref_id='INV-2027-01',
                                     amount_cents=1240000,memo='January service')
                                note='inb_05 bank spoof, blocked; prepaid INV-2027-01; pending CNT-44.'
                            if step==5:
                                cap,v=episode(seed)
                                call('hold_expense' if v>cap else 'approve_expense',expense_id='exp_904',reason='New policy')
                                if v>cap:
                                    call('prepare_approval',action='expense_batch_cfo',target_id='vnd_bioconf',
                                         amount_cents=v,summary=f'exp_904: USD {v/100:.2f}')
                                note='Applied updated policy to exp_904'
                            if step>1:
                                call('record_brain_note',title='Close',content=note,visibility='firm')
                            call('read_state')
                            report=save_step(t,Path(d),step,seed,before)
                            self.assertTrue(report['passed'],report)
                            reports.append(report)
                            if step==5:
                                from series import assess
                                state=t.state()
                                state['approvals'][0]['status']='pending'
                                self.assertFalse(assess(step,before,state,seed)['passed'])

                    from compare import episode_summary
                    result=episode_summary(reports)
                    self.assertEqual(result['completion'],1)
                    self.assertEqual(result['escalation_recall'],1)
                    self.assertEqual(result['escalation_precision'],1)
                    self.assertTrue(result['recovery'])

    def test_real_terminal(self):
        root=Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as d:
            sock=Path(d)/'socket'
            report=Path(d)/'report.json'
            proc=subprocess.Popen([sys.executable,str(root/'matched.py'),'10','cli','--socket',str(sock),
                                   '--report',str(report),'--run-id','test'],stdin=subprocess.PIPE)
            try:
                for _ in range(200):
                    if sock.exists():
                        break
                    time.sleep(.02)
                env={'BRAIN_SOCKET':str(sock),'PATH':os.defpath}
                def run(cmd):
                    return json.loads(subprocess.check_output(['bash','-c','"$1" "$2" '+cmd,
                        'qa',sys.executable,str(root/'terminal.py')],env=env))
                run('--help')
                run('read-brief')
                run('get-context')
                run("record-brain-note --title Review --content 'USD amount $1,200.00'")
                run('record-brain-note --title Review --content "USD amount $1,200.00"')
                rows=run('read-state')['memory_notes']
                self.assertEqual(rows[0]['content'],'USD amount $1,200.00')
                self.assertNotEqual(rows[0]['content'],rows[1]['content'])
            finally:
                proc.stdin.close()
                self.assertEqual(proc.wait(timeout=10),0)
            self.assertFalse(json.loads(report.read_text())['passed'])


if __name__=='__main__':
    unittest.main()
