"""Replay the revision against an exported cost-frontier tree (Python 3.10+)."""
import argparse
import json
import math
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def threshold_replay(root):
    from replay import INF, partner_table, pop, price, read_table

    path = root / "evidence/confirm-520/table.tsv"
    meta, rows = read_table(path)
    arrivals = {}
    for line in path.read_text().splitlines():
        if line.startswith("profile "):
            _, p, cost = line.split()
            arrivals[int(p)] = int(cost)
    matrix = partner_table(rows)
    b0 = meta["first_crossing"]
    budget = 670
    modes = ("uniform", "population", "flat", "joint")
    active = {mode: {} for mode in modes}
    two = {f: price(1) + price(max(1, pop(f) - 1)) for f in rows}
    for f, row in rows.items():
        pool = defaultdict(lambda: INF)
        for p, prices in matrix.items():
            pool[pop(p)] = min(pool[pop(p)], prices[f])
        both_later = b0 + two[f]
        lower = {
            "uniform": b0 + price(1),
            "population": min(both_later, min(h + pool[pop(p)] for p, h in arrivals.items())),
            "flat": min(both_later, min(b0 + matrix[p][f] for p in arrivals)),
            "joint": min(both_later, min(h + matrix[p][f] for p, h in arrivals.items())),
        }
        require(min(row.upper, lower["joint"]) == row.lower, f"prefix lower bound {f:04x}")
        cutoff = min(budget, row.upper - 1)
        for mode, bound in lower.items():
            if min(row.upper, bound) <= cutoff:
                active[mode][f] = cutoff

    results = {}
    for mode, targets in active.items():
        # Match the engine's -1 sentinel for a class with no feasible residual.
        limits = {f"{p:04x}": max([-1] + [b - prices[f] for f, b in targets.items()])
                  for p, prices in matrix.items()}
        results[mode] = {
            "cutoffs": {f"{f:04x}": b for f, b in targets.items()},
            "global_cap": max(targets.values()),
            "two_later": max(b - two[f] for f, b in targets.items()),
            "operand_limits": limits,
        }
    for mode, group in results.items():
        require(len(group["cutoffs"]) == (18 if mode == "joint" else 21), "open count")
        require(group["operand_limits"] == results["joint"]["operand_limits"], "operand ceilings")
        require((group["global_cap"], group["two_later"]) == (670, 544), "global ceilings")
    f = 0x177e
    example = {f"{p:04x}": [arrivals[p], matrix[p][f]] for p in (0x01a8, 0x088e)}
    require(example == {"01a8": [522, 56], "088e": [630, 30]}, "example operands")
    require(len(matrix) == 221 and len(rows) == 222, "class coverage")
    return dict(seed=520, budget=budget, operand_cells=len(matrix)*len(rows),
                example_177e=example, modes=results)


def occurrence_ranges(review, cuts):
    from adder import flips
    from tie_effect import score

    bounds = {c["root"]: {} for c in cuts}
    for mode in ("area", "activity"):
        options = defaultdict(list)
        for line in (review / f"ties-{mode}.txt").read_text().splitlines():
            _, truth, _, *wires = line.split()
            options[truth].append(tuple(map(int, wires)))
        for cut in cuts:
            states = options[cut["truth"]]
            costs = {v: flips(v, cut["histogram"]) for v in {v for s in states for v in s}}
            totals = [sum(costs[v] for v in s) for s in states]
            require(cut["arms"][mode]["actual"] in totals, f"frozen realization {cut['root']}")
            bounds[cut["root"]][mode] = [min(totals), max(totals)]
    for data in bounds.values():
        a, b = data["area"], data["activity"]
        data["delta"] = [b[0] - a[1], b[1] - a[0]]
    interval = [sum(data["delta"][i] for data in bounds.values()) for i in (0, 1)]
    shared = score()["delta_all_ties"]
    require(len(bounds) == 128 and interval == [491983, 1580913], "per-cut interval")
    require(shared == [525922, 1553633], "shared-truth interval")
    return dict(shared_truth=shared, independent_cuts=interval, per_cut=bounds)


def cut_examples(review, cuts):
    from adder import flips, iid, internals, net

    # Deterministic selection within each of the two dominant raw truths.
    examples = {}
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(review / "adder-inputs.zip") as src:
        networks = {}
        for mode in ("area", "activity"):
            name = f"adder-{mode}.blif"
            path = Path(tmp) / name
            path.write_bytes(src.read(name))
            _, networks[mode] = net(path)
        for truth in ("00d4", "1117"):
            cut = min((c for c in cuts if c["truth"] == truth), key=lambda c: c["root"])
            pins = cut["marginal_ones"]
            law = [math.prod(q if x & (1 << j) else 1-q for j, q in enumerate(pins))
                   for x in range(16)]
            arms = {}
            for mode, network in networks.items():
                wires = internals(int(truth, 16), cut["root"], cut["pins"], network)
                gates = [dict(wire=w, truth=f"{t:04x}", uniform=iid(t, [1/16]*16),
                              marginal=iid(t, law), actual=flips(t, cut["histogram"]))
                         for w, t in sorted(wires.items())]
                for key in ("uniform", "marginal", "actual"):
                    require(math.isclose(sum(g[key] for g in gates), cut["arms"][mode][key],
                                         abs_tol=1e-7), f"cut total {mode}/{key}")
                arms[mode] = gates
            examples[truth] = dict(root=cut["root"], pins=cut["pins"], marginal_ones=pins, gates=arms)
    return examples


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--artifact", type=Path, default=Path(__file__).resolve().parents[1],
                      help="cost-frontier directory from the frozen checkout")
    args.add_argument("--output", required=True, type=Path)
    args.add_argument("--check", type=Path, help="compare to a previously stored JSON")
    opt = args.parse_args()
    if not __debug__:
        raise SystemExit("Use ordinary Python so the frozen verifier's assertions run.")
    root = opt.artifact.resolve()
    review = root / "review"
    sys.path.insert(0, str(review))
    cuts = json.loads((review / "adder-result.json").read_text())["cuts"]
    data = dict(baseline="45a68338b703f27086e453360787c6226460765c",
                thresholds=threshold_replay(root), adder=occurrence_ranges(review, cuts),
                examples=cut_examples(review, cuts))
    if opt.check:
        require(data == json.loads(opt.check.read_text()), "recorded output differs")
    opt.output.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print("Verified 221 operand limits per mode, 128 occurrence intervals and both gate-level examples.")


if __name__ == "__main__":
    main()
