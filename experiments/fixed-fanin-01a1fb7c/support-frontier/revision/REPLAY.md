# 大修证据复算

所有命令从研究分支的仓库根目录执行。Python 3.12+。已有资料复算与新计时运行分别列出；后者使用新的结果目录。固定的逻辑核在复跑机器上应替换为实际可用核，正式计时按实记录。

```powershell
$r = 'experiments/fixed-fanin-01a1fb7c/support-frontier/revision'
python "$r/audit.py"
python "$r/balance.py"
python "$r/check_generic.py" .local/new-independent-check.json
```

重建局部和整机结果时，先执行[原研究入口](../README.md)中“整机实验”的命令，生成 `.local/epfl-replay`、`.local/fresh-profiled-aigs` 和预重写结果。下面从仓库根目录使用同一组路径。每轮新运行使用全新的输出目录。

```powershell
python "$r/cuts.py" .local/epfl-replay .local/new-generic-cuts
```

原始 EPFL 的固定提交、训练网表生成命令和归档哈希见[原研究入口](../README.md)。获取 CircuitGraph 原始仓库供外部试验读取，脚本通过完整提交号从 Git 对象读取 11 个 Verilog 文件。提供与源提交一致的原始目录；交付文件只含代码和生成的结果。

```powershell
git clone https://github.com/circuitgraph/circuitgraph.git .local/new-iscas
python "$r/whole.py" epfl .local/new-epfl-work .local/new-epfl-out --epfl .local/epfl-replay --profiled .local/fresh-profiled-aigs --uniform-results .local/fresh-uniform-results --profiled-results .local/fresh-profiled-results --cpu 24
python "$r/whole.py" iscas85 .local/new-iscas-work .local/new-iscas-out --iscas .local/new-iscas --cpu 20
python "$r/timings.py" 0 .local/new-repeats --cpu 0
python "$r/timings.py" 1 .local/new-repeats --cpu 2
```

第二环境使用 w64devkit 1.23.0、GCC 14.1.0 和同一台 Windows 11 主机。先按原复现说明准备三个字节锁定的原作者源压缩包。第二环境仅从压缩包和 Git 对象开始编译；测量进程不读取以前的二进制和最优解。核验阶段使用已存见证、真值以及费用分层统计作对照。四输入库生成任务接收全部代表的真值和一个统一的可行费用上限。独立证明任务接收上限 662 及目标真值列表。暖查询在 NPN 代表已知时按键读取，另报 JSON 装载建索引和见证回放时间；任意有标号函数的 NPN 归一化成本不包含在暖查询数字中。

```powershell
curl.exe -fLsS -o .local/revision-w64devkit.zip https://github.com/skeeto/w64devkit/releases/download/v1.23.0/w64devkit-1.23.0.zip
curl.exe -fLsS -o .local/revision-bar.aig https://raw.githubusercontent.com/lsils/benchmarks/82d8cc6910419298e713a46644ed59fd3df53038/arithmetic/bar.aig
$package = '.local/revision-w64devkit.zip'
$nativeCommit = '881eec1dc4878b3e5c81acf35321d0e4a9b93061'
python "$r/portable.py" $package '@python' "$r/second_env.py" . .local/new-checkout .local/revision-bar.aig $nativeCommit --cpu 24
python "$r/portable.py" $package '@python' "$r/library_cost.py" generate .local/new-checkout '@cxx' .local/new-library --cpu 22
python "$r/portable.py" $package '@python' "$r/library_cost.py" prove .local/new-checkout '@cxx' .local/new-library --cpu 16
curl.exe -fLsS -o .local/revision-mem_ctrl.aig https://raw.githubusercontent.com/lsils/benchmarks/82d8cc6910419298e713a46644ed59fd3df53038/random_control/mem_ctrl.aig
python "$r/transfer_replay.py" .local/new-checkout .local/new-epfl-work .local/revision-mem_ctrl.aig .local/new-epfl-out .local/new-transfer-check.json
```

`portable.py` 将校验过的工具链解压到临时路径，并把其编译器和链接器同时放在搜索路径首位。本次最初使用工作区的中文绝对路径时旧链接器无法定位运行库，另一尝试受临时路径长度限制。成功配置使用普通 Windows 临时目录；失败的构建没有生成计时结果。若选择 Windows 沙箱，路径应足够短且 GNU 工具的进程创建必须可用。源码哈希相同；原环境为 MSYS2 UCRT64 GCC 16.2.0，第二环境使用独立发行的 GCC 14.1.0。目录不能混用预生成的目标文件。
