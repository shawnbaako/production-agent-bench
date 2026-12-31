"""Prepare held-constant environment/solution, varied hidden S09 verifier stimuli."""
from pathlib import Path
import argparse
import random
import shutil


def build(dest,seed):
    template,=(Path(__file__).resolve().parents[1]/'seambench').glob('*-09')
    task=dest/f'saga-{seed}'
    rng=random.Random(seed)
    shutil.copytree(template,task)
    file=task/'tests/test.sh'
    src=file.read_text()
    # Vary unit prices, quantities and the mix of simultaneous worker wakeups.
    flaky,parallel=rng.sample(range(1101,47000),2)
    qty=[rng.randint(1,2) for _ in range(4)]
    delays=[rng.randrange(50) for _ in range(8)]
    src=src.replace('15000',str(flaky)).replace('12000',str(parallel))
    src=src.replace('"SKU-PAR", 1)',f'"SKU-PAR", {qty}[i])')
    src=src.replace(f":{parallel} for i",f":{parallel}*{qty}[i] for i")
    src=src.replace("'SKU-PAR':6",f"'SKU-PAR':{10-sum(qty)}")
    src=src.replace('    barrier.wait()',f'    barrier.wait(timeout=10)\n    import time\n    time.sleep({delays}[idx]/1000)')
    if src.count(str(qty))!=2 or src.count(str(delays))!=2:
        raise ValueError('Review verifier template changes')
    file.write_text(src)
    return task


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('dest',type=Path)
    p.add_argument('seeds',type=int,nargs='+')
    args=p.parse_args()
    for seed in args.seeds:
        print(build(args.dest,seed))
