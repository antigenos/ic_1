# Evidence for the gate-count and internal-switching frontier

Unzip all files into one directory. From that directory run the following with Python 3.12 or later. All commands operate locally and use the standard library. Run Python with assertions enabled.

```text
python review_verify.py
python balance.py
python review_verify.py --resolve max-891
```

The first command calculates the two theoretical endpoints in Table 1 and tests the alternative output and fanout conventions. For Table 2 it simulates every candidate gate on every truth-table row, checks the arrival and gate limits, and verifies all 540 cut counts from the included boundary words (15 cuts, three circuits, 12 panels). It reproduces the adoption decision against the same tree for each arm. For Table 3 it sums the saved whole-network counts, including the original AIG. It prints paired panel ranges at fixed benchmark membership. The 93 reported CEC flags come from the archived ABC runs. The package contains the outcome of those runs and their source fingerprints. Fresh whole-netlist synthesis and CEC require ABC and the benchmark netlists.

The second command independently compares the exact integer expression to the rational closed form for all 7,875 ordered splits at widths 4 through 128. The third command repeats the general AIG training search for the selected cut and compares its certified optimum to the recorded optimum. Use `--resolve all` for all 15. Each search has a 30-second cap; on slower machines a timeout leaves the fresh optimality check incomplete. Reading the recorded training witnesses and recertifying their optimality are separate operations.

For fresh network synthesis and CEC, open `full/README.md`. The `full` directory contains the benchmark drivers, build scripts, source locks and commands, including the comparison of new outputs to these records. Obtain the third-party inputs using the pinned upstream URLs in that guide.

`records.json` stores local circuits, truth tables, arrival constraints, and four calibration and eight held-out panels per cut. A cut input column is a hex integer with the old word states in the lower half and the new word states in the upper half. Bit position within a half indexes a word pair. Design panel columns are ordered original, tree, optional sharing. The scope is paired stable transitions on the specified random primary-input panels. Truth-table bit zero corresponds to all-zero inputs; leaf zero varies fastest. The locked research data revision is `d5685d7e38b5d1cdfef16fa7fdeb9a76cf76629e`.
