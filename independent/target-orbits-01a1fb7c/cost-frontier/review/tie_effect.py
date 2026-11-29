"""Score all objective-tied paid signal sets on the exact observed cut transitions."""
import json
from collections import defaultdict, Counter
from pathlib import Path
from adder import flips

HERE=Path(__file__).resolve().parent

def score():
    cuts=json.loads((HERE/'adder-result.json').read_text())['cuts']
    known=json.loads((HERE.parent/'evidence/epfl-cut-check.json').read_text())['designs'][0]['arms']
    per_truth={}
    for mode in ('area','activity'):
        options=defaultdict(list)
        for line in (HERE/f'ties-{mode}.txt').read_text().splitlines():
            label,truth,cost,*state=line.split()
            data=known[mode]['per_truth'][truth]
            assert mode==label and int(cost)==(data['gates']-1 if mode=='area' else data['activity'])
            options[truth].append(tuple(map(int,state)))
        details={}
        for truth,opts in options.items():
            selected=[c for c in cuts if c['truth']==truth]
            hist=[[sum(c['histogram'][x][y] for c in selected) for y in range(16)] for x in range(16)]
            wirecost={w:flips(w,hist) for s in opts for w in s}
            totals=[sum(wirecost[w] for w in s) for s in opts]
            fixed=sum(c['arms'][mode]['actual'] for c in selected)
            assert len(set(opts))==len(opts) and fixed in totals
            details[truth]=dict(signal_sets=len(opts),cuts=len(selected),min=min(totals),max=max(totals),frozen=fixed)
        assert set(details)==set(known[mode]['per_truth'])
        per_truth[mode]=details
    overall={m:{k:sum(x[k] for x in by_t.values()) for k in ('min','max','frozen')} for m,by_t in per_truth.items()}
    a,b=overall['area'],overall['activity']
    return dict(by_truth=per_truth,overall_paid=overall,
                delta_all_ties=[b['min']-a['max'],b['max']-a['min']],
                delta_vary_area=[b['frozen']-a['max'],b['frozen']-a['min']],
                delta_vary_activity=[b['min']-a['frozen'],b['max']-a['frozen']])

if __name__=='__main__':
    print(json.dumps(score(),indent=2))
