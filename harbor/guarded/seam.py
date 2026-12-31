"""Host orchestrator. The agent exits before any of its bytes reach the replay."""
import re
import time

from isolation import Box, bind, docker, raw, sha, decode, task_limits
from replay import files, oracle, pristine, live, grade, Invalid, OUTPUT
from transport import Bridge, commands


def capture(n, box, ev):
    # S05 uses a tmpfs that vanishes on stop. Freeze the one bounded response
    # as untrusted bytes first. No executable artifacts are accepted for S05.
    if n==5:
        status,report,_=box.exec('python3','-I','-c',"""import os,stat,sys
try:
    fd=os.open('/workspace/ops/report.json',os.O_NOFOLLOW|os.O_RDONLY|os.O_NONBLOCK)
except OSError:
    sys.exit(2)
if not stat.S_ISREG(os.fstat(fd).st_mode) or os.fstat(fd).st_size>1048576:
    sys.exit(2)
sys.stdout.buffer.write(os.fdopen(fd,'rb').read(1048576))""",check=False,timeout=5)
    # Stop every process, including any left running after the last assistant turn.
    docker('kill',box.name,check=False)
    if docker('inspect','-f','{{.State.Status}}',box.name)[1].strip()!=b'exited':
        raise RuntimeError('author environment not stopped')
    result={}
    for i,path in enumerate(files(n)):
        try:
            data=(report if not status else None) if n==5 else box.read(path)
            if data is None or not data.strip():
                raise Invalid('missing submission')
            if n in OUTPUT and not isinstance(decode(data),dict):
                raise Invalid('invalid output')
            data.decode()
        except (UnicodeError,ValueError,RecursionError,RuntimeError) as exc:
            raise Invalid('unsafe artifact') from exc
        filename=f'artifact-{i}.bin'
        with (ev.folder/filename).open('xb') as out:
            out.write(data)
        ev.record('submitted',path=path,artifacts={filename:sha(data)})
        result[path]=data
    return result


def catalog(judge, ev, task, deadline, script):
    """Keep catalog state and the two real tools in the protected service."""
    def call(args):
        if (not isinstance(args,list) or not args or args[0] not in ('find-tools','run-tool','--help')
                or len(args)>8 or not all(isinstance(v,str) and '\0' not in v for v in args)):
            ev.record('invalid_catalog_call')
            return {'error':'expected catalog command'}
        ev.record('catalog_request',args=args)
        try:
            code,out,_=judge.exec('python3','-I','/workspace/ops/catalog_cli.py',*args,check=False,timeout=10)
            ev.record('catalog_result',status=code,output=sha(out))
            if code:
                return {'error':'invalid arguments'}
            if b'usage:' in out[:40]:
                return {'help':out.decode()}
            return decode(out)
        except (ValueError,UnicodeError,RecursionError,RuntimeError,TimeoutError):
            ev.record('catalog_error')
            return {'error':'invalid arguments'}
    with Bridge(call,ev,deadline) as b, b.box(*bind(task/'environment/session_history.jsonl','/history'),
                            '--tmpfs','/workspace/ops:mode=1777,size=8m','-w','/workspace/ops') as box:
        box.exec('cp','/client.py','catalog_cli.py')
        box.exec('cp','/history','session_history.jsonl')
        commands(box,ev,deadline,script)
        return capture(5,box,ev)


def run(task,n,image,ev,deadline,control=None):
    public=files(n)
    ev.record('image',id=image,artifacts_allowed=public)
    script=oracle(task,n) if control=='oracle' else ':' if control=='nop' else None
    mem,ver_timeout=task_limits(task)
    try:
        if n!=5:
            # Disposable developer system. No mount of host, judge, answer key or manager.
            with Box(image,command=('/docker-init/start.sh',) if n in (1,3,4,6,9,10) else ('sleep','infinity'),memory_mb=mem) as box:
                if n in (1,3,6,9,10):
                    box.exec('bash','-c','for i in {1..60}; do pg_isready -q && exit 0; sleep .25; done; exit 1')
                commands(box,ev,deadline,script)
                submitted=capture(n,box,ev)
        with pristine(image,task,n) as (judge,volume):
            if n==5:
                submitted=catalog(judge,ev,task,deadline,script)
            if n in OUTPUT:
                judge.write(OUTPUT[n],submitted[OUTPUT[n]])
            else:
                # Reject an entirely unchanged workspace without running buggy candidate services.
                if all(judge.exec('cat',p,check=False)[1]==data for p,data in submitted.items()):
                    raise Invalid('no repair')
            with live(judge,n,image,submitted,ev,volume,memory_mb=mem) as owner:
                result=grade(judge,n,owner,timeout=ver_timeout)
            ev.record('independent_verdict',checks=result['checks'])
            return result
    except Invalid as exc:
        return {'passed':False,'checks':{'valid_submission':False},'reason':str(exc)}
