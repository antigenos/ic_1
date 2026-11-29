"""Exact cut attribution and distribution counterfactuals, using the frozen BLIFs."""
import json
import math
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256, shake_256
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from audit import normal, representative
from circuits import essential
from transitions import evaluate, LENGTH, MASK

def net(path):
    lines=path.read_text().replace('\\\n',' ').splitlines()
    gates={}
    pins=[]
    i=0
    while i<len(lines):
        h=lines[i].split()
        i+=1
        if h[:1]==['.inputs']:
            pins=h[1:]
        if h[:1]!=['.names']:
            continue
        args=h[1:-1]
        cubes=[]
        while i<len(lines) and lines[i].strip() and not lines[i].lstrip().startswith(('.','#')):
            fields=lines[i].split()
            cubes.append((fields[0] if args else '',int(fields[-1])))
            i+=1
        gates[h[-1]]=(args,cubes)
    return pins,gates

def simulate(gate, signal, mask):
    wires,cubes=gate
    args=[signal(w) for w in wires]
    result=0
    values={v for _,v in cubes}
    if len(values)>1:
        raise ValueError('mixed cover')
    for pattern,_ in cubes:
        product=mask
        for digit,x in zip(pattern,args,strict=True):
            if digit=='1': product &= x
            elif digit=='0': product &= mask^x
            elif digit!='-': raise ValueError(pattern)
        result |= product
    return mask^result if values=={0} else result

def internals(t, root, cut, gates):
    values={p:sum(((x>>b)&1)<<x for x in range(16)) for b,p in enumerate(cut)}
    paid={}
    def signal(w):
        if w not in values:
            if w!=root and not w.startswith('cf_cut_'): raise ValueError(w)
            values[w]=simulate(gates[w],signal,65535)
            if w!=root: paid[w]=values[w]
        return values[w]
    assert signal(root)==t
    return paid

def flips(t,hist):
    return sum(hist[x][y] for x in range(16) for y in range(16) if ((t>>x)^(t>>y))&1)

def iid(t,prob):
    one=sum(prob[x] for x in range(16) if (t>>x)&1)
    return (LENGTH-1)*2*one*(1-one)

def analyze(folder):
    paths={m:folder/f'adder-{m}.blif' for m in ('mapped','area','activity')}
    ref=next(r for r in json.loads((HERE.parent/'evidence/epfl-cut-check.json').read_text())['designs']
             if r['benchmark']=='adder')
    recorded=json.loads((HERE.parent/'evidence/stable-transitions.json').read_text())[0]
    original,network=net(paths['mapped'])
    arms={m:net(paths[m])[1] for m in ('area','activity')}
    direct={}
    for m in arms:
        assert sha256(paths[m].read_bytes()).hexdigest()==ref['arms'][m]['netlist_sha256']
        direct[m],_=evaluate(paths[m],'adder')
    primary={p:int.from_bytes(shake_256(f'epfl-stable-v1/adder/{p}'.encode()).digest(LENGTH//8),'little')
             for p in original}
    @lru_cache(None)
    def trace(w):
        if w in primary: return primary[w]
        return simulate(network[w],trace,MASK)
    by_truth=defaultdict(Counter)
    by_class=defaultdict(Counter)
    cuts=[]
    accounted={m:set() for m in arms}
    for root,(pins,cubes) in network.items():
        if len(pins)!=4: continue
        axes={p:sum(((x>>b)&1)<<x for x in range(16)) for b,p in enumerate(pins)}
        t=simulate((pins,cubes),axes.__getitem__,65535)
        if not essential(t): continue
        streams=[trace(w) for w in pins]
        marg=[v.bit_count()/LENGTH for v in streams]
        independent=[math.prod(marg[b] if (x>>b)&1 else 1-marg[b] for b in range(4)) for x in range(16)]
        patterns=[]
        for x in range(16):
            v=MASK
            for b,s in enumerate(streams): v &= s if (x>>b)&1 else MASK^s
            patterns.append(v)
        empirical=[v.bit_count()/LENGTH for v in patterns]
        hist=[[(v & (w>>1)).bit_count() for w in patterns] for v in patterns]
        assert sum(map(sum,hist))==LENGTH-1
        score={}
        for m in arms:
            wire_truths=internals(t,root,pins,arms[m])
            assert not (accounted[m]&wire_truths.keys())
            accounted[m].update(wire_truths)
            total=Counter(paid=len(wire_truths))
            for wire,tt in wire_truths.items():
                actual=flips(tt,hist)
                assert actual==direct[m][wire]
                total.update(dict(uniform=iid(tt,[1/16]*16),marginal=iid(tt,independent),
                                  joint_iid=iid(tt,empirical),actual=actual))
            score[m]=dict(total)
        delta={k:score['activity'][k]-score['area'][k] for k in score['area']}
        key=f'{t:04x}'
        group=f'{representative(normal(t)):04x}'
        for totals in (by_truth[key],by_class[group]):
            totals.update(delta)
            totals['cuts']+=1
        cuts.append(dict(root=root,pins=pins,truth=key,npn=group,marginal_ones=marg,
                         observed_rows=sum(v>0 for v in patterns),arms=score,histogram=hist))
    for m in arms:
        assert accounted[m]=={w for w in direct[m] if w.startswith('cf_cut_')}
        assert sum(direct[m].values())==recorded[m+'_first']
        expected=(LENGTH-1)*ref['arms'][m]['charged_activity']/256
        assert abs(sum(c['arms'][m]['uniform'] for c in cuts)-expected)<0.0001
    assert {w:v for w,v in direct['area'].items() if w not in accounted['area']}=={
        w:v for w,v in direct['activity'].items() if w not in accounted['activity']}
    sums=Counter()
    for row in by_truth.values(): sums.update(row)
    assert len(cuts)==128 and sums['actual']==recorded['activity_first']-recorded['area_first']
    return dict(trace_length=LENGTH,shared_boundary=recorded['shared_boundary_toggles'],
                network=[recorded['area_first'],recorded['activity_first']],
                delta=sums,by_truth=by_truth,by_class=by_class,cuts=cuts)

if __name__=='__main__':
    if len(sys.argv)>1:
        result=analyze(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            with zipfile.ZipFile(HERE/'adder-inputs.zip') as src:
                for name in ('adder-area.blif','adder-activity.blif','adder-mapped.blif'):
                    (folder/name).write_bytes(src.read(name))
            result=analyze(folder)
    print(json.dumps(result,separators=(',',':')))
