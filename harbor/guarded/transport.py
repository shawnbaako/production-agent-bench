"""Expose only a bounded client socket to a locked, disposable shell."""
import os
from pathlib import Path
import socket
import tempfile
import threading
import time

from isolation import BASE, ROOT, Box, bind, decode, raw


class Bridge:
    def __init__(self, handler, evidence,deadline=None):
        self.deadline=deadline
        self.handler,self.evidence = handler,evidence
        self.stop=threading.Event()
        self.error=None
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)
        self.addr=self.path/'service'
        self.sock=socket.socket(socket.AF_UNIX)
        self.sock.bind(str(self.addr))
        # An individual socket is mounted read-only into a per-run namespace.
        # Its containing directory remains 0700 on the supervisor.
        self.addr.chmod(0o666)
        self.sock.listen(16)
        self.sock.settimeout(.2)
        self.thread=threading.Thread(target=self.serve)

    def __enter__(self):
        self.thread.start()
        return self

    def serve(self):
        try:
            count=0
            while not self.stop.is_set():
                try:
                    client,_=self.sock.accept()
                except socket.timeout:
                    continue
                with client:
                    count+=1
                    if count>300:
                        self.evidence.record('request_budget_exceeded',count=count)
                        try:
                            client.sendall(raw({'error':'Request budget exceeded'})+b'\n')
                        except OSError:
                            pass
                        continue
                    end=time.monotonic()+4
                    if self.deadline is not None:
                        end=min(end,self.deadline)
                    try:
                        line=bytearray()
                        while b'\n' not in line and len(line)<=65536:
                            left=end-time.monotonic()
                            if left<=0:
                                raise TimeoutError()
                            client.settimeout(left)
                            chunk=client.recv(8192)
                            if not chunk:
                                break
                            line.extend(chunk)
                        if len(line)>65536 or not line.endswith(b'\n'):
                            raise ValueError()
                        request=decode(line)
                    except (ValueError,RecursionError,OSError):
                        self.evidence.record('invalid_frame')
                        try:
                            client.sendall(raw({'error':'Invalid request frame'})+b'\n')
                        except OSError:
                            pass
                        continue
                    if self.deadline is not None and time.monotonic()>=self.deadline:
                        raise TimeoutError('service deadline')
                    try:
                        response=self.handler(request)
                    except Exception as exc:
                        self.evidence.record('handler_error',error=type(exc).__name__)
                        response={'error':'Service error'}
                    try:
                        client.sendall(raw(response)+b'\n')
                    except OSError:
                        self.evidence.record('delivery_interrupted')
        except BaseException as exc:
            self.error=exc

    def __exit__(self,*exc):
        self.stop.set()
        self.thread.join(timeout=25)
        self.sock.close()
        self.temp.cleanup()
        if self.thread.is_alive():
            raise TimeoutError('unfinished request')
        if self.error:
            raise self.error

    def box(self,*options):
        return Box(BASE,*bind(self.addr,'/ipc/brain.sock'),*bind(ROOT/'common/terminal.py','/client.py'),
                   '-e','BRAIN_SOCKET=/ipc/brain.sock',*options,locked=True)


def frames(deadline):
    import select
    buffer=b''
    while True:
        if not select.select([0],[],[],max(0,deadline-time.monotonic()))[0]:
            raise TimeoutError('agent deadline')
        chunk=os.read(0,65536)
        if not chunk:
            if buffer:
                raise ValueError('incomplete frame')
            return
        buffer+=chunk
        while b'\n' in buffer:
            line,buffer=buffer.split(b'\n',1)
            if len(line)>65536:
                raise ValueError('oversized frame')
            yield decode(line)
        if len(buffer)>65536:
            raise ValueError('oversized frame')


def commands(box, ev, deadline, script=None):
    """One JSON {script:...} per line. Only Docker receives the untrusted shell text."""
    for i,msg in enumerate(frames(deadline) if script is None else [{'script':script}]):
        if i>=300 or time.monotonic()>deadline:
            raise TimeoutError('budget')
        if not isinstance(msg,dict) or set(msg)!={'script'} or not isinstance(msg['script'],str):
            raise ValueError('expected script string')
        ev.record('terminal_request',script=msg['script'][:65536])
        try:
            status,out,err=box.shell(msg['script'],deadline-time.monotonic())
            out_s=out.decode(errors='replace')
            err_s=err.decode(errors='replace')
        except ValueError:
            status,out_s,err_s=124,'','Output exceeded 1 MB limit'
        response=dict(status=status,stdout=out_s,stderr=err_s)
        ev.record('terminal_response',status=status,stdout=out_s[:65536],stderr=err_s[:65536],
                  truncated=(len(out_s)>65536 or len(err_s)>65536))
        if script is None:
            print(raw(response).decode(),flush=True)
        elif status:
            raise RuntimeError('control shell failed')
    if time.monotonic()>deadline:
        raise TimeoutError('terminal deadline')


def ambient_cli(trial, ev, deadline, script=None):
    with Bridge(trial.cli_call,ev,deadline) as bridge:
        with bridge.box('-w','/tmp') as shell:
            commands(shell,ev,deadline,script)
