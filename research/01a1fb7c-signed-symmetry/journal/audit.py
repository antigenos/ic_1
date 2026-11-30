"""Recompute article totals, replay circuits and export all class intervals."""
import argparse
import csv
import json
import sys
from hashlib import sha256
from pathlib import Path
from statistics import geometric_mean

JOURNAL = Path(__file__).resolve().parent
STUDY = JOURNAL.parent
sys.path.insert(0, str(STUDY.parents[1] / "tools"))
from witness import simulate


def read(path):
    return json.loads(path.read_bytes())


def intervals():
    source_hash = sha256((STUDY / "cost_closure.cpp").read_bytes()).hexdigest()
    previous = {}
    for cap in (560, 580, 600):
        folder = STUDY if cap == 560 else JOURNAL
        report = read(folder / f"prefix-{cap}.json")
        assert source_hash == report["source_sha256"]
        values = report["certificates"]
        assert len(values) == 208
        if previous:
            assert previous.keys() == values.keys()
            for truth, value in values.items():
                assert previous[truth] == (value if value is not None and value <= cap - 20 else None)
        finite = {truth: v for truth, v in values.items() if v is not None}
        assert finite.keys() == report["verified_circuits"].keys()
        assert len(finite) == report["finite_minima"]
        for truth, rec in report["verified_circuits"].items():
            witness = simulate(rec["circuit"], 4, int(truth, 16))
            assert witness == rec["witness"] and witness["activity"] == values[truth]
        previous = values
    formulas = read(STUDY / "formula-560.json")["cases"]
    formulas.update(read(STUDY / "formula-720.json")["cases"])
    rows = []
    for truth, cost in sorted(previous.items()):
        entry = formulas[truth]
        formula = entry["formula"]
        assert simulate(entry["circuit"], 4, int(truth, 16))["activity"] == formula
        assert (cost if cost is not None else 602) <= formula
        rows.append((truth, cost if cost is not None else 602, cost if cost is not None else formula,
                     formula, "open" if cost is None else ("required" if formula > cost else "optional")))
    assert sum(row[-1] == "required" for row in rows) == 58
    assert sum(row[-1] == "open" for row in rows) == 5
    return rows


def paired():
    results = {}
    for line in (STUDY / "proof-full/runs.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        arm, truth = row["experiment"]["arm"], row["experiment"]["truth"]
        assert (arm, truth) not in results
        results[arm, truth] = row
    assert len(results) == 416
    times = {}
    for arm in ("3", "5"):
        cases = {t: r for (a, t), r in results.items() if a == arm}
        assert len(cases) == 208
        times[arm] = {t: r["wall_s"] for t, r in cases.items() if "witness" in r}
    common = times["3"].keys() & times["5"].keys()
    assert len(common) == len(times["3"]) == 121 and len(times["5"]) == 192
    return {"common": len(common), "paired_speedup": geometric_mean(times["3"][k]/times["5"][k] for k in common),
            "capped_seconds": {a: sum(r["capped_wall_s"] for (arm, _), r in results.items() if arm == a)
                               for a in times}}


def networks(input_dir):
    original = read(JOURNAL / "networks.json")
    followup = read(JOURNAL / "guarded.json")
    assert set(original["seeds"]).isdisjoint(followup["test_seeds"])
    assert followup["calibration_seed"] not in followup["test_seeds"]
    assert original["pairs_per_seed"] == followup["pairs_per_seed"] == 4096
    assert original["circuits"].keys() == followup["circuits"].keys()
    checks = cuts = 0
    for name, circuit in original["circuits"].items():
        if input_dir:
            assert sha256((input_dir / f"{name}.aig").read_bytes()).hexdigest() == circuit["input_sha256"]
        cuts += circuit["cuts"]
        for group in (circuit["modes"], followup["circuits"][name]):
            for entry in group.values():
                assert "Networks are equivalent" in entry["cec_log"]
                assert len(entry["transitions"]) == 4 and min(entry["transitions"]) > 0
                checks += 1
    assert (cuts, checks) == (3740, 36)
    return {"matched_cones": cuts, "cec_invocations": checks}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, help="Optional EPFL inputs for SHA-256 verification")
    parser.add_argument("--csv", type=Path, help="Write the verified class intervals")
    args = parser.parse_args()
    rows = intervals()
    repetitions = read(JOURNAL / "repeats.json")
    expected = {560: 6414113, 580: 13217739, 600: 29844408}
    schedule = [(round_id, cap) for round_id, caps in enumerate(
        ((560, 580, 600), (580, 600, 560), (600, 560, 580)), 1) for cap in caps]
    assert [(r["round"], r["cap"]) for r in repetitions["rows"]] == schedule
    for run in repetitions["rows"]:
        assert run["states"] == expected[run["cap"]] and 0 < run["enumeration_s"] <= run["wall_s"]
    if args.csv:
        with args.csv.open("w", encoding="ascii", newline="") as out:
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(("truth_hex", "dag_lower", "dag_upper", "formula_exact", "sharing_for_dag_optimum"))
            writer.writerows(rows)
    print(json.dumps({"known_optima": sum(r[1] == r[2] for r in rows),
                      "paired": paired(), "network": networks(args.input)}, indent=2))


if __name__ == "__main__":
    main()
