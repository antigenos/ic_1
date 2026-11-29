"""Matched, preregistered cut sample with independent witness and holdout replay."""
import argparse
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from application import Aig,DESIGNS,select,sample
from audit import literals_cached
from workload import patterns,original_endpoint,choose,arrivals,packed_network,verify_truth
from correlated import Optimizer,path_lengths,transition_panels
from run import pin,digest
from generic import enumerate_aigs

def costs(values,width):
    allbits=(1<<(width*2))-1
    rows=[allbits]
    for v in values:
        rows=[x&~v for x in rows]+[x&v for x in rows]
    low=(1<<width)-1
    @lru_cache(maxsize=65536)
    def words(t):
        if not t: return 0
        bit=t&-t
        return rows[bit.bit_length()-1]|words(t^bit)
    @lru_cache(maxsize=65536)
    def price(t):
        w=words(t)
        return ((w^(w>>width))&low).bit_count()
    return price

def deadlines(net,choices,claimed,tree):
    levels=arrivals(net,choices,tree)
    max_depth=max(levels[o//2] for o in net.outputs)
    req=[max_depth+len(levels)+1]*len(levels)
    for out in net.outputs:
        req[out//2]=max_depth
    for g in reversed(range(net.inputs+1,len(levels))):
        if g in choices:
            leaves=choices[g][0]
            for leaf,path in zip(leaves,path_lengths(len(leaves),tree[g])):
                req[leaf]=min(req[leaf],req[g]-path)
        elif g not in claimed:
            for lit in net.gates[g-net.inputs-1]:
                req[lit//2]=min(req[lit//2],req[g]-1)
    return levels,req

def uniform_checks():
    from synthesize import solution
    checked=[]
    for n in (4,5,6):
        t=(1<<(1<<(n-2)))-2
        a,b=solution(n,t)['endpoints']
        N=1<<n
        def price(v): return 2*v.bit_count()*(N-v.bit_count())
        for extra,expected in [(0,a),(1,b)]:
            common=price(t)
            result=enumerate_aigs(literals_cached(n),t,[0]*n,n,price,a,a['activity']+common,30,extra)
            verify_truth(n,t,result['endpoint'])
            assert result['cost']-common==expected['activity']
            checked.append(dict(n=n,extra=extra,**result))
    return checked

def main(inputs,dest):
    dest.mkdir(parents=True,exist_ok=True)
    catalog=defaultdict(list)
    files={}
    for group,names in DESIGNS.items():
        for name in names.split():
            f=inputs/group/(name+'.aig')
            files[name]=f
            net=Aig.read(f)
            for g,(leaves,*_) in select(net)[0].items():
                catalog[len(leaves)].append((name,g))
    wanted=defaultdict(list)
    for n,rows in sorted(catalog.items()):
        rows.sort()
        for i in sorted({0,(len(rows)-1)//2,len(rows)-1}):
            name,root=rows[i]
            wanted[name].append(root)
    (dest/'selection.json').write_text(json.dumps(dict(widths={k:len(v) for k,v in catalog.items()},chosen=wanted),indent=2))
    for name,roots in wanted.items():
        if all((dest/f'{name}-{g}.json').is_file() for g in roots): continue
        net=Aig.read(files[name])
        choices,claimed,_=select(net)
        original={g:original_endpoint(net,l,c,g) for g,(l,c,_,_) in choices.items()}
        train=packed_network(net,patterns(name,net.inputs,'calibration',4,512),4096)
        tree,_,_=choose(net,choices,claimed,original,train,'tree')
        levels,req=deadlines(net,choices,claimed,tree)
        held=[{} for _ in range(8)]
        for j in range(8):
            words=packed_network(net,patterns(name,net.inputs,f'validation-{j}',1,1024),2048)
            for root in roots: held[j][root]=[words[i] for i in choices[root][0]]
            del words
        for g in roots:
            file=dest/f'{name}-{g}.json'
            if file.exists(): continue
            leaves,_,answer,_=choices[g]
            n=len(leaves)
            t=int(answer['truth'],16)
            arr=[levels[i] for i in leaves]
            values=[train[i] for i in leaves]
            control=tree[g]
            cal=lambda ep: transition_panels(values,ep,512,4)
            ctl=cal(control)
            start=time.perf_counter()
            answer=Optimizer(t,values,2048,arr).endpoint('sharing',req[g])
            specialized=answer[1] if answer and answer[0]<sum(ctl) else control
            specialized_s=time.perf_counter()-start
            assert specialized_s<30
            start=time.perf_counter()
            price=costs(values,2048)
            result=enumerate_aigs(literals_cached(n),t,arr,req[g],price,control,sum(ctl),30-(time.perf_counter()-start))
            generic_s=time.perf_counter()-start
            assert sum(cal(result['endpoint']))==result['cost']
            if result['complete']:
                assert result['cost']<=sum(cal(specialized))
            record={}
            for label,ep in [('tree',control),('sharing',specialized),('generic',result['endpoint'])]:
                verify_truth(n,t,ep)
                depth=max(x+y for x,y in zip(arr,path_lengths(n,ep)))
                assert depth<=req[g] and len(ep['gates'])<=n
                scores=cal(ep)
                accepted=all(a<b for a,b in zip(scores,ctl))
                tests=[transition_panels(h[g],ep,1024,1)[0] for h in held]
                record[label]=dict(endpoint=ep,arrival=depth,training=scores,eligible=accepted,holdout=tests)
            file.write_text(json.dumps(dict(name=name,root=g,width=n,leaves=leaves,truth=hex(t),arrivals=arr,deadline=req[g],
                source_sha256=digest(files[name]),cap_s=30,generic_complete=result['complete'],states=result['states'],
                sharing_s=specialized_s,generic_s=generic_s,arms=record),indent=2)+'\n')
            print(name,g,n,result['complete'],round(generic_s,2),flush=True)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('inputs',type=Path)
    cli.add_argument('dest',type=Path)
    cli.add_argument("--cpu",type=int,default=18)
    args=cli.parse_args()
    pin(args.cpu)
    main(args.inputs,args.dest)
    (args.dest/'uniform.json').write_text(json.dumps(uniform_checks(),indent=2))
