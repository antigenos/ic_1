"""Paired whole-library cold processes; preserve each launch and its emitted table."""
import argparse
import ctypes
import json
import platform
import subprocess
import sys
import time
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from run import digest, peak_bytes
from audit import audit
sys.path.insert(0,str(ROOT.parents[2]/'tools'))
from repeat_0189 import pin

def stamp():
    return datetime.now(timezone.utc).isoformat()

def cpu_seconds(child):
    times=[ctypes.c_ulonglong() for _ in range(4)]
    if not ctypes.windll.kernel32.GetProcessTimes(wintypes.HANDLE(int(child._handle)),
                                                 *(ctypes.byref(t) for t in times)):
        raise ctypes.WinError()
    return (times[2].value+times[3].value)/1e7

def save(path,obj):
    path.write_text(json.dumps(obj,indent=2)+'\n')

def run(out, bindir, cpu, from_source):
    pin(cpu)
    out.mkdir(parents=True,exist_ok=True)
    ref=json.loads((ROOT/'evidence/residual-projected/audit.json').read_text())['targets']
    expected={r['truth']:r['upper'] for r in ref}
    if from_source:
        bindir=out.parent/(out.name+'-binaries')
        bindir.mkdir(exist_ok=True)
        flags=['g++','-std=c++20','-O3','-DNDEBUG','-march=x86-64-v2','-static']
        sources={s:digest(ROOT/s) for s in ('direct.cpp','frontier.cpp','refine.cpp')}
        compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0]
        receipt=bindir/'build.json'
        if receipt.exists():
            prior=json.loads(receipt.read_text())
            if prior['sources']!=sources or prior['flags']!=flags or prior['compiler']!=compiler:
                raise RuntimeError('different inputs in the existing build directory')
            if any(digest(bindir/name)!=sha for name,sha in prior['binaries'].items()):
                raise RuntimeError('existing executable differs from the build manifest')
        else:
            binaries={}
            for name in ('direct','refine'):
                binary=bindir/(name+'-controlled.exe')
                subprocess.run([*flags,str(ROOT/(name+'.cpp')),'-o',str(binary)],check=True)
                binaries[binary.name]=digest(binary)
            save(receipt,dict(sources=sources,compiler=compiler,flags=flags,binaries=binaries))
    cases=[(f'{i+1:02d}-{mode}',mode,520) for i,mode in enumerate('ABBAABBA')]
    cases += [(f'seed-{seed}','B',seed) for seed in (500,540)]
    for folder,mode,seed in cases:
        directory=out/folder
        table=directory/'table.tsv'
        result=directory/'result.json'
        if result.exists():
            record=json.loads(result.read_text())
            if record['exit_code'] or digest(table)!=record['table_sha256']:
                raise RuntimeError(f'incomplete outcome in {directory}')
        else:
            directory.mkdir(exist_ok=False)
            exe=bindir/('direct-controlled.exe' if mode=='A' else 'refine-controlled.exe')
            switches=['4','662'] if mode=='A' else ['4',str(seed),'auto','projected']
            frozen=ROOT/'evidence'/('matched-direct' if mode=='A' else 'matched-projected')/'result.json'
            binary=digest(exe)
            if not from_source and binary!=json.loads(frozen.read_text())['binary']:
                raise RuntimeError('different executable from frozen measurement')
            base=dict(command=[exe.name,*switches,table.name],binary=binary,started=stamp(),cpu=cpu,
                      host=platform.platform(),processor=platform.processor())
            start=time.perf_counter()
            proc=subprocess.Popen([str(exe.resolve()),*switches,str(table.resolve())],
                                  stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            save(directory/'launch.json',dict(base,pid=proc.pid))
            stdout,stderr=proc.communicate()
            wall=time.perf_counter()-start
            record=dict(base,pid=proc.pid,exit_code=proc.returncode,wall_s=wall,cpu_s=cpu_seconds(proc),
                        peak_bytes=peak_bytes(proc),ended=stamp(),stdout=stdout.strip(),stderr=stderr.strip(),
                        table_sha256=digest(table) if table.exists() else None)
            save(result,record)
            if proc.returncode or not record['peak_bytes']:
                raise RuntimeError(record)
        _,rows=audit(table)
        if expected!={r['truth']:r['upper'] for r in rows} or not all(r['upper']==r['lower'] for r in rows):
            raise RuntimeError(f'library mismatch for {folder}')
        print(folder,record['wall_s'],record['cpu_s'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('destination',type=Path)
    p.add_argument('--bin',type=Path,default=ROOT.parents[2]/'.local')
    p.add_argument('--cpu',type=int,default=20)
    p.add_argument('--from-source',action='store_true',help='build both native controls from this checkout')
    a=p.parse_args()
    run(a.destination,a.bin,a.cpu,a.from_source)
