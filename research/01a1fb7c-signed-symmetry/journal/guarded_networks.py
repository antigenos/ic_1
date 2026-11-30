"""Choose a cone realization on calibration pairs; evaluate on untouched seeds."""
from collections import Counter
from pathlib import Path
import argparse
import json
import random
import subprocess
from network_test import NAMES, PAIRS, blif, compose, library, read_aig, select_cuts, simulate_network

def signals(n, seed):
    rng = random.Random(seed)
    return {0: 0, **{i:rng.getrandbits(2 * PAIRS) for i in range(1,n+1)}}

def evaluate(name, args, images, libs):
    n, outputs, edges = read_aig((args.input/(name+".aig")).read_bytes())
    chosen = select_cuts(edges, outputs, images)
    table = {}
    for mode in ("original", "formula", "dag"):
        owners, costs = {}, Counter()
        net = compose(n, outputs, edges, chosen, images, libs, mode, owners)
        simulate_network(net, signals(n,41001), outputs, owners, costs)
        table[mode] = costs
    result, expected = {}, {}
    root = args.work/name
    for label, modes in (("original",["original"]), ("guard_formula",["original","formula"]),
                         ("guard_all",["original","formula","dag"])):
        selections = {k:min(modes, key=lambda m:table[m][k]) for k in chosen}
        net = compose(n,outputs,edges,chosen,images,libs,selections)
        transitions = []
        for seed in range(51001,51005):
            flips, response = simulate_network(net,signals(n,seed),outputs)
            assert expected.setdefault(seed,response)==response
            transitions.append(flips)
        dest = label + "-check.blif"
        blif(root/dest, net, n, outputs)
        cmd = f"cec -n input.aig {dest}"
        run = subprocess.run([str(args.abc.resolve()),"-c",cmd],cwd=root,capture_output=True,text=True,timeout=300)
        assert run.returncode == 0 and "Networks are equivalent" in run.stdout
        result[label] = dict(selections=dict(Counter(selections.values())), gates=len(net),
                             transitions=transitions, cec_log=run.stdout)
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("input","work","abc","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    args = parser.parse_args()
    images, libs = library()
    result = {name:evaluate(name,args,images,libs) for name in NAMES}
    with args.output.open("x") as f:
        json.dump(dict(calibration_seed=41001, test_seeds=list(range(51001,51005)),
                       pairs_per_seed=PAIRS, circuits=result), f, indent=2)
