"""Compare live-frontier search to unrestricted topologically ordered small AIGs."""
import json
from itertools import combinations
from pathlib import Path
import sys
from cuts import costs, enumerate_aigs, literals_cached, verify_truth
from generic import logic

def check():
    n=3
    inputs=tuple(literals_cached(n))
    mask=255
    def full(t):
        return all(any(((t>>r)^(t>>(r^(1<<i))))&1 for r in range(8)) for i in range(3))
    counts=[]
    for signals,arr,deadline in [([0x55ab,0x66e1,0x7114],[0,1,0],3),([0x2a95,0x55aa,0x39e3],[0,0,0],4)]:
        price=costs(signals,8)
        for extra in (0,1):
            low={}
            last={}
            def exhaustive(wires,depths,gates,paid):
                if len(gates)>=n-1 and full(wires[-1]):
                    t=wires[-1]
                    last[t]=dict(gates=gates,complement=0,gate_count=len(gates))
                    low[t]=min(low.get(t,10**9),paid)
                if len(gates)==n-1+extra: return
                for i,j in combinations(range(len(wires)),2):
                    dep=1+max(depths[i],depths[j])
                    if dep>deadline: continue
                    for op,v in logic(wires[i],wires[j]):
                        exhaustive((*wires,v),(*depths,dep),[*gates,(i,j,op)],paid+price(v))
            exhaustive(inputs,arr,[],0)
            for t,ep in last.items():
                from correlated import transition_panels
                upper=sum(transition_panels(signals,ep,8,1))
                got=enumerate_aigs(inputs,t,arr,deadline,price,ep,upper,30,extra)
                assert got['complete'] and got['cost']==low[t],(t,extra,got,low[t])
                verify_truth(n,t,got['endpoint'])
            counts.append(dict(arrivals=arr,deadline=deadline,extra=extra,targets=len(last)))
    return counts

if __name__=='__main__':
    value=check()
    Path(sys.argv[1]).write_text(json.dumps(value,indent=2)+'\n')
    print(value)
