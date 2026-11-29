"""Rebuild native endpoints and reproduce one end-to-end EPFL case in an empty checkout."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
from whole import Aig,case,digest,post,run,FRONT,ROOT
from timings import pin

def command(cmd,cwd,log,env=None):
    start=time.perf_counter()
    with log.open('w') as fp:
        proc=subprocess.run(cmd,cwd=cwd,env=env,stdout=fp,stderr=subprocess.STDOUT)
    if proc.returncode:
        raise RuntimeError(log.read_text(errors='replace')[-1800:])
    return time.perf_counter()-start

def main(args):
    clean=args.clean.resolve()
    if clean.exists():
        raise FileExistsError(clean)
    src=args.repo.resolve()
    subprocess.run(['git','clone','--quiet','--no-hardlinks','--no-checkout',str(src),str(clean)],check=True)
    subprocess.run(['git','checkout','--quiet','--detach',args.commit],cwd=clean,check=True)
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=clean,text=True).strip()==args.commit
    out=clean/'.local'
    cache=out/'downloads'
    cache.mkdir(parents=True)
    for file in ('abc.tar.gz','pexact.tar.gz','tcjap.tar.gz'):
        shutil.copyfile(src/'.local/downloads'/file,cache/file)
    record=dict(commit=args.commit,platform=platform.platform(),python=sys.version,
                gcc=subprocess.check_output(['gcc','--version'],text=True).splitlines()[0],
                archive_sha256={p.name:digest(p) for p in cache.iterdir()})
    record['prepare_s']=command([sys.executable,'tools/prepare.py'],clean,out/'prepare.log')
    abc=out/'abc/abc.exe'
    record['abc_build_s']=command(['make','-C','.local/abc','-f','../../tools/windows.mk','-j8','abc.exe'],clean,out/'build.log')
    record['abc_sha256']=digest(abc)
    patches=out/'patches'
    patches.mkdir()
    for n in ('compositions','support','joint-trail','sat-trail'):
        f=n+'.patch'
        (patches/f).write_bytes((clean/'variants'/f).read_bytes().replace(b'\r\n',b'\n'))
    record['joint_build_s']=command([sys.executable,'tools/build_variant.py','revision-joint',*[f'.local/patches/{n}.patch' for n in ('compositions','support','joint-trail')],'--sat-patch','.local/patches/sat-trail.patch'],clean,out/'joint-build.log')
    joint=out/'variants/revision-joint/abc.exe'
    pin(args.cpu)
    record['cpu']=args.cpu
    record['joint_sha256']=digest(joint)
    targets={}
    for label,binary,mode in [('date',abc,'off'),('joint-off',joint,'off'),('joint-both',joint,'both')]:
        env={k:v for k,v in os.environ.items() if not k.startswith(('REPLAY_','FF_'))}
        env.update(REPLAY_RULES=mode,REPLAY_BUDGET='1')
        folder=out/label
        command([sys.executable,'tools/run_case.py',str(binary),'0189',str(folder),'--seconds','300'],clean,out/(label+'.log'),env)
        data=json.loads((folder/'result.json').read_text())
        assert data['witness']['activity']==304
        targets[label]=data
    record['targets']=targets
    command([sys.executable,'tools/check_early_witness.py','--output','.local/early.json'],clean,out/'core.log')
    record['early']=json.loads((out/'early.json').read_text())
    run_dir=out/'bar'
    run_dir.mkdir()
    source=run_dir/'bar.aig'
    shutil.copyfile(args.bar,source)
    scope=clean/'experiments/fixed-fanin-01a1fb7c/support-frontier'
    old=json.loads((scope/'evidence/epfl/bar.json').read_text())
    assert digest(source)==old['input_sha256']
    # Run only the code imported from the pinned clean checkout for the application.
    runner=scope/'revision/second_env.py'
    if not runner.exists():
        raise FileNotFoundError(runner)
    subprocess.run([sys.executable,str(runner),'--bar-only',str(run_dir),str(joint),str(scope)],cwd=clean,check=True)
    record['application']=json.loads((run_dir/'result.json').read_text())
    (out/'second.json').write_text(json.dumps(record,indent=2)+'\n')

def bar_only(folder,abc,scope):
    source=folder/'bar.aig'
    old=json.loads((scope/'evidence/epfl/bar.json').read_text())
    uniform=case(source,old['git_blob'],abc,folder)
    f=folder/'uniform.json'
    f.write_text(json.dumps(uniform))
    train=run(source,abc,folder,f)
    frozen=json.loads((scope/'evidence/transfer/bar.json').read_text())
    assert all(train[k]==frozen[k] for k in ('panels','areas','depths','cut_sha256','training_counts'))
    clean=post(source,[source,folder/'bar-control.aig',folder/'bar-sharing.aig'],abc,folder)
    (folder/'result.json').write_text(json.dumps(dict(uniform_cuts=uniform['cuts'],pre=train,post=clean)))

if __name__=='__main__':
    if len(sys.argv)==5 and sys.argv[1]=='--bar-only':
        bar_only(*map(Path,sys.argv[2:]))
    else:
        cli=argparse.ArgumentParser()
        for arg in ('repo','clean','bar'): cli.add_argument(arg,type=Path)
        cli.add_argument('commit')
        cli.add_argument('--cpu',type=int,default=24)
        main(cli.parse_args())
