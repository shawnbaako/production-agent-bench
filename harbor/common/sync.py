"""Materialize self-contained Harbor packages; no network, no agent, no Docker."""
from pathlib import Path
import json
import subprocess
import sqlite3
import sys
import tempfile

from contract import snapshot

HERE = Path(__file__).resolve().parent


def put(p, text):
    if '--check' in sys.argv:
        if not p.is_file() or p.read_text()!=text:
            raise SystemExit('Stale generated file: '+str(p))
    else:
        p.write_text(text)


def seed(task,work):
    fn, = (task/'environment').glob('seed*.py')
    source=fn.read_text().replace('/workspace/brain/',str(work)+'/',1)
    subprocess.run([sys.executable,'-B','-c',source],check=True,cwd=work,env={})
    db, = work.glob('*.db')
    return db


def initial(task):
    with tempfile.TemporaryDirectory() as td:
        db=seed(task,Path(td))
        with sqlite3.connect(db) as c:
            c.row_factory=sqlite3.Row
            base=snapshot(c)
            for rows in base.values():
                for r in rows:
                    for k in ('created_at','issued_at','updated_at','recorded_at'):
                        r.pop(k,None)
        return base


if __name__=='__main__':
    for t in sorted((HERE.parent/'ambientbench').glob('*-??')):
        put(t/'tests/contract.py',(HERE/'contract.py').read_text())
        put(t/'environment/surface.py',(HERE/'surface.py').read_text())
        put(t/'tests/initial.json',json.dumps(initial(t),sort_keys=True,indent=2)+'\n')
