"""Independent cold processes, counterbalanced budget order and pinned CPU."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(STUDY.parents[1] / "tools"))
from repeat_0189 import pin

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu", type=int, default=12)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    pin(args.cpu)
    caps = [560, 580, 600]
    refs = {c: json.loads(((STUDY if c == 560 else HERE) / f"prefix-{c}.json").read_bytes()) for c in caps}
    roots = sorted(refs[560]["certificates"])
    assert all(set(refs[c]["certificates"]) == set(roots) for c in caps)
    previous = {}
    for c in caps:
        cur = refs[c]["certificates"]
        assert all(cur[t] == value for t, value in previous.items() if value is not None)
        assert all(value > c - 20 for t, value in cur.items() if previous and previous[t] is None and value is not None)
        previous = cur
    rows = []
    with TemporaryDirectory() as temp:
        exe = Path(temp) / "closure.exe"
        subprocess.run(["g++", "-O3", "-std=c++17", str(STUDY/"cost_closure.cpp"), "-o", str(exe)], check=True)
        for i in range(3):
            for c in caps[i:] + caps[:i]:
                start = perf_counter()
                cmd = [str(exe), str(c), "48000000", "prefix"]
                out = subprocess.run(cmd, input="\n".join(roots)+"\n", text=True, capture_output=True, check=True)
                wall = perf_counter() - start
                header, *lines = out.stdout.splitlines()
                _, budget, states, enum = header.split()
                assert int(budget) == c and int(states) == refs[c]["states"] and len(lines) == len(roots)
                for t, line in zip(roots, lines):
                    k, value, *_ = line.split()
                    assert int(k, 16) == int(t, 16) and int(value) == (refs[c]["certificates"][t] or -1)
                rows.append(dict(round=i+1, cap=c, states=int(states), enumeration_s=float(enum),
                                 wall_s=wall, output_sha256=sha256(out.stdout.encode()).hexdigest()))
                print(i+1, c, round(wall, 3), flush=True)
        result = dict(cpu=args.cpu, compiler=subprocess.check_output(["g++","--version"],text=True).splitlines()[0],
                      source_sha256=sha256((STUDY/"cost_closure.cpp").read_bytes()).hexdigest(),rows=rows)
    with args.output.open("x") as f:
        json.dump(result, f, indent=2)

if __name__ == "__main__":
    main()
