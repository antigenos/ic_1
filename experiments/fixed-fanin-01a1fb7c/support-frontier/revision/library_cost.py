"""Fresh standalone Windows library generation, independent optimality proof and lookup accounting."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from timings import peak,pin

def measured(cmd,folder,queries):
    start=time.perf_counter()
    with (folder/'stdout.txt').open('wb') as out,(folder/'stderr.txt').open('wb') as err,queries.open('rb') as inp:
        with subprocess.Popen(cmd,cwd=folder,stdin=inp,stdout=out,stderr=err) as proc:
            (folder/'launch.json').write_text(json.dumps(dict(pid=proc.pid,start_unix=time.time(),command=[Path(cmd[0]).name,*cmd[1:]])))
            high=0
            while proc.poll() is None:
                high=max(high,peak(proc))
                time.sleep(.05)
            high=max(high,peak(proc))
            if proc.returncode:
                raise RuntimeError((folder/'stderr.txt').read_text()[-900:])
    return dict(wall_s=time.perf_counter()-start,peak_working_set_bytes=high)

def main(args):
    clean=args.clean.resolve()
    work=args.work.resolve()
    study=clean/'experiments/fixed-fanin-01a1fb7c'
    sys.path.insert(0,str(study))
    from library import family,check,replay
    from audit_cost_order import validate
    folder=work/args.mode
    folder.mkdir(parents=True,exist_ok=False)
    pin(args.cpu)
    family_ids=family()
    queries=folder/'targets.txt'
    queries.write_text('\n'.join(family_ids)+'\n')
    cxx=args.cxx.resolve()
    name='orbit_oracle' if args.mode=='generate' else 'cost_order_check'
    binary=folder/(name+'.exe')
    start=time.perf_counter()
    env=dict(os.environ,PATH=str(cxx.parent)+os.pathsep+os.environ['PATH'])
    subprocess.run([str(cxx),'-O2','-std=c++17',os.path.relpath(study/(name+'.cpp'),folder),
                    '-o',binary.name],cwd=folder,env=env,check=True)
    record=dict(mode=args.mode,build_s=time.perf_counter()-start,cpu=args.cpu,platform=platform.platform(),
                compiler=subprocess.check_output([str(cxx),'--version'],text=True).splitlines()[0],
                binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
    opts=['690','--circuits','--terminal','--layer-limit=14000000'] if args.mode=='generate' else ['662']
    record.update(measured([str(binary),*opts],folder,queries))
    lines=(folder/'stdout.txt').read_text().splitlines()
    start=time.perf_counter()
    if args.mode=='generate':
        tag,*layers=lines[0].split()
        assert tag=='layers'
        data=dict(cap=690,states_by_depth=list(map(int,layers)),circuits=list(map(json.loads,lines[1:])))
        record['verified']=check(data)
        ref=json.loads((study/'evidence/leaves-690.json').read_text())
        assert [r['activity'] for r in data['circuits']]==[r['activity'] for r in ref['circuits']]
        assert data['states_by_depth']==ref['states_by_depth']
        record['validate_s']=time.perf_counter()-start
        path=folder/'library.json'
        path.write_text(json.dumps(data,separators=(',',':')))
        t=time.perf_counter()
        index={r['truth']:r for r in json.loads(path.read_bytes())['circuits']}
        record['load_index_s']=time.perf_counter()-t
        loops=1000
        start=time.perf_counter()
        total=sum(index[x]['activity'] for _ in range(loops) for x in family_ids)
        record['warm_lookup_s']=time.perf_counter()-start
        record['lookup_count']=len(family_ids)*loops
        assert total==sum(r['activity'] for r in ref['circuits'])*loops
        start=time.perf_counter()
        for x in family_ids: replay(index[x])
        record['witness_replay_s']=time.perf_counter()-start
        record['states_by_depth']=data['states_by_depth']
    else:
        states=[]
        optima={}
        for l in lines:
            kind,*fields=l.split()
            if kind=='states': states.append(list(map(int,fields)))
            else:
                assert kind=='opt'
                t,v=fields
                optima[f'{int(t,16):04x}']=int(v)
        record['audit']=validate(dict(cap=662,state_counts=states,optima=optima))
        record['validate_s']=time.perf_counter()-start
        record['optima']=optima
    record['raw_sha256']=hashlib.sha256((folder/'stdout.txt').read_bytes()).hexdigest()
    (folder/'result.json').write_text(json.dumps(record,indent=2)+'\n')
    print(args.mode,record['wall_s'],record['peak_working_set_bytes'],flush=True)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('mode',choices=['generate','prove'])
    cli.add_argument('clean',type=Path)
    cli.add_argument('cxx',type=Path)
    cli.add_argument('work',type=Path)
    cli.add_argument('--cpu',required=True,type=int)
    main(cli.parse_args())
