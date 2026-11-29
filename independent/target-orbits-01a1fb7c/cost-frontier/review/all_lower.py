"""Check all families in one pass with the independent program; compare only after exit."""
import json
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def check(text, family):
    r=[s.split() for s in text.splitlines()]
    layers=[s for s in r if s[0]=='layer']
    assert [int(s[1]) for s in layers]==list(range(len(layers)))
    found=[s for s in r if s[0]=='target']
    assert len(found)==len(family) and [s[1] for s in found]==family
    calculated={}
    for _,truth,caplabel,cap,minimum,score in found:
        assert (caplabel,cap,minimum)==('cap','662','minimum')
        calculated[truth]=int(score)
    witnesses=json.loads((ROOT/'evidence/residual-projected/audit.json').read_text())['targets']
    assert calculated=={r['truth']:r['upper'] for r in witnesses}
    return dict(classes=len(calculated),states=sum(int(s[3]) for s in layers),max_cost=max(calculated.values()))

if __name__=='__main__':
    family=json.loads((ROOT.parent/'reproduction/evidence/npn-family.json').read_text())['essential']
    if len(sys.argv)==3:
        binary=Path(sys.argv[1]).resolve()
        output=Path(sys.argv[2])
        with output.open('x') as w:
            subprocess.run([str(binary),'662',*family],stdout=w,check=True)
    else:
        output=HERE/'all-lower-662.txt'
    summary=check(output.read_text(),family)
    summary['table_sha256']=sha256(output.read_bytes()).hexdigest()
    print(json.dumps(summary))
