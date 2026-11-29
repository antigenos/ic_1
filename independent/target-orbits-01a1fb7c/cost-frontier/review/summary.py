"""Summarize complete paired builds and check their 208 bounds and reconstructed witnesses."""
import json
import statistics as st
import sys
from pathlib import Path
from collections import defaultdict

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from audit import audit
from run import digest

def summary(directory):
    results=[]
    answers={r['truth']:r['upper'] for r in json.loads(
        (HERE.parent/'evidence/residual-projected/audit.json').read_text())['targets']}
    modes=defaultdict(list)
    for trial in sorted(directory.iterdir()):
        data=json.loads((trial/'result.json').read_text())
        table=trial/'table.tsv'
        assert data['exit_code']==0 and digest(table)==data['table_sha256']
        meta,rows=audit(table)
        assert len(rows)==208 and all(answers[r['truth']]==r['upper']==r['lower'] for r in rows)
        sample=dict(trial=trial.name, wall_s=data['wall_s'],cpu_s=data['cpu_s'],
                    peak_MiB=data['peak_bytes']/1048576, final_budget=meta['cap'],states=meta['states'])
        results.append(sample)
        if trial.name[0].isdigit(): modes[trial.name[-1]].append(sample)
    assert len(results)==10 and [r['trial'][-1] for r in results[:8]]==list('ABBAABBA')
    pairs=[]
    for i in range(0,8,2):
        a,b=sorted(results[i:i+2],key=lambda row:row['trial'][-1])
        pairs.append(dict(order=results[i]['trial'][-1]+results[i+1]['trial'][-1],
                          wall_ratio=a['wall_s']/b['wall_s'],cpu_ratio=a['cpu_s']/b['cpu_s']))
    med={mode:{k:st.median(s[k] for s in samples) for k in ('wall_s','cpu_s','peak_MiB')}
         for mode,samples in modes.items()}
    return dict(runs=results,matched_pairs=pairs,median=med,
                median_wall_ratio=st.median(p['wall_ratio'] for p in pairs),
                median_cpu_ratio=st.median(p['cpu_ratio'] for p in pairs))

if __name__=='__main__':
    print(json.dumps(summary(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'timings'),indent=2))
