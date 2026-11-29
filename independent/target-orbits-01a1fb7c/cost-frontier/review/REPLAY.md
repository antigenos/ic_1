# Running the review checks

Work from this directory for these examples. On Windows use Python 3.12 or later and MSYS2 UCRT64 g++ with its bin directory on PATH. The original timing run used the same frozen binary hashes as the earlier paired runs. A fresh checkout can build from source with the flag shown below. Pick an available logical CPU and a new output directory for an independent run.

```powershell
g++ -std=c++20 -O3 -DNDEBUG -march=x86-64-v2 -static independent.cpp -o verifier.exe
.\verifier.exe 303 0189
.\verifier.exe 304 0189
python all_lower.py .\verifier.exe my-all-lower.txt
python replay.py
python timing.py my-builds --cpu 0 --from-source
python summary.py my-builds
python adder.py
python verify.py --recompute
```

The clean verification receipt comes from an export of commit 0a35263 without the working checkout's caches or executables. Both C++ checkers were rebuilt. The replay covered 208 lower bounds, both controls surrounding cost 304, 2,080 witness checks across the ten stored builds, the 177e counterfactual, every cut histogram and the full tie sets. Timings are raw observations; the verifier audits each build output. Use timing.py to collect new measurements. See [receipt](clean-verification.json).

The 11 difficult cases and the positive control needed the same state traversal as the full population. Only the list of truth tables and cap are passed to the native checker. Feasible costs are compared after its process exits. All-lower time is outside the paired timings. The scope checks use the positive control alone, a three-query set (0001, 0189, 0017) and the full family. Query time measures reading the table, reconstructing circuits and scalar verification in a newly launched interpreter. Interpreter startup is excluded. Archived individually capped SAT costs and completion counts have their original host context.

The adder inputs are frozen ABC transformations of the EPFL arithmetic adder. The original AIG, upstream revision, two expanded hashes and the CEC results are recorded in the parent evidence/epfl-cut-check.json. The archive supplies the mapped LUT network and the two expanded BLIFs so the exact cut experiment works offline. Credit: L. Amarù, P.-E. Gaillardon and G. De Micheli, The EPFL Combinational Benchmark Suite (IWLS 2015), [suite](https://github.com/lsils/benchmarks/tree/82d8cc6910419298e713a46644ed59fd3df53038). Stable transitions have zero delay and equal weight per internal node.
