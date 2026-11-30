"""Build publication figures and numeric tables from the recorded experiments."""
from pathlib import Path
from statistics import median
import json
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
DEST = HERE / "manuscript"
DEST.mkdir(exist_ok=True)
def read(name):
    return json.loads((HERE/name).read_bytes())
def change(new, old):
    return 100 * (sum(new["transitions"]) / sum(old["transitions"]) - 1)

plt.rcParams.update({"font.size":8, "axes.spines.top":False, "axes.spines.right":False,
                     "pdf.fonttype":42, "figure.constrained_layout.use":True})
data = [json.loads(line) for line in (STUDY/"proof-full/runs.jsonl").read_bytes().splitlines()]
fig, ax = plt.subplots(figsize=(3.5,2.28))
for arm, label, color, style in [("3","Search only","#343434","--"),("5","Cost enumeration + SAT","#006d77","-")]:
    times = sorted(r["wall_s"] for r in data if r["experiment"]["arm"]==arm and "witness" in r)
    ax.step([0.025]+times+[300], [0]+list(range(1,len(times)+1))+[len(times)], where="post", color=color, ls=style, label=label)
ax.set(xscale="log",xlim=(0.025,300),ylim=(0,209),xlabel="Wall time per target (s)",ylabel="Classes completed")
ax.set_xticks([0.1,1,10,100,300],["0.1","1","10","100","300"])
ax.legend(loc="upper left",frameon=False,fontsize=7)
fig.savefig(DEST/"cold.pdf")
plt.close(fig)
nets=read("networks.json")["circuits"]
guards=read("guarded.json")["circuits"]
fig, ax=plt.subplots(figsize=(3.5,2.55))
names=list(nets)
for i,(mode,label,marker,color) in enumerate([("dag","Unconditional DAG","o","#9d4600"),("guard_formula","Calibrated formula","x","#343434"),("guard_all","Calibrated formula or DAG","+","#007376")]):
    ys=[]; xs=[]
    for k,n in enumerate(names):
        grp=nets[n]["modes"] if mode=="dag" else guards[n]
        xs.append(change(grp[mode],grp["original"]))
        ys.append(k+(i-1)*.19)
    ax.scatter(xs,ys,marker=marker,s=20,color=color,label=label)
ax.axvline(0,lw=.6,color=".55")
ax.set_yticks(range(6),["Adder","Multiplier","Shifter","Decoder","Priority","Router"])
ax.invert_yaxis()
ax.set_xlabel("Change in functional transitions (%)")
ax.legend(loc="upper center",bbox_to_anchor=(.53,-.23),ncol=1,frameon=False,fontsize=7)
fig.savefig(DEST/"networks.pdf")
plt.close(fig)
if (HERE/"repeats.json").exists():
    rows=read("repeats.json")["rows"]
    assert len(rows)==9
    lines=[r"\begin{tabular}{rrrrr}\hline", r"Cap & States & Exact & Median (s) & Range (s)\\\hline"]
    for cap in (560,580,600):
        rec=json.loads(((STUDY if cap==560 else HERE)/f"prefix-{cap}.json").read_bytes())
        times=[r["wall_s"] for r in rows if r["cap"]==cap]
        assert len(times)==3
        lines.append(f"{cap} & {rec['states']:,} & {rec['finite_minima']} & {median(times):.2f} & {min(times):.2f}--{max(times):.2f} "+chr(92)*2)
    lines.append(r"\hline\end{tabular}")
    (DEST/"budget-rows.tex").write_text("\n".join(lines)+"\n",encoding="ascii")
