"""Install in the terminal sandbox. Only the restricted host socket is needed."""
import json
import os
import socket
import sys

with socket.socket(socket.AF_UNIX) as sock:
    sock.settimeout(20)
    sock.connect(os.environ['BRAIN_SOCKET'])
    sock.sendall(json.dumps(sys.argv[1:]).encode()+b'\n')
    reply=json.loads(sock.makefile('rb').readline())
    print(json.dumps(reply,indent=2))
    sys.exit(int('error' in reply))
