# Replaying the two revision experiments

Use Python 3.10 or later, in normal mode. The script uses the Python standard library and imports the original artifact's truth-table, BLIF and scoring routines. The input revision is `45a68338b703f27086e453360787c6226460765c` in `antigenos/ic_1`. Extract that commit, keeping the directory tree intact. The example below starts in its `independent/target-orbits-01a1fb7c/cost-frontier` directory. Place the three revision files together in a separate directory such as `supplement`.

```sh
python supplement/revision_replay.py --artifact . --check supplement/revision-result.json --output rebuilt.json
```

Alternatively, in the revision checkout run `python review/revision_replay.py --check review/revision-result.json --output rebuilt.json` from the same cost-frontier directory. The program requires no network, compiler, or timing run. It reports any disagreement with the supplied record and exits with an error. Write the rebuilt file to a different path from the reference file. The original artifact's separate `review/verify.py --recompute` entry point checks the frozen experiment.

## First-crossing and continuation limits

The program derives all 49,062 partner prices from truth tables. Applied to the same 520 prefix and witnesses, four versions of the lower bound determine the unresolved targets at total budget 670. The completion rule always uses exact partner prices. The JSON records the active target budgets, global cap, two-later ceiling, and 221 labeled operand thresholds for each mode. Labels are the program's normalized orbit representatives. The phase or orientation of a source paper's printed representative may differ. The sentinel −1 suppresses an infeasible continuation. The three early certifications leave the completion thresholds unchanged in this configuration.

## Trace and tied cells

The adder block reports the exact attainable extrema on the frozen 65,535 transitions, both with one realization per oriented truth table and with one per occurrence. For each cut, subtract the largest area-first count from the smallest activity-first count for the lower endpoint, and reverse the extrema for the upper endpoint. Fixed cut outputs make the boundary contribution identical. Each local extremum may be selected independently under the per-occurrence policy, so summation gives attainable endpoints. The JSON includes every cut and the paid-gate breakdown for the lexicographically first cut of each of the two dominant oriented truth tables. The raw gate truth uses bit x for ordered pin word x, with pin zero least significant. Gate identities and the raw truth tables come from the frozen BLIFs. Expected counts retain floating point precision. Observed counts are integers.
