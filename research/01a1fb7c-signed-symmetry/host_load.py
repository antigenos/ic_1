"""Check sensitivity of paired timings to observed sharing of a logical processor."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import datetime, timedelta
import gzip
from hashlib import sha256
import json
from pathlib import Path

from family import HERE, write_once
from paired_costs import compare


def timestamp(value):
    return datetime.fromisoformat(value).timestamp()


def compress_observations(path):
    samples = []
    for line in path.read_bytes().splitlines():
        record = json.loads(line)
        counts = Counter(solver["cpu"] for solver in record["solvers"])
        # Two different pinned solver processes on the same CPU were observed together.
        samples.append([record["utc"], sorted(cpu for cpu, count in counts.items() if count > 1)])
    return gzip.compress(("\n".join(json.dumps(row) for row in samples) + "\n").encode(), mtime=0)


def read_observations(path):
    raw = gzip.decompress(path.read_bytes())
    samples = [json.loads(line) for line in raw.splitlines()]
    times = [timestamp(t) for t, _ in samples]
    assert times and all(a < b for a, b in zip(times, times[1:]))
    return raw, times, [cpus for _, cpus in samples]


def classify(entry, times, shared, historical):
    start = datetime.fromisoformat(entry["start_utc"])
    end = start + timedelta(seconds=entry["wall_s"])
    left = bisect_left(times, start.timestamp())
    right = bisect_right(times, end.timestamp())
    cpu = entry["experiment"]["cpu"]
    possible = (cpu in historical["cpus"] and start.timestamp() <= timestamp(historical["end_utc"])
                and end.timestamp() >= timestamp(historical["start_utc"]))
    return dict(samples=right - left, observed_shared=any(cpu in cpus for cpus in shared[left:right]),
                earlier_possible=possible)


def summarize(directory, observations, historical):
    raw = (directory / "runs.jsonl").read_bytes().replace(b"\r\n", b"\n")
    digest = sha256(raw).hexdigest()
    assert digest == json.loads((directory / "summary.json").read_bytes())["raw_sha256"]
    cases, flags = {}, {}
    _, times, shared = observations
    for line in raw.splitlines():
        row = json.loads(line)
        case, arm = (row["experiment"][key] for key in ("truth", "arm"))
        cases.setdefault(case, {})[arm] = row
        flags.setdefault(case, {})[arm] = classify(row, times, shared, historical)
    candidate = "5" if directory.name == "proof-full" else "N"
    arms = set(next(iter(cases.values())))
    assert len(cases) == 208 and all(set(case) == arms for case in cases.values())
    comparisons = {}
    for arm in sorted(arms - {candidate}):
        def flagged(case):
            return any(row["observed_shared"] or row["earlier_possible"]
                       for key, row in flags[case].items() if key in (candidate, arm))
        eligible = {t: case for t, case in cases.items() if not flagged(t)}
        sampled = {t: case for t, case in eligible.items() if all(flags[t][a]["samples"] for a in (arm, candidate))}
        comparisons[arm] = dict(excluding_observed_and_possible=compare(eligible, arm, candidate),
                                subset_with_samples_in_both_arms=compare(sampled, arm, candidate))
    return dict(raw_sha256=digest, comparisons=comparisons, by_case=flags)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", type=Path, help="Local native process samples to anonymize and export")
    args = parser.parse_args()
    archive = HERE / "host-core-samples.jsonl.gz"
    if args.capture:
        write_once(archive, compress_observations(args.capture))
    obs = read_observations(archive)
    note = json.loads((HERE / "measurement-resume.json").read_bytes())
    possible = note["previous_possible_core_sharing"]
    data = dict(sample_sha256=sha256(obs[0]).hexdigest(), samples=len(obs[1]),
                groups={name: summarize(HERE / name, obs, possible) for name in ("family-208", "proof-full")})
    report = HERE / "host-load-sensitivity.json"
    if args.capture:
        write_once(report, (json.dumps(data, indent=2) + "\n").encode())
    else:
        assert json.loads(report.read_bytes()) == data
    print("Verified sampled core sharing and paired sensitivity", data["samples"])


if __name__ == "__main__":
    main()
