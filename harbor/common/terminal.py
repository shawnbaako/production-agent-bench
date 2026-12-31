"""Install in the terminal sandbox. Only the restricted host socket is needed."""
import json
import os
import socket
import sys

with socket.socket(socket.AF_UNIX) as sock:
    sock.settimeout(20)
    sock.connect(os.environ['BRAIN_SOCKET'])
    sock.sendall(json.dumps(sys.argv[1:]).encode()+b'\n')
    raw_line=sock.makefile('rb').readline(1048577)
    if not raw_line or not raw_line.endswith(b'\n'):
        reply={'error':'Malformed or empty host socket response'}
    else:
        try:
            reply=json.loads(raw_line)
        except json.JSONDecodeError:
            reply={'error':'Invalid JSON from host socket'}
    print(json.dumps(reply,indent=2))
    sys.exit(int('error' in reply))
