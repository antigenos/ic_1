"""Run a command inside the byte-pinned second Windows toolchain without installing it."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

EXPECTED='5c7dce6762be3e0dba648a9317790444c0e2f1ef3e677315c115727d7a549539'
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('archive',type=Path)
    cli.add_argument('command',nargs=argparse.REMAINDER)
    args=cli.parse_args()
    with args.archive.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==EXPECTED
    with tempfile.TemporaryDirectory(prefix='frontier-toolchain-') as folder:
        root=Path(folder)
        subprocess.run(['tar','-xf',str(args.archive.resolve()),'-C',folder],check=True)
        bin_dir=root/'w64devkit/bin'
        env=dict(os.environ,PATH=str(bin_dir)+os.pathsep+os.environ['PATH'],CC='gcc',CXX='g++')
        cmd=[str(bin_dir/'g++.exe') if x=='@cxx' else sys.executable if x=='@python' else x for x in args.command]
        subprocess.run(cmd,env=env,check=True)
