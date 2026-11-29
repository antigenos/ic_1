"""Measure table load, circuit reconstruction and scalar checking for a stated set of queries."""
import json
import sys
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from audit import read_table, normal, representative, rebuild
sys.path.insert(0,str(ROOT.parents[2]/'tools'))
from repeat_0189 import pin

if __name__=='__main__':
    pin(int(sys.argv[1]))
    table=Path(sys.argv[2])
    family=json.loads((ROOT.parent/'reproduction/evidence/npn-family.json').read_text())['essential']
    selected=family if sys.argv[3:]==['all'] else sys.argv[3:]
    start=time.perf_counter()
    _,rows=read_table(table)
    loaded=time.perf_counter()
    for key in selected:
        t=int(key,16)
        row=rows[representative(normal(t))]
        _,verified=rebuild(t,row.raw,row.state)
        assert verified['activity']==row.upper==row.lower
    done=time.perf_counter()
    archive=ROOT.parent/'evidence/full-300/runs.jsonl'
    cases=[json.loads(s) for s in archive.read_text().splitlines()]
    old=[r for r in cases if r['accepted']['valid'] and r['experiment']['arm']=='B' and r['experiment']['truth'] in selected]
    assert len(old)==len(selected)
    print(json.dumps(dict(queries=len(selected), selected=selected if len(selected)<208 else 'all',
                          load_s=loaded-start, reconstruct_and_check_s=done-loaded,
                          old_individual_capped_s=sum(r['capped_wall_s'] for r in old),
                          old_finished=sum(r.get('witness') is not None for r in old))))
