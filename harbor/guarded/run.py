"""Trusted entrypoint. Keep controller arguments, stderr, reports and locks private."""
import argparse
import os
from pathlib import Path
import platform
import re
import sys
import time
from isolation import BASE, ROOT, Evidence, audit, decode, docker, image_for, manifest, raw, sha
from ambient import Guarded
from transport import ambient_cli, frames
import seam
from replay import files


def task_for(label):
    if not re.fullmatch('[AS](0[1-9]|10)',label):
        raise ValueError('case must be A01-A10 or S01-S10')
    task,=(ROOT/('ambientbench' if label[0]=='A' else 'seambench')).glob('*-'+label[1:])
    return task


def freeze(labels,path,build):
    records={}
    for label in labels:
        task=task_for(label)
        image=image_for(task,build) if label.startswith('S') else BASE
        iid=docker('image','inspect','-f','{{.Id}}',image)[1].decode().strip()
        records[label]=dict(image=iid,manifest=sha(raw(manifest(task))))
    lock=dict(cases=records,platform=platform.machine(),python=sys.version,docker=docker('version','-f','{{.Server.Version}}')[1].decode().strip())
    with path.open('xb') as f:
        f.write(raw(lock))
    print(sha(raw(lock)))


def checkpoint(folder,step,previous,run_id,arm,lock,seed,seconds):
    if step==1:
        folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    else:
        outcome=audit(folder/f'wake-{step-1}',previous)
        if (outcome.get('run_id')!=run_id or outcome.get('arm')!=arm or outcome.get('lock')!=lock
                or outcome.get('seed')!=seed or outcome.get('seconds')!=seconds or outcome.get('label')!='A09'
                or outcome['status']!='completed' or outcome.get('step')!=step-1 or outcome.get('checkpoint')!=sha((folder/f'{step-1}.db').read_bytes())
                or outcome.get('step_report')!=sha((folder/f'{step-1}.json').read_bytes())):
            raise ValueError('bad prior checkpoint')


def ambient_job(a,ev,n,deadline):
    with Guarded(n,a.arm,a.fault,ev) as t:
        before=t.begin(a.step,a.seed,a.out)
        if a.arm=='mcp':
            for i,request in enumerate(frames(deadline)):
                if i>=300 or time.monotonic()>deadline:
                    raise TimeoutError('agent budget')
                reply=t.rpc(request)
                if time.monotonic()>deadline:
                    raise TimeoutError('connector deadline')
                if reply is not None:
                    print(raw(reply).decode(),flush=True)
        else:
            ambient_cli(t,ev,deadline)
        over=time.monotonic()>deadline
        outcome=t.finish(a.run_id,a.step,a.seed,a.out,before)
        if over:
            outcome.update(passed=False,timeout=True)
        return outcome


def execute(a):
    task=task_for(a.case)
    n=int(a.case[1:])
    if a.case.startswith('S') and (a.arm!='cli' or a.fault!='none'):
        raise ValueError('SeamBench uses only the terminal repair protocol')
    if not a.step and (a.seed is not None or a.previous is not None):
        raise ValueError('seeds and predecessor receipts are for scheduled episodes only')
    if a.step and bool(a.previous)!=(a.step>1):
        raise ValueError('incorrect predecessor specification')
    if a.step and (a.case!='A09' or a.seed is None or a.fault!='none'):
        raise ValueError('use A09 with a seed and scheduled faults')
    if a.seconds not in range(1,3601):
        raise ValueError('invalid time limit')
    data=a.lock.read_bytes()
    if sha(data)!=a.anchor:
        raise ValueError('untrusted lock')
    frozen=decode(data)
    record=frozen['cases'][a.case]
    if (sha(raw(manifest(task)))!=record['manifest'] or frozen['python']!=sys.version
            or frozen['platform']!=platform.machine()
            or frozen['docker']!=docker('version','-f','{{.Server.Version}}')[1].decode().strip()):
        raise ValueError('fixture, runtime or evaluator drift')
    if docker('image','inspect','-f','{{.Id}}',record['image'])[1].decode().strip()!=record['image']:
        raise ValueError('missing or mismatched runtime image')
    if a.case[0]=='A' and docker('image','inspect','-f','{{.Id}}',BASE)[1].decode().strip()!=record['image']:
        raise ValueError('wrong ambient image')
    if a.step:
        checkpoint(a.out,a.step,a.previous,a.run_id,a.arm,a.anchor,a.seed,a.seconds)
    ev=Evidence(a.out/f'wake-{a.step}' if a.step else a.out,task,a.case,a.arm)
    if sha(raw(ev.files))!=record['manifest']:
        raise RuntimeError('source changed since preflight')
    ev.record('configuration',lock=a.anchor,image=record['image'],run_id=a.run_id,seconds=a.seconds,
              fault=a.fault,seed=a.seed,step=a.step,prior=a.previous)
    deadline=time.monotonic()+a.seconds
    try:
        if a.case[0]=='A':
            outcome=ambient_job(a,ev,n,deadline)
        else:
            outcome=seam.run(task,n,record['image'],ev,deadline)
        outcome.setdefault('status','timeout' if outcome.get('timeout') else 'completed')
    except TimeoutError:
        outcome=dict(passed=False,status='timeout')
    except Exception as exc:
        # Always retain failures. Never count an infrastructure exception as a successful negative control.
        ev.record('abort',error=type(exc).__name__)
        outcome=dict(passed=False,status='unresolved',error=type(exc).__name__)
    outcome.update(seed=a.seed,step=a.step,label=a.case,run_id=a.run_id,arm=a.arm,lock=a.anchor,seconds=a.seconds)
    anchor=ev.close(outcome)
    audit(ev.folder,anchor)
    print(raw(dict(receipt=anchor,status=outcome['status'])).decode(),file=sys.stderr)
    if outcome['status']!='completed':
        raise SystemExit(2)


def paired(left,right):
    from compare import compare
    if ({r.get('arm') for r in (left,right)}!={'cli','mcp'} or left['label'][0]!='A'
            or any(left[k]!=right[k] for k in ('label','lock','seconds','run_id','seed','step'))
            or left['step'] is not None or any(r['status']!='completed' for r in (left,right))):
        raise ValueError('incomplete or unmatched single-wake trial')
    return compare([left,right])


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='cmd',required=True)
    b=sub.add_parser('freeze')
    b.add_argument('lock',type=Path)
    b.add_argument('labels',nargs='+')
    b.add_argument('--allow-build-network',action='store_true')
    r=sub.add_parser('run')
    r.add_argument('case')
    r.add_argument('arm',choices=['cli','mcp'])
    for name in ('lock','out'):
        r.add_argument('--'+name,type=Path,required=True)
    r.add_argument('--anchor',required=True)
    r.add_argument('--run-id',required=True)
    r.add_argument('--seconds',type=int,default=600)
    r.add_argument('--fault',choices=['none','retry'],default='none')
    r.add_argument('--step',type=int,choices=range(1,6))
    r.add_argument('--seed',type=int)
    r.add_argument('--previous')
    v=sub.add_parser('audit')
    v.add_argument('folder',type=Path)
    v.add_argument('anchor')
    pair=sub.add_parser('pair')
    for arm in ('left','right'):
        pair.add_argument(arm,type=Path)
        pair.add_argument(arm+'_anchor')
    h=sub.add_parser('brief')
    h.add_argument('case')
    a=p.parse_args()
    if a.cmd=='freeze':
        freeze(a.labels,a.lock,a.allow_build_network)
    elif a.cmd=='run':
        execute(a)
    elif a.cmd=='pair':
        print(raw(paired(audit(a.left,a.left_anchor),audit(a.right,a.right_anchor))).decode())
    elif a.cmd=='audit':
        print(raw(audit(a.folder,a.anchor)).decode())
    else:
        task=task_for(a.case)
        if a.case.startswith('S'):
            n=int(a.case[1:])
            print((task/'instruction.md').read_text())
            print('Guarded replay: only these files are submitted:',', '.join(files(n)))
            if n in (6,9,10):
                print('Save all required schema changes as SQL in /workspace/app/repair.sql. No psql commands.')
            if n==4:
                print('Respect API_DB for replay. Use the supplied base URL; GET must precede capture.')
            if n==5:
                print('Only the CLI is enabled in this arm. State is remote.')
        else:
            print('Discover with tools/list (MCP) or python3 /client.py --help (CLI), then read_brief or read-brief.')


if __name__=='__main__':
    main()
