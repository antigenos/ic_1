"""Rebuild the external-review ablation and two matched adder trace checks."""
import argparse
import json
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from functools import lru_cache
from hashlib import shake_256
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = ("adder/review2/0", "adder/review2/1")


def check(ok, label):
    if not ok:
        raise ValueError(label)


def check_table(root, folder, mode):
    from audit import normal, read_table, rebuild, representative

    _, rows = read_table(folder / f"{mode}.tsv")
    reference = {}
    for line in (root / "review/all-lower-662.txt").read_text().splitlines():
        if line.startswith("target "):
            _, truth, _, _, _, cost = line.split()
            reference[truth] = int(cost)
    check(len(reference) == 208, "independent family")
    for label, cost in reference.items():
        f = int(label, 16)
        row = rows[representative(normal(f))]
        _, witness = rebuild(f, row.raw, row.state)
        check(row.lower == row.upper == witness["activity"] == cost, label)
    stats = dict(kv.split("=", 1) for kv in (folder / f"{mode}.log").read_text().split())
    check(stats.pop("mode") == mode, mode)
    return dict(verified=len(reference), **{k:int(v) for k,v in stats.items()})


def compare_search(root, folder, existing):
    if not existing:
        exe = folder / ("ablation.exe" if sys.platform == "win32" else "ablation")
        cmd = ["g++", "-std=c++20", "-O3", "-DNDEBUG", "-I", str(root)]
        if sys.platform == "win32":
            cmd.extend(["-march=x86-64-v2", "-static"])
        subprocess.run([*cmd, str(HERE / "population.cpp"), "-o", str(exe)], check=True)
        for mode in ("population", "exact"):
            with (folder / f"{mode}.log").open("w") as log:
                subprocess.run([str(exe), mode, str(folder / f"{mode}.tsv")], stdout=log, check=True)
    results = {m:check_table(root, folder, m) for m in ("population", "exact")}
    check(results["exact"]["states"] == 1427146, "original exact-state count")
    return results


def trace_check(label, folder, nets, cuts, options):
    from adder import flips, internals, simulate
    from transitions import evaluate, LENGTH, MASK

    pins, gates = nets["mapped"]
    primary = {p:int.from_bytes(shake_256(f"epfl-stable-v1/{label}/{p}".encode()).digest(LENGTH//8),
                                 "little") for p in pins}

    @lru_cache(None)
    def signal(w):
        return primary[w] if w in primary else simulate(gates[w], signal, MASK)

    counts = {}
    outputs = {}
    for mode in ("area", "activity"):
        counts[mode], outputs[mode] = evaluate(folder / f"adder-{mode}.blif", label)
    check(outputs["area"] == outputs["activity"], "primary outputs")
    shared = {m:{k:v for k,v in data.items() if not k.startswith("cf_cut_")}
              for m,data in counts.items()}
    check(shared["area"] == shared["activity"], "shared nodes")
    totals = {m:sum(data.values()) for m,data in counts.items()}

    lo = hi = 0
    paid_delta = 0
    cuts_out = {}
    for cut in cuts:
        root, truth = cut["root"], cut["truth"]
        check(gates[root][0] == cut["pins"], root)
        streams = [signal(w) for w in cut["pins"]]
        masks = []
        for x in range(16):
            bits = MASK
            for b,stream in enumerate(streams):
                bits &= stream if x & (1 << b) else MASK ^ stream
            masks.append(bits)
        h = [[(v & (u >> 1)).bit_count() for u in masks] for v in masks]
        check(sum(map(sum,h)) == LENGTH-1, root)
        arms = {}
        for mode in ("area", "activity"):
            candidates = options[mode][truth]
            prices = {t:flips(t,h) for t in {t for state in candidates for t in state}}
            values = [sum(prices[t] for t in state) for state in candidates]
            wires = internals(int(truth,16),root,cut["pins"],nets[mode][1])
            observed = sum(counts[mode][w] for w in wires)
            check(all(flips(t,h) == counts[mode][w] for w,t in wires.items()), root)
            check(observed in values, "tied choices")
            arms[mode] = [min(values),observed,max(values)]
        a,b = arms["area"],arms["activity"]
        lo += b[0]-a[2]
        hi += b[2]-a[0]
        paid_delta += b[1]-a[1]
        cuts_out[root] = arms
    check(paid_delta == totals["activity"]-totals["area"], "network difference")
    check(len(cuts_out) == 128, "cut coverage")
    return dict(vectors=LENGTH, totals=totals, increase=paid_delta, independent_ties=[lo,hi],
                shared=sum(shared["area"].values()), matched_outputs=len(outputs["area"]), cuts=cuts_out)


def adder_checks(root, folder):
    from adder import net

    review = root / "review"
    frozen = json.loads((review / "adder-result.json").read_text())
    options = {}
    nets = {}
    with zipfile.ZipFile(review / "adder-inputs.zip") as ar:
        for mode in ("area", "activity", "mapped"):
            name = f"adder-{mode}.blif"
            (folder / name).write_bytes(ar.read(name))
            nets[mode] = net(folder / name)
    for mode in ("area", "activity"):
        options[mode] = defaultdict(list)
        for line in (review / f"ties-{mode}.txt").read_text().splitlines():
            _, truth, _, *state = line.split()
            options[mode][truth].append(tuple(map(int,state)))
    return {label:trace_check(label,folder,nets,frozen["cuts"],options) for label in LABELS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, type=Path, help="frozen cost-frontier directory")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--check", type=Path)
    parser.add_argument("--tables", type=Path, help="use native outputs already obtained in this run")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Use Python with assertions enabled for the original witness checker.")
    root = args.artifact.resolve()
    sys.path[:0] = [str(root / "review"), str(root)]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        search = compare_search(root, args.tables.resolve() if args.tables else work, bool(args.tables))
        results = dict(baseline="45a68338b703f27086e453360787c6226460765c", search=search,
                       traces=adder_checks(root,work))
    if args.check:
        check(results == json.loads(args.check.read_text()), "reference replay")
    args.output.write_text(json.dumps(results,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(search))
    for label,trace in results["traces"].items():
        print(label, trace["totals"], trace["independent_ties"])


if __name__ == "__main__":
    main()
