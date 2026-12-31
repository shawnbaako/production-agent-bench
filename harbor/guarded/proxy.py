"""Trusted side: send function arguments only. No candidate imports, pickle or eval."""
import json
import socket


class Proxy:
    def __init__(self,connected):
        self.connected=connected

    def __getattr__(self,func):
        def call(*args,**kwargs):
            if self.connected and func!='_unit':
                args=args[1:]  # no DSNs, grader state or live DB handles cross the boundary
            with socket.create_connection(('127.0.0.1',17731),timeout=25) as sock:
                sock.sendall(json.dumps([func,args,kwargs]).encode()+b'\n')
                buf=sock.makefile('rb').readline(1024*1024)
                if not buf.endswith(b'\n'):
                    raise RuntimeError('invalid service reply')
                obj=json.loads(buf)
            if 'exception' in obj:
                cls={'ValueError':ValueError,'PermissionError':PermissionError}.get(obj['exception'],RuntimeError)
                raise cls('submission error')
            return obj['value']
        return call
