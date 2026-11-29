"""Plot verified completions against the available wall time for the three full comparisons."""
import argparse
from bisect import bisect_right
from collections import defaultdict
import json
from math import fsum, isclose
from pathlib import Path
from zipfile import ZipFile

from audit_comparison import HERE, datasets


PANELS = (
    ("e14-main", "DATE to TCJAP", (("author","Original"),("support","Strengthened"),("both","Reconstructed"))),
    ("family-208", "First-gate symmetry", (("F","Reconstructed"),("H","Unsigned"),("N","Signed"))),
    ("proof-full", "Cold proof search", (("3","Baseline"),("5","Cost enumeration"))),
)
LIMIT = 300


def completion_times(rows, expected):
    targets = {r["experiment"]["truth"] for r in rows}
    assert len(targets) == len(rows) and all(r["timeout_s"] == LIMIT for r in rows)
    times = sorted(r["wall_s"] for r in rows if "witness" in r)
    assert all(0 < t <= LIMIT for t in times)
    assert all(r["status"] == "timeout" for r in rows if "witness" not in r)
    assert len(times) == expected["completed"]
    # Integral of the number of unfinished cases on [0, 300].
    breaks = [0, *times, LIMIT]
    cost = fsum((right-left)*(len(rows)-i) for i,(left,right) in enumerate(zip(breaks,breaks[1:])))
    assert isclose(cost, expected["capped_s"], rel_tol=1e-12, abs_tol=1e-7)
    return times


def draw_panel(ax, title, methods, rows, totals, colors):
    groups = defaultdict(list)
    for row in rows:
        exp = row["experiment"]
        groups[exp.get("method",exp.get("arm"))].append(row)
    assert set(groups) == {arm for arm,_ in methods}
    for (arm,label),color,style in zip(methods,colors,("--","-.", "-") if len(methods)==3 else ("--","-")):
        times = completion_times(groups[arm],totals[arm])
        ax.step([0,*times,LIMIT],[0,*range(1,len(times)+1),len(times)],where="post",
                color=color,linestyle=style,linewidth=1.8,label=f"{label} ({len(times)})")
        print(title,label,[bisect_right(times,t) for t in (1,10,30,60,120,300)])
    ax.set_xscale("symlog",linthresh=1)
    ax.set_xlim(0,LIMIT)
    ticks=(0,1,3,10,30,100,300)
    ax.set_xticks(ticks, labels=[str(t) for t in ticks])
    ax.set_ylim(0,210)
    ax.set_yticks((0,50,100,150,200))
    ax.grid(axis="y",alpha=0.23)
    ax.set_title(title)
    ax.set_xlabel("Wall time (s)")
    ax.legend(loc="upper left",frameon=False,fontsize=8)
    ax.spines[["top","right"]].set_visible(False)


def main(output):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    with ZipFile(HERE/"date-tcjap-reproduction.zip") as archive:
        original = json.loads(archive.read("evidence/e14-main/summary.json"))
    fig,axes = plt.subplots(1,3,sharey=True,figsize=(11.5,3.9),layout="constrained")
    panels = {name:(ax,title,methods) for ax,(name,title,methods) in zip(axes,PANELS)}
    for name,rows in datasets(True):
        if name not in panels:
            continue
        ax,title,methods = panels.pop(name)
        summary = original if name=="e14-main" else json.loads((HERE/name/"summary.json").read_bytes())
        assert len(rows) == 208*len(methods)
        colors = ("#365774","#b05b26","#10806a") if len(methods)==3 else ("#365774","#10806a")
        draw_panel(ax,title,methods,rows,summary["totals"],colors)
    assert not panels
    axes[0].set_ylabel("Completed classes (of 208)")
    fig.savefig(output,dpi=190)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=HERE/"completion-curves.png")
    main(parser.parse_args().output)
