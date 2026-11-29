"""Recompute design and cut comparisons from the released records."""
import json
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
# Existing scientific code imports an earlier module also named audit.
sys.path.insert(0,str(HERE.parent))
from application import DESIGNS
from workload import verify_truth
from correlated import path_lengths

def read(p): return json.loads(p.read_text())
def totals(panels): return list(map(sum,zip(*panels,strict=True)))
def summarize_designs(records):
    rows=[]
    for r in records:
        pre=r['pre']
        post=r['post']
        for arm in post['arms']:
            assert 'Networks are equivalent' in arm['cec']['output']
        assert len(pre['panels'])==len(post['panels'])==8
        rows.append(dict(name=r['design'],cuts=r['cuts'],examined=r['examined'],eligible=r['eligible'],
                         pre=totals(pre['panels']),post=totals(post['panels']),pre_area=pre['areas'],pre_depth=pre['depths'],
                         post_area=[a['gates'] for a in post['arms']],post_depth=[a['depth'] for a in post['arms']],
                         rewrite_s=[a['rewrite_s'] for a in post['arms']],post_cec_s=[a['cec']['wall_s'] for a in post['arms']],
                         total_s=r['wall_s']))
    result=dict(rows=rows,designs=len(rows),cuts=sum(r['cuts'] for r in rows),eligible=sum(r['eligible'] for r in rows),
                examined=sum(r['examined'] for r in rows))
    for stage in ('pre','post'):
        data=[r[stage] for r in rows]
        counts=totals(data)
        diffs=[100*(1-x[2]/x[1]) for x in data]
        result[stage]=dict(totals=counts,pct=100*(1-counts[2]/counts[1]),median_pct=median(diffs),
                           wins=sum(d>0 for d in diffs),ties=diffs.count(0),losses=sum(d<0 for d in diffs),
                           gates=totals([r[stage+'_area'] for r in rows]))
    return result

def main():
    evidence=HERE/'evidence'
    data={}
    for group,expected in [('epfl',{n for names in DESIGNS.values() for n in names.split()}),
                           ('iscas85',{'c17','c432','c499','c880','c1355','c1908','c2670','c3540','c5315','c6288','c7552'})]:
        rows=[read(p) for p in sorted((evidence/group).glob('*.json'))]
        assert {r['design'] for r in rows}==expected and len(rows)==len(expected)
        data[group]=summarize_designs(rows)
    selected=read(evidence/'cuts/selection.json')['chosen']
    comparisons=[]
    for name,roots in selected.items():
        for g in roots:
            r=read(evidence/'cuts'/f'{name}-{g}.json')
            n=r['width']
            assert r['generic_complete'] and r['generic_s']<=r['cap_s']
            scores={}
            table=r['arms']
            for label,a in table.items():
                verify_truth(n,int(r['truth'],16),a['endpoint'])
                assert max(x+d for x,d in zip(r['arrivals'],path_lengths(n,a['endpoint'])))<=r['deadline']
                assert len(a['endpoint']['gates'])<=n-int(label=='tree')
                scores[label]=sum(a['training'])
            assert scores['generic']<=scores['sharing']<=scores['tree']
            selected_hold={label:sum((a if a['eligible'] else table['tree'])['holdout']) for label,a in table.items()}
            comparisons.append(dict(name=name,root=g,width=n,training=scores,holdout_after_acceptance=selected_hold,
                                    generic_s=r['generic_s'],sharing_s=r['sharing_s']))
    assert len(comparisons)==15
    uniform=read(evidence/'cuts/uniform.json')
    assert len(uniform)==6 and all(x['complete'] for x in uniform)
    data['cuts']=dict(rows=comparisons,complete=len(comparisons),
                      better_training=sum(x['training']['generic']<x['training']['sharing'] for x in comparisons),
                      independent_checks=sum(r['targets'] for r in read(evidence/'unpruned.json')))
    data['timings']=[{k:r[k] for k in ('truth','mode','status','wall_s','peak_working_set_bytes','cpu')}|{'rep':p.name.split('-')[1]}
                     for p in sorted((evidence/'timings').glob('*.json')) for r in [read(p)]]
    assert len(data['timings'])==8
    print(json.dumps(data,indent=2))

if __name__=='__main__':
    main()
