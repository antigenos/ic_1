"""Rebuild the four-way comparison from the two archived, identical-search prefix tables."""
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from audit import INF, MAPS, image, normal, read_table, rebuild, representative

def pop(t):
    k = t.bit_count()
    return min(k, 16-k)

def price(k):
    return 2*k*(16-k)

def partner_table(reps):
    orbit = [-1]*65536
    for f in reps:
        for action in MAPS:
            x = image(f, action)
            assert orbit[x] in (-1, f)
            orbit[x] = f
    assert all(v >= 0 for v in orbit[::2])
    costs = {}
    # Sorted by cost: first legal q is an exact minimizer for that (p,target).
    qs = sorted(range(2, 65536, 2), key=lambda q: price(pop(q)))
    for p in reps:
        if not p:
            continue
        found = {}
        for q in qs:
            for y in (p & q, p | q, p ^ q, p & ~q, q & ~p):
                found.setdefault(orbit[y], price(pop(q)))
        costs[p] = {f:found.get(f,INF) for f in reps}
    return costs

def compare(path, family, m):
    meta, rows = read_table(path)
    h = {}
    for line in path.read_text().splitlines():
        if line.startswith('profile '):
            _, p, b = line.split()
            h[int(p)] = int(b)
    b0 = meta['first_crossing']
    counts = Counter()
    example = None
    for label in family:
        f = representative(normal(int(label,16)))
        row = rows[f]
        two = b0 + price(1) + price(max(1,pop(f)-1))
        pool = {}
        for p in m:
            k = pop(p)
            pool[k] = min(pool.get(k,INF),m[p][f])
        bounds = dict(uniform=b0+price(1),
                      population=min(two,min(b+pool[pop(p)] for p,b in h.items())),
                      flat_crossing=min(two,min(b0+m[p][f] for p in h)),
                      full=min(two,min(b+m[p][f] for p,b in h.items())))
        assert min(row.upper,bounds['full']) == row.lower
        for name,lb in bounds.items():
            counts[name] += int(row.upper<INF and row.upper<=lb)
        if label=='177e':
            example=dict(unseen=bounds, best_witness=None if row.upper==INF else row.upper)
            if row.upper<INF:
                text, verified = rebuild(int(label,16),row.raw,row.state)
                assert verified['activity']==row.upper
                example.update(circuit=text, checked=verified)
    return dict(budget=meta['cap'], visited=meta['states'], table_sha256=sha256(path.read_bytes()).hexdigest(),
                classes=len(family),certified=counts, example_177e=example)

def run():
    inputs = [ROOT/'evidence'/s/'table.tsv' for s in ('pilot-304','confirm-520')]
    family = json.loads((ROOT.parent/'reproduction/evidence/npn-family.json').read_text())['essential']
    _, rows = read_table(inputs[0])
    matrix = partner_table(rows)
    records = [compare(p,family,matrix) for p in inputs]
    assert [list(r['certified'].values()) for r in records]==[[41,41,44,47],[187,187,187,190]]
    example = records[1]['example_177e']
    assert list(example['unseen'].values())==[552,552,552,578] and example['best_witness']==576
    return records

if __name__=='__main__':
    print(json.dumps(run(),indent=2))
