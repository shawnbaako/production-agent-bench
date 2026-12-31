"""Host only. No Docker socket, inputs, reports, or verifier mounted in an agent."""
import hashlib
import io
import json
import os
from pathlib import Path
import selectors
import subprocess
import tarfile
import threading
import time
import tomllib
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = 'python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65'
MAX = 1024 * 1024


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(items):
    result = {}
    for k, v in items:
        if k in result:
            raise ValueError('duplicate JSON key')
        result[k] = v
    return result


def decode(data):
    value = json.loads(data, object_pairs_hook=unique)
    raw(value)  # reject nonfinite numbers, including overflow
    return value


def manifest(task):
    files = {}
    for root in (task, HERE, ROOT/'common'):
        for p in sorted(root.rglob('*')):
            if p.is_symlink():
                raise ValueError('fixture symlink')
            if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc':
                files[str(p.relative_to(ROOT))] = sha(p.read_bytes())
    return files


class Evidence:
    """Exclusive per-trial files outside the sandbox. Anchor digest belongs to supervisor."""
    def __init__(self, folder, task, label, arm):
        self.folder = folder
        folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.task, self.label, self.arm = task, label, arm
        self.files = manifest(task)
        self.start = time.monotonic_ns()
        self.lock = threading.Lock()
        self.seq, self.head = 0, None
        self.put('manifest.json', self.files)
        self.record('opened', manifest=sha(raw(self.files)))

    def put(self, name, value):
        with (self.folder/name).open('xb') as f:
            f.write(raw(value)+b'\n')
            f.flush()
            os.fsync(f.fileno())

    def record(self, kind, **data):
        with self.lock:
            event = dict(seq=self.seq, previous=self.head, case=self.label, arm=self.arm,
                         elapsed_ns=time.monotonic_ns()-self.start, kind=kind, data=data)
            self.put(f'{self.seq:06d}.event', event)
            self.seq += 1
            self.head = sha(raw(event))

    def close(self, outcome):
        if manifest(self.task) != self.files:
            raise RuntimeError('task or verifier changed during run')
        self.record('closed', result=sha(raw(outcome)))
        receipt = dict(events=self.seq, head=self.head, outcome=outcome)
        self.put('receipt.json', receipt)
        return sha(raw(receipt))


def audit(folder, anchor):
    receipt = decode((folder/'receipt.json').read_bytes())
    if sha(raw(receipt)) != anchor:
        raise ValueError('incorrect supervisor anchor')
    prev = None
    events = sorted(folder.glob('*.event'))
    if not events or len(events) != receipt['events']:
        raise ValueError('incomplete trace')
    for i, path in enumerate(events):
        event = decode(path.read_bytes())
        if event['seq'] != i or event['previous'] != prev or path.name != f'{i:06d}.event':
            raise ValueError('event chain mismatch')
        if not i and event['data']['manifest'] != sha(raw(decode((folder/'manifest.json').read_bytes()))):
            raise ValueError('manifest mismatch')
        for key, expected in event['data'].get('artifacts', {}).items():
            if Path(key).name != key or sha((folder/key).read_bytes()) != expected:
                raise ValueError('artifact changed')
        prev = sha(raw(event))
    if prev != receipt['head'] or event['kind'] != 'closed' or event['data']['result'] != sha(raw(receipt['outcome'])):
        raise ValueError('no valid completion')
    return receipt['outcome']


def docker(*argv, data=b'', timeout=60, limit=MAX, check=True):
    """Bound both output streams. Do not echo candidate output in host exceptions."""
    with subprocess.Popen(['docker', *map(str, argv)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, bufsize=0) as p, selectors.DefaultSelector() as sel:
        deadline = time.monotonic()+timeout
        chunks = {p.stdout:bytearray(), p.stderr:bytearray()}
        for stream in chunks:
            sel.register(stream, selectors.EVENT_READ)
        if data:
            sel.register(p.stdin, selectors.EVENT_WRITE)
        else:
            p.stdin.close()
        try:
            while sel.get_map():
                left = deadline-time.monotonic()
                if left <= 0:
                    raise TimeoutError('Docker operation timed out')
                for key, _ in sel.select(left):
                    f = key.fileobj
                    if f == p.stdin:
                        try:
                            data = data[os.write(key.fd, data[:4096]):]
                        except BrokenPipeError:
                            data = b''
                        if not data:
                            sel.unregister(f)
                            f.close()
                    else:
                        part = os.read(key.fd, 65536)
                        if not part:
                            sel.unregister(f)
                        chunks[f].extend(part)
                        if len(chunks[f]) > limit:
                            raise ValueError('excessive output')
            code = p.wait(timeout=max(0.1, deadline-time.monotonic()))
        finally:
            if p.poll() is None:
                p.kill()
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        if check and code:
            raise RuntimeError(f'Docker {argv[0]} exit {code}: '+bytes(chunks[p.stderr][-400:]).decode(errors='replace'))
        return code, bytes(chunks[p.stdout]), bytes(chunks[p.stderr])


def regular(stream):
    # One regular file only. Never extract an archive or trust an agent-controlled pathname.
    if len(stream) > MAX + 65536:
        raise ValueError('oversized submission')
    with tarfile.open(fileobj=io.BytesIO(stream),mode='r:') as archive:
        entries = archive.getmembers()
        if len(entries) != 1:
            raise ValueError('not a single file')
        entry = entries[0]
        if (not entry.isreg() or entry.issparse() or entry.size > MAX or
                entry.name != Path(entry.name).name or entry.name in ('', '..', '.')):
            raise ValueError('unsafe artifact')
        return archive.extractfile(entry).read()


def task_limits(task):
    mem, ver_timeout = 1536, 125
    toml_path = task / 'task.toml'
    if toml_path.is_file():
        cfg = tomllib.loads(toml_path.read_text())
        env_mem = cfg.get('environment', {}).get('memory_mb')
        if isinstance(env_mem, (int, float)) and env_mem > 0:
            mem = max(1536, min(int(env_mem), 3072))
        ver_sec = cfg.get('verifier', {}).get('timeout_sec')
        if isinstance(ver_sec, (int, float)) and ver_sec > 0:
            ver_timeout = max(125, min(int(ver_sec), 300))
    return mem, ver_timeout


class Box:
    def __init__(self, image, *opts, net='none', command=('sleep','infinity'), locked=False, memory_mb=1536):
        self.name = 'pab-'+uuid.uuid4().hex
        flags = ['--network', net, f'--memory={int(memory_mb)}m', '--cpus=2', '--pids-limit=160',
                 '--security-opt=no-new-privileges', '--log-driver=none', '--ulimit', 'core=0:0']
        if locked:
            flags += ['--read-only','--cap-drop=ALL','--user=65534:65534','--tmpfs',
                      '/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777']
        self.args = ['run','--pull=never','-d','--name',self.name,*flags,*opts,image,*command]

    def __enter__(self):
        try:
            docker(*self.args)
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self,*exc):
        status,_,err=docker('rm','-f',self.name,timeout=20,check=False)
        if status and b'No such container' not in err:
            raise RuntimeError('failed to remove disposable container '+self.name)

    def exec(self,*args,**kw):
        return docker('exec','-i',self.name,*args,**kw)

    def shell(self,script,timeout):
        return self.exec('bash','-s',data=script.encode(),timeout=timeout,check=False)

    def read(self, path):
        status, data, err = docker('cp',self.name+':'+path,'-',check=False,limit=MAX+65536)
        if status and any(m in err for m in (b'Could not find', b'not a directory', b'No such file')):
            return None
        if status:
            raise RuntimeError('Docker artifact transfer failed')
        return regular(data)

    def write(self,path,data):
        self.exec('python3','-I','-c','import sys,pathlib;pathlib.Path(sys.argv[1]).write_bytes(sys.stdin.buffer.read())',
                  path,data=data)


def bind(src,dst):
    return ['--mount',f'type=bind,src={src},dst={dst},readonly']


def image_for(task, build_network=False):
    # Trusted fixtures only. Resolve the build by immutable image ID, not a mutable tag.
    _, out, _ = docker('build','--network=default' if build_network else '--network=none','--pull=false','-q',task/'environment',timeout=300)
    iid = out.decode().strip().splitlines()[-1]
    if not iid.startswith('sha256:') or len(iid) != 71:
        raise RuntimeError('invalid image ID')
    return iid
