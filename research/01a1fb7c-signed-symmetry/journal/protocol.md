# Journal experiment protocol

Frozen comparison: da9850181e065c8657b6296af48ce2306d61bf21. Its 208 classes, 300 s cold cutoffs and all historical observations stay in the main table. The new experiments answer different questions.

1. Run the released prefix enumerator from an empty state at budgets 580 and 600, each once, on the same pinned logical CPU (12). Verify every returned circuit; require equality for all earlier finite optima. Stop an individual run if it reaches 48 million states. Report elapsed time separately from the earlier cold protocol. No new certificate is credited for an interrupted enumeration. Anticipated combined time 5–12 minutes.
2. Before inspecting cut results, select six EPFL AIGs: adder, multiplier, barrel shifter, decoder, priority encoder, router. Use the original published four-input optimum library at 560. Select disjoint fanout-closed four-leaf cones deterministically. Compare unchanged network, activity-optimal formula when certified and activity-optimal DAG on matched cones. Verify primary outputs with ABC combinational equivalence checking. Measure ideal uniform local truth-table cost and functional node transitions under the same fixed pseudorandom primary-input pairs. Report all circuits, eligibility, gates and unfavorable examples. No delay, load, glitch or silicon energy claim. Estimated runs 2–15 minutes.

## Follow-up after observing the six-network diagnostic

The barrel shifter and router showed higher network transition counts after unconditional replacement. Register one exploratory selection test before running it: simulate incumbent, formula and DAG on identical 4096 calibration pairs (seed 41001), select each cone's minimum internal-node transition count, break ties by incumbent then formula then DAG. Compare incumbent, incumbent-or-formula and all-three choices on four previously unused seeds 51001–51004 with 4096 pairs each. Report all six designs, including zero-cone cases; compare both controls and check full equivalence. Estimate under two minutes. No additional parameter search.

For comparable shared-enumeration timings, run three fresh processes at each of 560, 580 and 600 on CPU 12, interleaving caps in a cyclic order. Check every row against the saved certificate. Report medians and ranges, and keep single-target times separate. Expected 6–10 minutes.
