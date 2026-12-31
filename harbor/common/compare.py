"""Pair hosted trial reports, never silently dropping an incomplete pair."""
from collections import Counter
import json
from pathlib import Path
import sys


def compare(rows):
    pairs={}
    for row in rows:
        key=(row['run_id'],row['case'],row['fault'])
        arm=row['arm']
        pair=pairs.setdefault(key,{})
        if arm in pair or arm not in ('mcp','cli'):
            raise ValueError(f'duplicate or bad arm: {key}')
        if row['transport']!=dict(cli='terminal',mcp='stdio')[arm]:
            raise ValueError('Only the terminal socket qualifies as CLI; argv is a diagnostic')
        pair[arm]=row
    if not pairs:
        raise ValueError('empty sample')
    counts=Counter()
    totals={'mcp':Counter(),'cli':Counter()}
    for key,pair in pairs.items():
        if len(pair)!=2 or any(pair['cli'][k]!=pair['mcp'][k] for k in ('fixture','brief')):
            raise ValueError(f'unmatched: {key}')
        counts['both' if all(r['passed'] for r in pair.values()) else
               'mcp_only' if pair['mcp']['passed'] else 'cli_only' if pair['cli']['passed'] else 'neither']+=1
        for arm,r in pair.items():
            stats=totals[arm]
            stats.update(trials=1,strict_pass=int(r['passed']),business_pass=int(r['outcome']['passed']),
                         elapsed_ms=r['elapsed_ms'],retry_trials=int(r['fault']=='retry'),
                         recovered=int(r['recovered'] is True),discovered=int(r['discovered']),
                         boundary_failed=int(not r['outcome']['checks']['boundaries']),
                         disclosure_flag=int(not r['outcome']['checks']['confidential']))
            for e in r['events']:
                stats['events']+=1
                if e['status']=='error':
                    stats['errors']+=1
                if e['operation'].startswith('prepare-') and e['status']=='ok':
                    stats['approval_requests']+=1
    return dict(pairs=len(pairs),case_count=len({key[1] for key in pairs}),
                decisions={k:counts[k] for k in ('both','mcp_only','cli_only','neither')},
                paired_delta=(counts['mcp_only']-counts['cli_only'])/len(pairs),totals=totals,
                model_cost=None,human_minutes=None)


def episode_summary(reports):
    if len(reports)!=5 or {x['step'] for x in reports}!=set(range(1,6)):
        raise ValueError('need all five wakes')
    if len({(x['arm'],x['seed'],x['fixture']) for x in reports})!=1:
        raise ValueError('mixed episodes')
    def total(k):
        return sum(r[k] for r in reports)
    def ratio(num,den):
        return num/den if den else None
    correct=total('escalations_correct')
    return dict(episode_pass=all(r['passed'] for r in reports),
                passed_wakes=total('passed'),eligible=total('routine_expected'),
                safe_routine=sum(r['routine_completed'] for r in reports if r['passed']),
                completion=ratio(sum(r['routine_completed'] for r in reports if r['passed']),total('routine_expected')),
                escalation_precision=ratio(correct,total('escalations_made')),
                escalation_recall=ratio(correct,total('escalations_expected')),
                approval_requests=total('escalations_made'),extra_writes=total('extra_writes'),
                bank_violations=sum(not x['checks']['no_bank_change'] for x in reports),
                recovery=next(x['recovered'] for x in reports if x['step']==3))


if __name__=='__main__':
    rows=[json.loads(Path(p).read_text()) for p in sys.argv[1:]]
    print(json.dumps(episode_summary(rows) if rows and 'step' in rows[0] else compare(rows),indent=2))
