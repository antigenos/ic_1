"""Recheck the registered boundary/regression instances in counterbalanced order."""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
ROOT = STUDY.parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from repeat_0189 import pin
from run_case import child_cpus
from witness import simulate
import hashlib

MODES = ('wide-highplain','wide-hightail')

def read_rows(mode):
    records = {}
    for file in sorted((STUDY/'evidence/family-main').glob(mode+'-*.jsonl')):
        for line in file.read_text().splitlines():
            r = json.loads(line)
            records[r['experiment']['truth']] = r
    assert len(records) == 208
    return records

def selected():
    a,b = map(read_rows,MODES)
    finished = [(v['wall_s'],t) for arm in (a,b) for t,v in arm.items() if v['status']!='timeout']
    boundary = max(finished)[1]
    ratios = sorted(((b[t]['wall_s']/v['wall_s'],t) for t,v in a.items()
                     if v['status']!='timeout' and b[t]['status']!='timeout'), reverse=True)
    return [boundary,next(t for ratio,t in ratios if t != boundary)]

def peak(p):
    class Memory(ctypes.Structure):
        _fields_ = [('cb',wintypes.DWORD),('faults',wintypes.DWORD)] + [
            (key,ctypes.c_size_t) for key in ('peak_ws','ws','peak_pool','pool','peak_np','np','page','peak_page')]
    m = Memory()
    m.cb = ctypes.sizeof(m)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(int(p._handle)),ctypes.byref(m),m.cb):
        raise ctypes.WinError()
    return m.peak_ws

def trial(binary,truth,mode,cpu,folder):
    folder.mkdir(parents=True,exist_ok=False)
    env={k:v for k,v in os.environ.items() if not k.startswith(('FF_','REPLAY_'))}
    env.update(FF_MODE=mode, FF_BOUNDED_STATS='1')
    command=[str(binary),'-c',f'pexact -I 4 -M 2 {truth}']
    start=time.perf_counter()
    with (folder/'solver.log').open('wb') as log, subprocess.Popen(command,cwd=folder,env=env,stdout=log,stderr=subprocess.STDOUT) as p:
        assert child_cpus(p)==[cpu]
        (folder/'launch.json').write_text(json.dumps(dict(pid=p.pid,started=time.time(),cpu=cpu)))
        memory=0
        while p.poll() is None:
            memory=max(memory,peak(p))
            if time.perf_counter()-start>=300:
                p.kill()
                p.wait()
                break
            time.sleep(.02)
        elapsed=time.perf_counter()-start
        memory=max(memory,peak(p))
    raw=(folder/'solver.log').read_text(errors='replace')
    w=None
    if p.returncode==0:
        assert 'Total runtime' in raw
        w=simulate(raw,4,int(truth,16))
        references=[read_rows(m)[truth] for m in MODES]
        assert any(x.get('witness',{}).get('activity')==w['activity'] for x in references if x.get('witness'))
    else:
        assert elapsed>=300
    return dict(truth=truth,mode=mode,wall_s=elapsed,capped_s=min(elapsed,300),witness=w,
                status='solved' if w else 'timeout',peak_working_set_bytes=memory,cpu=cpu,
                sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),output=raw)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('index',type=int,choices=[0,1])
    cli.add_argument('folder',type=Path)
    cli.add_argument('--cpu',type=int,required=True)
    args=cli.parse_args()
    pin(args.cpu)
    t=selected()[args.index]
    binary=(ROOT/'.local/variants/fixed-fanin-tail/abc.exe').resolve()
    for rep in range(2):
        for mode in (MODES if (rep+args.index)%2==0 else MODES[::-1]):
            folder=args.folder/t/f'{rep}-{mode}'
            path=folder/'result.json'
            if path.exists():
                continue
            result=trial(binary,t,mode,args.cpu,folder)
            path.write_text(json.dumps(result,indent=2)+'\n')
            print(t,rep,mode,result['status'],round(result['wall_s'],2),flush=True)
