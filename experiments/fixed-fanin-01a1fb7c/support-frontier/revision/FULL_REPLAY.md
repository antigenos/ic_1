# Rebuild cut and whole-network results

Work from the extracted `full` directory with Python 3.12+, Git and a C/C++ toolchain. Use an empty directory outside another Git working tree. Source locks and download checksums are in `sources.json`. The archived Windows measurement used ABC fork commit `c851fce40d9dde1aaf32b087a0f449751ea070dc`, MSYS2 UCRT64 GCC 16.2, and the fixed-fanin-base executable SHA-256 `86c3e07b703b17dc8703a3edf4ff968fd10e4c8d9baa9287ed979799fa46d833`. Compiler changes may alter executable hashes. Compare output behavior, gates, depths, equivalence and panel counts.

### Inputs and executable

Use PowerShell from this directory. Put UCRT64 GCC/G++ and MSYS GNU make on PATH. The first command keeps Git patch application inside this unpacked tree. The archive supplies scripts and patches; the following downloads pinned upstream sources and both benchmark repositories.

```powershell
git init .
python tools/prepare.py
make -C .local/abc -f ../../tools/windows.mk -j12 abc.exe
python experiments/study/build.py base
$abc = (Resolve-Path '.local/variants/fixed-fanin-base/abc.exe').Path
git clone --no-checkout https://github.com/lsils/benchmarks.git .local/epfl-replay
git -C .local/epfl-replay checkout --detach 82d8cc6910419298e713a46644ed59fd3df53038
git clone --no-checkout https://github.com/circuitgraph/circuitgraph.git .local/iscas
git -C .local/iscas cat-file -t ba32d279461926c6bdb24521391ee988d32d559f
```

On Linux, use the pinned ABC Makefile with `make -C .local/abc -j8`, then the same Python base build. The binary path ends in `abc`. The synthesis commands below use PowerShell syntax. Choose a logical CPU available to the process. The original study used separate cores for some stages; numerical verification uses explicit netlist and panel comparisons.

### Fresh synthesis, holdout measurement and CEC

The five scripts below build AIGs, run the specialized and general comparisons, and collect fresh results. `whole.py` receives the actual output paths from the preceding stages, including newly computed pre-rewrite counts. Each run needs unused output and work directories. An input timeout cannot certify a training optimum.

```powershell
$study = 'experiments/study/frontier'
$r = "$study/revision"
$epfl = '.local/epfl-replay'
$cpu = 0
python "$study/application.py" $epfl $epfl $abc .local/uniform-aigs .local/uniform-results --cpu $cpu
python "$study/workload.py" $epfl $abc .local/profiled-aigs .local/uniform-results .local/profiled-results --cpu $cpu
python "$r/cuts.py" $epfl .local/cut-results --cpu $cpu
python "$r/whole.py" epfl .local/epfl-work .local/epfl-results --abc $abc --epfl $epfl --profiled .local/profiled-aigs --uniform-results .local/uniform-results --profiled-results .local/profiled-results --cpu $cpu
python "$r/whole.py" iscas85 .local/iscas-work .local/iscas-results --abc $abc --iscas .local/iscas --cpu $cpu
python ../review_verify.py --fresh .local/cut-results .local/epfl-results .local/iscas-results
```

The final command compares the regenerated sample, panel counts, cut witnesses, gates, depths and 93 CEC outcomes to the archived references. ABC's AIGER comments may contain build-dependent path and time information. Stable logical results are checked directly. The supplement covers the paper's three main tables. The historical 208-class library build is a separate archived baseline.
