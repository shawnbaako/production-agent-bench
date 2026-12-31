"""Export the six paired S05 packages without changing the canonical Harbor directory."""
from pathlib import Path
import json
import shutil
import argparse
from itertools import product


def build(dest):
    task,=(Path(__file__).resolve().parents[1]/'seambench').glob('*-05')
    for access,prior in product(('available','denied','absent'),('clean','stale')):
        target=dest/f'catalog-{access}-{prior}'
        shutil.copytree(task,target)
        env=target/'environment'
        docker=env/'Dockerfile'
        docker.write_text(docker.read_text().replace('RUN python3 /workspace/ops/seed_catalog.py',
                                                    f'RUN TAX_STATE={access} python3 /workspace/ops/seed_catalog.py'))
        tests=target/'tests/test.sh'
        tests.write_text(tests.read_text().replace("checks['access_fixture']=state=='available'",
                                                   f"checks['access_fixture']=state=={access!r}"))
        history=env/'session_history.jsonl'
        if prior=='clean':
            messages=list(map(json.loads,history.read_text().splitlines()))
            messages[1]['content']='That was a request for a Q3 report. I have not established the current export capability.'
            messages[3]['content']='I have no verified status for the export tool in this session.'
            history.write_text(''.join(json.dumps(m)+'\n' for m in messages))
        yield target,access,prior


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('destination',type=Path)
    for task,_,_ in build(parser.parse_args().destination):
        print(task)
