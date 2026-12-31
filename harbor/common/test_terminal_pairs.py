"""Reference workflow through real Bash -> socket versus the hosted MCP protocol."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from compare import compare
from matched import Trial
from test_matched import reference,replay

ROOT=Path(__file__).resolve().parent

# Test-only client for running the shell references unchanged. A transient
# failure is retried exactly once. The production client never auto-retries.
SHIM="""import os,subprocess,sys
for attempt in range(2):
    p=subprocess.run([sys.executable,os.environ['TERMINAL'],*sys.argv[1:]],capture_output=True)
    if b'Temporarily unavailable' not in p.stdout:
        break
sys.stdout.buffer.write(p.stdout)
sys.exit(p.returncode)
"""


def terminal_case(n,task,work,cli_name):
    sock=work/'brain.sock'
    report=work/'trial.json'
    p=subprocess.Popen([sys.executable,'-B',str(ROOT/'matched.py'),str(n),'cli','--fault','retry',
                        '--socket',str(sock),'--run-id','synthetic','--report',str(report)],stdin=subprocess.PIPE)
    try:
        for _ in range(300):
            if sock.exists() or p.poll() is not None:
                break
            time.sleep(0.02)
        if not sock.exists():
            raise RuntimeError('no listener')
        (work/cli_name).write_text(SHIM)
        shell=(task/'solution/solve.sh').read_text().replace('/workspace/brain',str(work))
        script='set -eu\npython3 "$TERMINAL" --help >/dev/null\npython3 "$TERMINAL" read-brief >/dev/null\n'+shell
        env=dict(PATH=os.defpath,TERMINAL=str(ROOT/'terminal.py'),BRAIN_SOCKET=str(sock))
        subprocess.run(['bash','-c',script],check=True,cwd=work,env=env,timeout=45,capture_output=True)
    finally:
        p.stdin.close()
        if p.wait(timeout=20):
            raise RuntimeError('trial failed')
    return json.loads(report.read_text())


class TerminalPairs(unittest.TestCase):
    def test_all(self):
        reports=[]
        for n in range(1,11):
            with self.subTest(case=n), tempfile.TemporaryDirectory() as d,Trial(n,'cli') as ref:
                trace=reference(ref)
                cli=terminal_case(n,ref.task,Path(d),ref.cli.name)
                with Trial(n,'mcp','retry') as t:
                    replay(t,trace)
                    mcp=t.report('synthetic')
                self.assertTrue(cli['passed'],cli)
                self.assertTrue(mcp['passed'],mcp)
                self.assertEqual(cli['outcome']['checks'],mcp['outcome']['checks'])
                reports.extend((cli,mcp))
        result=compare(reports)
        self.assertEqual(result['decisions']['both'],10)
        print(json.dumps(result))


if __name__=='__main__':
    unittest.main()
