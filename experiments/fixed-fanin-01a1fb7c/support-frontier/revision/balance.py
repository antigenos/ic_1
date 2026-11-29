"""Check the finite-size balance law against the original integer gate-price sum."""
from fractions import Fraction as Q
import json

def direct(n):
    N=2**n
    p=[0,0]
    for s in range(2,n+1):
        m=N//(2**s)
        p.append(p[-1]+2*m*(N-m))
    return p

def closed(s):
    return Q(5,6)-Q(2,2**s)+Q(2,3*4**s)

def verify():
    count=0
    for n in range(4,129):
        p=direct(n)
        assert all(Q(p[s],4**n)==closed(s) for s in range(1,n+1))
        ratios=[1-Q(p[n],p[q]+p[n-q]) for q in range(2,n//2+1)]
        assert 0<ratios[0]<=ratios[-1]<Q(1,2)
        assert all(a<b for a,b in zip(ratios,ratios[1:]))
        for q in range(2,n-1):
            assert 1-Q(p[n],p[q]+p[n-q])==ratios[min(q,n-q)-2]
            count+=1
    assert closed(2)/(closed(2)+Q(5,6))==Q(9,29)
    return dict(n_min=4,n_max=128,ordered_group_splits=count,extreme_limit='9/29',balanced_limit='1/2')

if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
