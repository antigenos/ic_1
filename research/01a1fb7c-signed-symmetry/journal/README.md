# Four-input switching synthesis experiments

The frozen per-target comparison and solver build instructions are in the parent directory at revision `da9850181e065c8657b6296af48ce2306d61bf21`. The cold comparison uses one executable with two command-line configurations, 208 targets per arm and a 300-second cutoff. The follow-up records here concern a shared all-class computation and six complete networks.

| File | Measurement |
|---|---|
| prefix-580.json and prefix-600.json | Per-class optimum or above-budget decision, verified circuits, source hash, visited states and timings |
| repeats.json | Three interleaved, independent processes per activity cap on logical CPU 12, with one shared compilation |
| class-intervals.csv | All 208 DAG intervals, exact formula costs and whether a strict sharing advantage has been established |
| networks.json | Six fixed AIGs, SHA-256 input hashes, all three unconditional policies, ABC equivalence logs and four seed totals |
| guarded.json | Calibration decisions, four fresh held-out seed totals and whole-network equivalence results |
| protocol.md | Initial experiment specification and exploratory follow-up, identified separately |

## Replay

The following commands run from the repository root in PowerShell. The original experiments used Windows, Python 3, g++ with C++17, and the native ABC build described in the parent study. Plotting needs Matplotlib. The output directory is new so the commands preserve the released observations.

```powershell
$j = 'research/01a1fb7c-signed-symmetry/journal'
$s = Split-Path $j
$out = '.local/journal-replay'
New-Item -ItemType Directory -Force $out | Out-Null
python "$j/audit.py"
python "$s/certify.py" --cap 580 --cpu 12 --max-states 48000000 --mode prefix --output "$out/cap580.json"
python "$s/certify.py" --cap 600 --cpu 12 --max-states 48000000 --mode prefix --output "$out/cap600.json"
python "$j/repeat_caps.py" --cpu 12 --output "$out/repeats.json"
```

Clone the original [EPFL benchmark suite](https://github.com/lsils/benchmarks) and check out the recorded revision. Set `$abc` to the absolute path of a built ABC executable. Run the unconditional experiment before the exploratory follow-up, which reuses the original input AIGs in the generated per-design work directories.

```powershell
git clone https://github.com/lsils/benchmarks "$out/epfl"
git -C "$out/epfl" checkout 82d8cc6910419298e713a46644ed59fd3df53038
python "$j/prepare_inputs.py" "$out/epfl" "$out/inputs"
python "$j/network_test.py" --input "$out/inputs" --work "$out/work" --abc $abc --output "$out/networks.json"
python "$j/guarded_networks.py" --input "$out/inputs" --work "$out/work" --abc $abc --output "$out/guarded.json"
python "$j/audit.py" --input "$out/inputs" --csv "$out/intervals.csv"
python "$j/figures.py"
```

The audit reads the released experiment records. It independently replays the four-input circuits, checks the pinned input hashes when inputs are supplied, and recalculates coverage and aggregate cold runtime from individual records. Replayed network transition counts should equal the corresponding seed totals. Process times and text timing in ABC logs vary by machine. Each original reference netlist was checked twice across the two experiments. The 36 recorded CEC invocations cover six designs and include these repeated controls.

The formula comparator chooses one optimal uniform-input realization per function, as does the DAG comparator. Network measurements use zero-delay, unit-weight functional transitions. The final five class intervals are open. See the parent study for source provenance, full timed logs and independent low-cap reference traversals.
