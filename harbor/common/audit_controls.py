"""Screen Harbor control logs for missing controls, stale scores and infrastructure errors."""
from pathlib import Path
import sys
import json
import hashlib


def verify(root):
    records=[]
    for track in ('ambientbench','seambench'):
        tasks={t.name for t in (Path(__file__).resolve().parents[1]/track).glob('*-??')}
        if len(tasks)!=10:
            raise ValueError('unexpected number of tasks')
        seen={}
        for arm,reward in [('oracle',1),('nop',0)]:
            folder=root/f'{track}-{arm}'
            pending=set(tasks)
            for result in sorted(folder.glob('*/result.json')):
                j=json.loads(result.read_text())
                name=j['task_name']
                pending.remove(name)
                out=result.parent/'verifier'
                checks=json.loads((out/'checks.json').read_text())
                score=json.loads((out/'reward.json').read_text())['reward']
                if (j['exception_info'] is not None or j['verifier_result']['rewards']['reward']!=reward
                        or not checks['checks'] or type(score) not in (int,float) or score!=reward
                        or (out/'reward.txt').read_text().strip()!=str(reward)
                        or checks['passed'] is not bool(reward)
                        or all(checks['checks'].values())!=bool(reward)):
                    raise ValueError(f'bad control {result}')
                sha=j['task_checksum']
                if not sha or sha!=seen.setdefault(name,sha):
                    raise ValueError(f'task version mismatch: {name}')
                records.append(dict(task=name,track=track,checksum=sha,control=arm,reward=reward,
                                    result_sha256=hashlib.sha256(result.read_bytes()).hexdigest(),
                                    checks=checks['checks']))
            if pending:
                raise ValueError(f'{folder} missing {pending}')
    return records


if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1])),indent=2,sort_keys=True))
