import json
from pathlib import Path
import sys
import tempfile
import time
import traceback
from isolation import ROOT, Evidence, audit, image_for, raw, sha, manifest
from seam import run


def controls(directory,images,nums):
    failed=[]
    for n in nums:
        task,=(ROOT/'seambench').glob(f'*-{n:02d}')
        if images:
            record=images['cases'][f'S{n:02d}']
            if record['manifest']!=sha(raw(manifest(task))):
                raise ValueError('control lock stale')
            iid=record['image']
        else:
            iid=image_for(task,False)
        for control in ('oracle','nop'):
            label=f'S{n:02d}'
            ev=Evidence(directory/(label+'-'+control),task,label,'cli')
            try:
                out=run(task,n,iid,ev,time.monotonic()+150,control)
                anchor=ev.close(out)
                if audit(ev.folder,anchor)!=out or out['passed']!=(control=='oracle'):
                    print(out)
                    raise AssertionError('unexpected result')
                print(label,control,'ok',len(out['checks']),anchor,flush=True)
            except Exception:
                print(label,control,'failed',flush=True)
                traceback.print_exc()
                failed.append((n,control))
    if failed:
        raise SystemExit(str(failed))


if __name__=='__main__':
    controls(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv)>2 else {},
             list(map(int,sys.argv[3:])) or range(1,11))
