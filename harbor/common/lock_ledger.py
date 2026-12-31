"""Check the fixed S08 ledger bytes. Only maintainers explicitly refresh the lock."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import hashlib
import subprocess

task,=(Path(__file__).resolve().parents[1]/'seambench').glob('*-08')
lock=task/'tests/ledger.sha256'
with TemporaryDirectory() as temp:
    source=(task/'environment/build_dataroom.py').read_text().replace('/workspace/dataroom',temp)
    subprocess.run([sys.executable,'-B','-c',source],check=True)
    signature=hashlib.sha256((Path(temp)/'21_ledger_adjustments.csv').read_bytes()).hexdigest()+'\n'
    if sys.argv[1:]==['--refresh']:
        lock.write_text(signature)
    elif signature!=lock.read_text():
        raise SystemExit('S08 ledger changed')
    print(signature.strip())
