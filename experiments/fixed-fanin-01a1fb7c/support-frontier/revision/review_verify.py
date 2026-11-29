"""Replay the referee supplement from its directory using only Python's standard library."""
import argparse
import json
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
ARMS = ("tree", "sharing", "generic")


def truth_inputs(n):
    return [sum(((row >> i) & 1) << row for row in range(1 << n)) for i in range(n)]


def outputs(inputs, endpoint, mask):
    wires = list(inputs)
    for a, b, op in endpoint["gates"]:
        x, y = wires[a], wires[b]
        wires.append({2: x & ~y, 4: y & ~x, 8: x & y, 14: x | y}[op] & mask)
    return wires[len(inputs):]


def panel_cost(words, width, endpoint):
    field = (1 << width) - 1
    gates = outputs(words, endpoint, (1 << (2 * width)) - 1)
    return sum(((word ^ (word >> width)) & field).bit_count() for word in gates)


def training_price(panels):
    width = 512 * len(panels)
    mask = (1 << width) - 1
    field = (1 << 512) - 1
    literals = []
    for column in zip(*panels, strict=True):
        old = sum((v & field) << (i * 512) for i, v in enumerate(column))
        new = sum((v >> 512) << (i * 512) for i, v in enumerate(column))
        literals.append(old | (new << width))
    rows = [(1 << (2 * width)) - 1]
    for v in literals:
        rows = [r & ~v for r in rows] + [r & v for r in rows]

    @lru_cache(maxsize=65536)
    def words(t):
        if t == 0:
            return 0
        low = t & -t
        return rows[low.bit_length() - 1] | words(t ^ low)

    @lru_cache(maxsize=65536)
    def price(t):
        v = words(t)
        return ((v ^ (v >> width)) & mask).bit_count()

    return price


def verify_cuts(data, resolve):
    by_width = Counter()
    adopted = Counter()
    totals = Counter()
    checks = 0
    found = False
    for r in data["cuts"]:
        n = r["width"]
        mask = (1 << (1 << n)) - 1
        truth = int(r["truth"], 16)
        panels = [[int(word, 16) for word in panel] for panel in r["panels"]]
        assert len(panels) == 12 and all(len(panel) == n for panel in panels)
        scores = {}
        for arm in ARMS:
            item = r["arms"][arm]
            ep = item["endpoint"]
            depths = list(r["arrivals"])
            for a, b, _ in ep["gates"]:
                depths.append(1 + max(depths[a], depths[b]))
            assert depths[-1] == item["arrival"] <= r["deadline"]
            assert len(ep["gates"]) <= n - int(arm == "tree")
            fn = outputs(truth_inputs(n), ep, mask)[-1]
            assert (fn ^ (mask if ep["complement"] else 0)) == truth
            observed = [panel_cost(p, 512 if j < 4 else 1024, ep) for j, p in enumerate(panels)]
            assert observed == item["training"] + item["holdout"]
            checks += len(observed)
            scores[arm] = sum(observed[:4])
            eligible = all(a < b for a, b in zip(observed[:4], r["arms"]["tree"]["training"], strict=True))
            assert eligible == item["eligible"]
            fallback = r["arms"]["tree"]["holdout"]
            totals[arm] += sum(observed[4:] if eligible else fallback)
        assert r["generic_complete"] and scores["generic"] <= scores["sharing"] <= scores["tree"]
        if scores["generic"] < scores["sharing"]:
            by_width[n] += 1
            adopted[n] += int(r["arms"]["generic"]["eligible"])
        if resolve in ("all", r["name"] + "-" + str(r["root"])):
            from generic import enumerate_aigs
            found = True
            ref = r["arms"]["tree"]["endpoint"]
            result = enumerate_aigs(truth_inputs(n), truth, r["arrivals"], r["deadline"],
                                    training_price(panels[:4]), ref, scores["tree"], 30)
            if not result["complete"]:
                raise RuntimeError(f"Search timed out on {r['name']}-{r['root']}; optimum unconfirmed.")
            assert result["cost"] == scores["generic"]
    if resolve and not found:
        raise ValueError("Unknown cut; use a design-root pair from records.json or 'all'.")
    print("cut gate/depth/truth and panel checks:", checks)
    print("width / population / sampled / lower / adopted lower")
    for n, pop in sorted(data["populations"].items()):
        print(n, pop, sum(x["width"] == int(n) for x in data["cuts"]), by_width[int(n)], adopted[int(n)])
    print("held-out totals under adoption rule:", dict(totals))


def verify_designs(designs):
    for suite in ("epfl", "iscas85"):
        records = [r for r in designs if r["suite"] == suite]
        for stage in ("pre", "post"):
            panels = [r[stage] for r in records]
            assert all(len(p) == 8 and all(len(row) == 3 for row in p) for p in panels)
            per_design = [[sum(col) for col in zip(*p, strict=True)] for p in panels]
            orig, tree, sharing = map(sum, zip(*per_design, strict=True))
            effects = [100 * (t-s)/t for _, t, s in per_design]
            panel_effects = []
            for j in range(8):
                _, t, s = map(sum, zip(*(p[j] for p in panels), strict=True))
                panel_effects.append(100*(t-s)/t)
            print(suite, stage, orig, tree, sharing, f"{100*(tree-sharing)/tree:.5f}%",
                  [sum(v > 0 for v in effects), effects.count(0), sum(v < 0 for v in effects)],
                  "median", median(effects), "panel range", [round(min(panel_effects),5),round(max(panel_effects),5)])
        assert all(all(r["cec_recorded"]) and len(r["cec_recorded"]) == 3 for r in records)
    router = next(r for r in designs if r["suite"] == "epfl" and r["design"] == "router")
    print("router pre/post:", [[sum(col) for col in zip(*router[stage], strict=True)] for stage in ("pre","post")])


def verify_fresh(data, paths):
    cuts, epfl, iscas = paths
    selection = json.loads((cuts/"selection.json").read_bytes())
    expected = {(r["name"], r["root"]) for r in data["cuts"]}
    assert selection["widths"] == data["populations"]
    assert {(name, root) for name, roots in selection["chosen"].items() for root in roots} == expected
    for r in data["cuts"]:
        fresh = json.loads((cuts/f"{r['name']}-{r['root']}.json").read_bytes())
        assert fresh["generic_complete"]
        for key in ("source_sha256", "arrivals", "truth", "deadline", "arms"):
            assert fresh[key] == r[key], (r["name"], r["root"], key)
    for suite, folder in (("epfl", epfl), ("iscas85", iscas)):
        records = [r for r in data["designs"] if r["suite"] == suite]
        assert {p.stem for p in folder.glob("*.json")} == {r["design"] for r in records}
        for r in records:
            fresh = json.loads((folder/(r["design"] + ".json")).read_bytes())
            assert fresh["git_revision"] == r["git_revision"]
            if suite == "iscas85":
                # ABC-generated AIGER comments include the time and can vary on replay.
                assert fresh["verilog_sha256"] == r["verilog_sha256"]
            else:
                assert fresh["source_sha256"] == r["source_sha256"]
            for stage in ("pre", "post"):
                assert fresh[stage]["panels"] == r[stage], (r["design"], stage)
            arms = fresh["post"]["arms"]
            assert [a["gates"] for a in arms] == r["areas"]
            assert [a["depth"] for a in arms] == r["depths"]
            assert all("Networks are equivalent" in a["cec"]["output"] for a in arms)
    print("Fresh results match: 15 cuts, 31 designs, 93 CEC reports and 744 post-rewrite panel counts.")


def verify_frontier():
    for q, k in [(2, 2), (3, 2), (3, 3), (4, 4)]:
        n = q + k
        N = 1 << n
        def activity(p):
            return 2 * p * (N-p)
        def chain(size):
            return sum(activity(N >> i) for i in range(2, size+1))
        tree, shared = chain(q) + chain(k), chain(n)
        root = activity((1 << k)-1)
        print((q, k), tree, shared, f"{100*(tree-shared)/tree:.2f}%", "root", root)
        if n == 4:
            assert (tree+root, shared+root) == (270, 260)
            assert (tree, shared+activity(N//4)) == (192, 278)
            assert [chain(3)+activity(c) for c in (1,7,8)] == [182,278,280]
    assert Fraction(3,8)/(Fraction(3,8)+Fraction(5,6)+Fraction(3,8)) == Fraction(9,38)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--resolve", help="repeat general AIG search for design-root or all, 30 s per cut")
    cli.add_argument("--fresh", nargs=3, type=Path, metavar=("CUTS", "EPFL", "ISCAS"),
                     help="compare regenerated output directories to the frozen sample")
    args = cli.parse_args()
    data = json.loads((ROOT/"records.json").read_bytes())
    verify_frontier()
    verify_cuts(data, args.resolve)
    verify_designs(data["designs"])
    if args.fresh:
        verify_fresh(data, args.fresh)
