# Replaying the second simulated review

The predeclared questions, two SHAKE-256 labels and search controls are in PROTOCOL.md at revision 7057a1b. Use Python 3.10+ with assertions enabled. To rebuild the native experiment use a C++20 compiler available as g++. The counted metric is the number of expanded post-prefix states; these runs do not measure paired performance.

From this directory, with the frozen cost-frontier folder as `../..`, run:

```sh
python replay_external.py --artifact ../.. --check external-result.json --output rebuilt.json
```

To verify both stored native tables without recompiling, while reconstructing every one of the 416 circuits and simulating both fresh traces, run:

```sh
python replay_external.py --artifact ../.. --tables native --check external-result.json --output checked.json
```

The original research commit is 45a68338b703f27086e453360787c6226460765c. The ablation includes its refine.cpp, calls its set_limits and direct traversal, and changes only the array of operand ceilings. Grouping the exact ceilings by minority population takes the largest ceiling in each group. This relaxes each branch constraint. The independently enumerated optimum in review/all-lower-662.txt provides the expected value for each reconstructed witness. The native driver also evaluates the three parity identities on all 16 input rows and exercises the original removable-end closure routine. The archived native runs used g++ with C++20, -O3, -DNDEBUG, -march=x86-64-v2 and static linkage.

The JSON keeps each trace's area-first and activity-first totals, their difference, the shared boundary count and the number of matched primary outputs. For each cut and arm, the three counts give the minimum across tied realizations, the observed frozen choice, and the maximum. For the entire adder, independent tie extrema are attained by summing the lower or upper difference across all cuts because equivalent replacements preserve the cut outputs. The script obtains its histograms from the mapped BLIF, checks the fixed cells gate by gate against a separate full-netlist evaluation, and verifies that the paid differences sum to the full-network difference.
