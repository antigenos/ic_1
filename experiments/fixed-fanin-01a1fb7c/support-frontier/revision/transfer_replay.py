"""Compare canonical AIG connectivity and all pre/post panels across the two compilers."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

def main(clean,original_work,raw,results,out):
    study=clean/'experiments/fixed-fanin-01a1fb7c/support-frontier'
    sys.path.insert(0,str(study/'revision'))
    from whole import Aig,case,run,post,digest
    from run import pin
    pin(24)
    abc=(clean/'.local/variants/revision-joint/abc.exe').resolve()
    answer={}
    for name in ('bar','mem_ctrl'):
        folder=(clean/'.local'/name).resolve()
        if name=='bar':
            data=json.loads((folder/'result.json').read_text())
        else:
            folder.mkdir(exist_ok=False)
            source=folder/(name+'.aig')
            shutil.copyfile(raw,source)
            ref=json.loads((study/'evidence/epfl'/f'{name}.json').read_text())
            assert digest(source)==ref['input_sha256']
            uniform=case(source,ref['git_blob'],abc,folder)
            previous=folder/'uniform.json'
            previous.write_text(json.dumps(uniform))
            pre=run(source,abc,folder,previous)
            nets=[source,folder/(name+'-control.aig'),folder/(name+'-sharing.aig')]
            data=dict(pre=pre,post=post(source,nets,abc,folder))
            (folder/'result.json').write_text(json.dumps(data,indent=2)+'\n')
        expected=json.loads((results/(name+'.json')).read_text())
        assert all(data['pre'][k]==expected['pre'][k] for k in ('panels','areas','depths','training_counts','cut_sha256'))
        assert data['post']['panels']==expected['post']['panels']
        fingerprints={}
        with tempfile.TemporaryDirectory() as tmp:
            canonical=Path(tmp)/'network.aig'
            for arm in ('original','control','sharing'):
                file=arm+'-post.aig'
                one=Aig.read(original_work/name/file)
                two=Aig.read(folder/file)
                assert (one.inputs,one.outputs,one.gates)==(two.inputs,two.outputs,two.gates)
                one.write(canonical)
                fingerprints[arm]=dict(canonical=digest(canonical),first=digest(original_work/name/file),second=digest(folder/file))
        answer[name]=dict(binary_sha256=digest(abc),source_sha256=data['pre']['source_sha256'],
                          cut_sha256=data['pre']['cut_sha256'],cuts=data['pre']['cuts'],pre=data['pre']['panels'],
                          post=data['post'],structural_sha256=fingerprints)
    out.write_text(json.dumps(answer,indent=2)+'\n')
    print('Verified',list(answer))

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    for arg in ('clean','first_work','raw','results','output'): cli.add_argument(arg,type=Path)
    a=cli.parse_args()
    main(a.clean.resolve(),a.first_work,a.raw,a.results,a.output)
