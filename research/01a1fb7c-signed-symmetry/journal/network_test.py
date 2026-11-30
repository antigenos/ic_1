"""Replace matched, closed four-input cones in binary combinational AIGER networks."""
from collections import Counter, defaultdict, deque
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import argparse
import io
import json
import random
import subprocess
import sys
from time import monotonic

STUDY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDY))
sys.path.insert(0, str(STUDY.parents[1] / "tools"))
from check_symmetry import MAPS, PINS
from witness import GATE

NAMES = ("adder", "multiplier", "bar", "dec", "priority", "router")
PAIRS = 4096


def read_aig(data):
    stream = io.BytesIO(data)
    header = stream.readline().split()
    assert header[0] == b"aig"
    maximum, inputs, latches, out_count, gates = map(int, header[1:6])
    assert latches == 0 and maximum == inputs + gates and not any(map(int, header[6:]))
    outputs = [int(stream.readline()) for _ in range(out_count)]

    def delta():
        value = shift = 0
        while True:
            byte = stream.read(1)[0]
            value |= (byte & 127) << shift
            if byte < 128:
                return value
            shift += 7

    edges = {}
    for node in range(inputs + 1, maximum + 1):
        hi = 2 * node - delta()
        lo = hi - delta()
        assert 0 <= lo <= hi < 2 * node
        edges[node] = (hi, lo)
    return inputs, outputs, edges


def bit_gate(op, a, b, mask):
    return mask & ((~a & ~b if op & 1 else 0) | (~a & b if op & 2 else 0)
                   | (a & ~b if op & 4 else 0) | (a & b if op & 8 else 0))


def literal(value, lut, mask):
    return lut[value // 2] ^ (mask if value & 1 else 0)


def library():
    dags = json.loads((STUDY / "prefix-560.json").read_bytes())["verified_circuits"]
    formulas = json.loads((STUDY / "formula-560.json").read_bytes())["cases"]
    images = {}
    for t, entry in dags.items():
        if formulas[t]["formula"] is None:
            continue
        for (phase, rows), perm in zip(MAPS, (p for p in permutations(range(4)) for _ in range(16))):
            truth = sum(((int(t, 16) >> r) & 1) << i for i, r in enumerate(rows))
            for outphase in (0, 1):
                images.setdefault(truth ^ (65535 * outphase), (t, perm, phase, outphase))
    return images, {"formula": formulas, "dag": dags}


def local_truth(root, inside, leaves, edges):
    val = dict(zip(leaves, PINS))
    cost = 0
    for n in sorted(inside):
        a, b = edges[n]
        y = literal(a, val, 65535) & literal(b, val, 65535)
        val[n] = y
        if n != root:
            ones = y.bit_count()
            cost += 2 * ones * (16 - ones)
    return val[root], cost


def select_cuts(edges, outputs, images):
    users = defaultdict(set)
    for node, parents in edges.items():
        for p in parents:
            users[p // 2].add(node)
    for output in outputs:
        users[output // 2].add(-1)
    used, protected, chosen = set(), set(), {}
    for root in reversed(edges):
        if root in used:
            continue
        queue = deque([frozenset([root])])
        seen, choices = set(), []
        while queue:
            inside = queue.popleft()
            if inside in seen:
                continue
            seen.add(inside)
            leaves = tuple(sorted({p // 2 for n in inside for p in edges[n]} - inside))
            if 0 in leaves or len(leaves) > 4:
                continue
            if len(leaves) == 4:
                truth, cost = local_truth(root, inside, leaves, edges)
                if truth in images:
                    choices.append((len(inside), leaves, tuple(sorted(inside)), truth, cost))
            if len(inside) < 7:
                for n in leaves:
                    if n in edges and n not in used and n not in protected and users[n] <= inside:
                        queue.append(inside | {n})
        if choices:
            _, leaves, inside, truth, cost = min(choices, key=lambda x: (-x[0], x[1], x[2]))
            chosen[root] = (leaves, inside, truth, cost)
            used.update(inside)
            protected.update(leaves)
    return chosen


def compose(inputs, outputs, edges, chosen, images, libs, mode, owners=None):
    modes = mode if isinstance(mode, dict) else dict.fromkeys(chosen, mode)
    skipped = {n for root, (_, inside, _, _) in chosen.items() if modes[root] != "original" for n in inside if n != root}
    if owners is not None:
        for root, (_, inside, _, _) in chosen.items():
            if modes[root] == "original":
                owners.update(dict.fromkeys(inside, root))
    result = {}
    extra = max(edges) + 1
    for node, (a, b) in edges.items():
        if node in skipped:
            continue
        if node not in chosen or modes[node] == "original":
            result[node] = (8, a, b)
        elif node in chosen:
            leaves, _, truth, _ = chosen[node]
            t, perm, phase, outphase = images[truth]
            entry = libs[modes[node]][t]
            pins = {chr(97+j): 2 * leaves[perm[j]] + ((phase >> j) & 1) for j in range(4)}
            gates = GATE.findall(entry["circuit"])
            sim = dict(zip(leaves, PINS))
            local_sum = 0
            for i, (label, bits, a0, b0) in enumerate(gates):
                last = i == len(gates) - 1
                y = node if last else extra
                if not last:
                    extra += 1
                op = int(bits, 2) ^ (15 if last and outphase else 0)
                a1, b1 = pins[a0], pins[b0]
                result[y] = (op, a1, b1)
                if owners is not None:
                    owners[y] = node
                sim[y] = bit_gate(op, literal(a1, sim, 65535), literal(b1, sim, 65535), 65535)
                if not last:
                    ones = sim[y].bit_count()
                    local_sum += 2 * ones * (16 - ones)
                pins[label] = y * 2
            assert sim[node] == truth and local_sum == entry["witness"]["activity"]
    return result


def simulate_network(gates, pi, outputs, owners=None, costs=None):
    mask = (1 << (2 * PAIRS)) - 1
    low = (1 << PAIRS) - 1
    values = dict(pi)
    transitions = 0
    for n, (op, a, b) in gates.items():
        y = bit_gate(op, literal(a, values, mask), literal(b, values, mask), mask)
        values[n] = y
        flips = ((y ^ (y >> PAIRS)) & low).bit_count()
        transitions += flips
        if owners is not None and n in owners:
            costs[owners[n]] += flips
    return transitions, tuple(literal(o, values, mask) for o in outputs)


def blif(path, gates, inputs, outputs):
    with path.open("w", encoding="ascii", newline="\n") as f:
        print(".model design", ".inputs " + " ".join(f"n{i}" for i in range(1, inputs+1)),
              ".outputs " + " ".join(f"o{i}" for i in range(len(outputs))), ".names n0", sep="\n", file=f)
        for n, (op, a, b) in gates.items():
            print(f".names n{a//2} n{b//2} n{n}", file=f)
            for pair in range(4):
                index = pair ^ (2*(a & 1) + (b & 1))
                if (op >> index) & 1:
                    print(f"{pair:02b} 1", file=f)
        for i, lit in enumerate(outputs):
            print(f".names n{lit//2} o{i}", f"{1-(lit&1)} 1", sep="\n", file=f)
        print(".end", file=f)


def experiment(name, args, images, libs):
    data = (args.input / (name + ".aig")).read_bytes()
    inputs, outputs, edges = read_aig(data)
    chosen = select_cuts(edges, outputs, images)
    root = args.work / name
    root.mkdir(exist_ok=True, parents=True)
    (root / "input.aig").write_bytes(data)
    report = dict(input_sha256=sha256(data).hexdigest(), inputs=inputs, outputs=len(outputs),
                  cuts=len(chosen), classes=dict(Counter(images[v[2]][0] for v in chosen.values())), modes={})
    expected = {}
    for mode in ("original", "formula", "dag"):
        network = compose(inputs, outputs, edges, chosen, images, libs, mode)
        totals = []
        for seed in (202601, 202602, 202603, 202604):
            rng = random.Random(seed)
            pi = {i: rng.getrandbits(2 * PAIRS) for i in range(1, inputs + 1)}
            pi[0] = 0
            flips, observed = simulate_network(network, pi, outputs)
            assert expected.setdefault(seed, observed) == observed
            totals.append(flips)
        blif(root / (mode + ".blif"), network, inputs, outputs)
        cmd = f"cec -n input.aig {mode}.blif"
        start = monotonic()
        run = subprocess.run([str(args.abc.resolve()), "-c", cmd], cwd=root, capture_output=True, timeout=300)
        log = (run.stdout + run.stderr).decode(errors="replace")
        assert run.returncode == 0 and "Networks are equivalent" in log, (name, mode, log)
        local = sum(v[3] if mode == "original" else libs[mode][images[v[2]][0]]["witness"]["activity"] for v in chosen.values())
        report["modes"][mode] = dict(gates=len(network), local_score=local, transitions=totals,
                                     cec_seconds=monotonic()-start, cec_log=log)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("input", "work", "abc", "output"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    images, libs = library()
    result = dict(epfl_commit=(args.input/"commit.txt").read_text(encoding="utf-8-sig").strip(),
                  pairs_per_seed=PAIRS, seeds=[202601,202602,202603,202604], circuits={})
    for name in NAMES:
        result["circuits"][name] = experiment(name, args, images, libs)
        print(name, result["circuits"][name]["cuts"], flush=True)
    with args.output.open("x", encoding="utf8") as f:
        json.dump(result, f, indent=2)
