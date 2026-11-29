"""Apply identical ABC cleanup and matched stimuli to original, control and sharing AIGs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
FRONT = HERE.parent
ROOT = FRONT.parents[2]
sys.path.insert(0,str(FRONT))
from application import Aig, DESIGNS, case, check_equivalent, sample
from workload import patterns, run
from run import digest, pin

ISCAS = ('c17','c432','c499','c880','c1355','c1908','c2670','c3540','c5315','c6288','c7552')
LOCK = 'ba32d279461926c6bdb24521391ee988d32d559f'
STEPS = 'strash; balance; rewrite'

def call(abc, command, directory, output):
    if output.exists():
        raise FileExistsError(output)
    proc=subprocess.run([str(abc),'-c',command],cwd=directory,capture_output=True,text=True,timeout=180,check=True)
    if not output.is_file():
        raise RuntimeError(proc.stdout+proc.stderr)
    return Aig.read(output)

def path_for_abc(path,directory):
    return '"'+Path(os.path.relpath(path,directory)).as_posix()+'"'

def external_input(repo,name,abc,directory):
    relative='circuitgraph/netlists/'+name+'.v'
    raw=subprocess.check_output(['git','show',LOCK+':'+relative],cwd=repo)
    # ABC's structural reader accepts anonymous gate primitives. Instance labels have no logic semantics.
    txt=raw.decode()
    txt,count=re.subn(r'(?m)^(\s*(?:and|nand|or|nor|xor|xnor|not|buf))\s+[A-Za-z_]\w*(\s*\()',r'\1\2',txt)
    assert count
    v=directory/(name+'.v')
    v.write_text(txt)
    out=directory/(name+'.aig')
    call(abc,f'read_verilog {name}.v; strash; write_aiger {name}.aig',directory,out)
    return out,dict(git_revision=LOCK,verilog_sha256=hashlib.sha256(raw).hexdigest(),primitive_labels_removed=count)

def post(source,variants,abc,directory):
    nets=[]
    records=[]
    original=Aig.read(source)
    for label,inp in zip(('original','control','sharing'),variants,strict=True):
        dest=directory/(label+'-post.aig')
        start=time.perf_counter()
        net=call(abc,f'read_aiger {path_for_abc(inp,directory)}; {STEPS}; write_aiger {dest.name}',directory,dest)
        seconds=time.perf_counter()-start
        nets.append(net)
        records.append(dict(label=label,input_sha256=digest(inp),sha256=digest(dest),gates=len(net.gates),
                            depth=net.depth(),rewrite_s=seconds,cec=check_equivalent(abc,source,dest)))
    panels=[]
    for j in range(8):
        words=patterns(source.stem,original.inputs,f'validation-{j}',1,1024)
        obs=[sample(net,words,(1<<2048)-1) for net in [original,*nets]]
        assert all(out==obs[0][1] for _,out in obs)
        panels.append([count for count,_ in obs[1:]])
    return dict(arms=records,panels=panels)

def evaluate(group,name,abc,iscas,folder,epfl,profiled,uniform_results=FRONT/'evidence/epfl',
             profiled_results=FRONT/'evidence/transfer',cpu=24):
    start=time.perf_counter()
    folder.mkdir(parents=True,exist_ok=False)
    if group=='iscas85':
        source,provenance=external_input(iscas,name,abc,folder)
        raw=source.read_bytes()
        git_blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        uniform=case(source,git_blob,abc,folder,cpu)
        previous=folder/'uniform.json'
        previous.write_text(json.dumps(uniform))
        training=run(source,abc,folder,previous,cpu)
        trained=folder
    else:
        source=epfl/group/(name+'.aig')
        provenance=dict(git_revision='82d8cc6910419298e713a46644ed59fd3df53038')
        uniform=json.loads((uniform_results/(name+'.json')).read_text())
        training=json.loads((profiled_results/(name+'.json')).read_text())
        trained=profiled
    assert digest(source)==uniform['input_sha256']==training['source_sha256']
    variants=[source]
    for tag,check in zip(('control','sharing'),training['equivalence'],strict=True):
        inp=source if check.get('identity') else trained/(name+'-'+tag+'.aig')
        if 'sha256' in check:
            assert digest(inp)==check['sha256']
        variants.append(inp)
    return dict(design=name,group=group,source_sha256=digest(source),abc_sha256=digest(abc),**provenance,
                examined=uniform['examined'],eligible=uniform['eligible'],cuts=uniform['cuts'],
                pre=training,post=post(source,variants,abc,folder),wall_s=time.perf_counter()-start)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('group',choices=['epfl','iscas85'])
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--abc',type=Path,default=ROOT/'.local/variants/fixed-fanin-base/abc.exe')
    p.add_argument('--iscas',type=Path,default=ROOT/'.local/revision-iscas')
    p.add_argument('--epfl',type=Path,default=ROOT/'.local/epfl-inputs')
    p.add_argument('--profiled',type=Path,default=ROOT/'.local/epfl-frontier-profiled')
    p.add_argument('--uniform-results',type=Path,default=FRONT/'evidence/epfl')
    p.add_argument('--profiled-results',type=Path,default=FRONT/'evidence/transfer')
    p.add_argument('--cpu',type=int,default=24)
    p.add_argument('--design')
    args=p.parse_args()
    pin(args.cpu)
    cases=[('iscas85',n) for n in ISCAS] if args.group=='iscas85' else [(g,n) for g,names in DESIGNS.items() for n in names.split()]
    if args.design:
        cases=[(g,n) for g,n in cases if n==args.design]
        assert cases
    args.output.mkdir(parents=True,exist_ok=True)
    for group,name in cases:
        file=args.output/(name+'.json')
        if file.exists():
            continue
        result=evaluate(group,name,args.abc.resolve(),args.iscas,args.work.resolve()/name,args.epfl,args.profiled,
                        args.uniform_results,args.profiled_results,args.cpu)
        file.write_text(json.dumps(result,indent=2)+'\n')
        print(name,result['cuts'],round(result['wall_s'],2),flush=True)
