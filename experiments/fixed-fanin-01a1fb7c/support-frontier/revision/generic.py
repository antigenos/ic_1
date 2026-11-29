"""Truth-table exact resynthesis of a full-support AIG cut with at most one surplus gate."""
import time
from functools import lru_cache
from itertools import combinations

def logic(x,y):
    return ((8,x&y),(14,x|y),(2,x&~y),(4,y&~x))

def enumerate_aigs(inputs,target,arrivals,deadline,price,incumbent,incumbent_cost,budget=30,extra=1):
    """Prices include the common output. A live signal is one with an unconsumed use."""
    started=time.perf_counter()
    n=len(inputs)
    mask=(1<<(1<<n))-1
    positive=target if target.bit_count()<=((1<<n)//2) else mask^target
    ones=[i for i in range(1<<n) if positive>>i&1]
    negative=mask^positive
    @lru_cache(maxsize=32768)
    def distinguish(t):
        bits=0
        for i in ones:
            bits=(bits<<(1<<n)) | (negative & (~t if t>>i&1 else t))
        return bits
    universe=distinguish(positive)
    seen={}
    best_cost=incumbent_cost
    best=incumbent
    visited=0
    gates=[]
    def visit(active,spare,paid):
        nonlocal best,best_cost,visited
        visited+=1
        if visited%64==0 and time.perf_counter()-started>=budget:
            raise TimeoutError
        if len(active)==1:
            _,truth,_=active[0]
            if truth in (target,target^mask) and paid<best_cost:
                best_cost=paid
                best=dict(gates=list(gates),complement=int(truth!=target),gate_count=len(gates))
            return
        state=(spare,tuple(sorted((truth,depth) for _,truth,depth in active)))
        if (prior:=seen.get(state)) is not None and prior<=paid:
            return
        seen[state]=paid
        for i,j in combinations(range(len(active)),2):
            ai,x,dx=active[i]
            bj,y,dy=active[j]
            level=1+max(dx,dy)
            if level>deadline:
                continue
            others=[a for k,a in enumerate(active) if k!=i and k!=j]
            covered=0
            for _,t,_ in others:
                covered |= distinguish(t)
            for op,v in logic(x,y):
                if v==0 or v in (x,y):
                    continue
                total=paid+price(v)
                if total>=best_cost:
                    continue
                wire=(n+len(gates),v,level)
                cover=covered|distinguish(v)
                gates.append((ai,bj,op))
                if cover==universe:
                    visit([*others,wire],spare,total)
                if spare:
                    for parent in (active[i],active[j]):
                        if cover|distinguish(parent[1])==universe:
                            visit([*others,parent,wire],0,total)
                gates.pop()
    try:
        visit([(i,t,arrivals[i]) for i,t in enumerate(inputs)],extra,0)
        complete=True
    except TimeoutError:
        complete=False
    return dict(complete=complete,cost=best_cost,endpoint=best,states=visited,wall_s=time.perf_counter()-started)
