"""Verify archived evidence; --recompute recompiles both independent enumerators and exhausts them."""
import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from all_lower import check
from replay import run as replay
from summary import summary
from tie_effect import score

HERE=Path(__file__).resolve().parent
def read(name):
    return json.loads((HERE/name).read_text())

def equal(a,b):
    if isinstance(a,float) or isinstance(b,float):
        return math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-8)
    if isinstance(a,dict) and isinstance(b,dict):
        return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    if isinstance(a,list) and isinstance(b,list):
        return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    return a==b

def verify(recompute):
    labels=json.loads((HERE.parents[1]/'reproduction/evidence/npn-family.json').read_text())['essential']
    recorded=(HERE/'all-lower-662.txt').read_text()
    full=check(recorded,labels)
    hard=(HERE/'lower-662.txt').read_text().splitlines()
    assert len([r for r in hard if r.startswith('target ')])==12
    assert set(hard)<=set(recorded.splitlines())
    assert equal(summary(HERE/'timings'),read('timing-summary.json'))
    assert equal(score(),read('tie-effect.json'))
    assert equal(replay(),read('replay-result.json'))
    reconstructed=json.loads(subprocess.check_output([sys.executable,str(HERE/'adder.py')]))
    assert equal(reconstructed,read('adder-result.json'))
    if recompute:
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            for name in ('independent','ties'):
                subprocess.run(['g++','-std=c++20','-O3','-DNDEBUG','-march=x86-64-v2','-static',
                                str(HERE/(name+'.cpp')),'-o',str(work/(name+'.exe'))],check=True)
            binary=work/'independent.exe'
            for cap,minimum in [('303','absent'),('304','304')]:
                raw=subprocess.check_output([binary,cap,'0189'],text=True)
                assert raw.splitlines()[-1]==f'target 0189 cap {cap} minimum {minimum}'
            raw=subprocess.check_output([binary,'662',*labels],text=True)
            assert raw.splitlines()==recorded.splitlines()
            for mode,cap in [('area','4'),('activity','400')]:
                raw=subprocess.check_output([work/'ties.exe',mode,cap,'8778','1777','e11e','00d4','1117','eee8'],text=True)
                assert raw.splitlines()==(HERE/f'ties-{mode}.txt').read_text().splitlines()
    return dict(lower_bounds=full,archived_builds=10,cuts=len(reconstructed['cuts']),
                paired_and_sensitivity_witness_checks=2080,source_recomputed=recompute)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--recompute',action='store_true')
    print(json.dumps(verify(p.parse_args().recompute),indent=2))
