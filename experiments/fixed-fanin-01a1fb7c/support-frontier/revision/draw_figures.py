"""Regenerate the two vector figures and the integer data behind the frontier plot."""
from fractions import Fraction
from itertools import product
from pathlib import Path
import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle

OUT = Path(__file__).resolve().parent / "figures"
INK, BLUE, ORANGE = "#20252b", "#005a8c", "#9b4800"


def endpoints(q, k):
    nrows = 2 ** (q + k)
    def chain(width):
        terms = (nrows >> s for s in range(2, width + 1))
        return sum(2 * p * (nrows - p) for p in terms)
    return chain(q) + chain(k), chain(q + k)


def circuit_counts():
    outputs = []
    signals = [[] for _ in range(5)]
    for a, b, c, d in product((0, 1), repeat=4):
        h, y = a & b, c | d
        j = h & (1 - c)
        m = j & (1 - d)
        assert h & y == h & (1 - m)
        outputs.append(h & y)
        for column, value in zip(signals, (h, y, h, j, m)):
            column.append(value)
    def replay(column):
        return sum(x != y for x, y in product(column, repeat=2))
    counts = list(map(replay, signals))
    assert (sum(counts[:2]), sum(counts[2:])) == endpoints(2, 2)
    assert replay(outputs) == 78
    return counts


def draw_circuits():
    counts = circuit_counts()
    fig, ax = plt.subplots(figsize=(3.49, 2.70))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 100), ylim=(0, 79), aspect="equal")
    ax.axis("off")
    def label(x, y, s, **opts):
        ax.text(x, y, s, ha=opts.pop("ha", "center"), va="center",
                fontsize=opts.pop("fontsize", 8), **opts)
    def wire(*points):
        x, y = zip(*points)
        ax.plot(x, y, color=INK, lw=.9, solid_capstyle="butt", zorder=1)
    def gate(x, y, op, cost=None):
        ax.add_patch(Rectangle((x, y-3.4), 11, 6.8, ec=INK, fc="white", lw=.9))
        label(x+5.5, y, op, fontsize=7)
        if cost is not None:
            label(x+5.5, y-6.8, str(cost), color=BLUE)
    def inp(x, y, target, name):
        label(x-1.5, y, name, ha="right")
        wire((x, y), (target, y))
    label(2, 75, "(a)  Minimum-size tree", ha="left", weight="bold")
    label(97, 75, "3 gates", ha="right")
    for y, letter in ((64,"a"), (60,"b"), (47,"c"), (43,"d")):
        inp(15, y, 25, letter)
    gate(25, 62, "AND", counts[0])
    gate(25, 45, "OR", counts[1])
    wire((36,62),(49,62),(49,56),(64,56))
    wire((36,45),(53,45),(53,52),(64,52))
    gate(64,54,"AND")
    wire((75,54),(84,54))
    label(88,54,"F")
    ax.plot([2,98],[35,35],color="#b8bdc1",lw=.55)
    label(2, 29.8, "(b)  Shared conjunction", ha="left", weight="bold")
    label(97, 29.8, "4 gates", ha="right")
    inp(7.5,14,13,"a")
    inp(7.5,10,13,"b")
    gate(13,12,"AND",counts[2])
    wire((24,12),(31,12),(31,14),(37,14))
    ax.add_patch(Circle((28,12),.65,color=INK))
    wire((28,12),(28,21.5),(75,21.5),(75,14),(81,14))
    label(51,24.8,"H")
    wire((33,4),(33,10),(37,10))
    label(31.5,4,"¬c",ha="right")
    gate(37,12,"AND",counts[3])
    wire((48,12),(52,12),(52,14),(58,14))
    wire((54,4),(54,10),(58,10))
    label(52.5,4,"¬d",ha="right")
    gate(58,12,"AND",counts[4])
    wire((69,12),(73,12),(73,10),(79,10))
    ax.add_patch(Circle((80,10),1,fc="white",ec=INK,lw=.85))
    gate(81,12,"AND")
    wire((92,12),(96,12))
    label(98,12,"F")
    fig.savefig(OUT/"circuits.pdf", facecolor="white", metadata={"CreationDate": None})
    plt.close(fig)


def draw_savings():
    fig, ax = plt.subplots(figsize=(3.49, 2.30))
    fig.subplots_adjust(left=.15, right=.98, bottom=.22, top=.97)
    rows = []
    widths = range(4, 33)
    for name, marker, color in (("Balanced", "o", BLUE), ("Fixed q = 2", "s", ORANGE)):
        values = []
        for n in widths:
            q = n//2 if name == "Balanced" else 2
            tree, dag = endpoints(q, n-q)
            saving = Fraction(tree-dag, tree)
            rows.append((name,n,q,n-q,tree,dag,saving.numerator,saving.denominator))
            values.append(float(100*saving))
        ax.plot(widths, values, color=color, marker=marker, ms=2.9,
                markerfacecolor="white", markeredgewidth=.65, lw=.95, label=name)
    for limit in (50, 100*9/29):
        ax.axhline(limit, lw=.65, color=INK, ls=(0,(3,3)), zorder=0)
    ax.set(xlim=(3.3,32.6), ylim=(0,54), xlabel="Number of inputs, n",
           ylabel="Internal activity saved (%)", xticks=[4,8,12,16,20,24,28,32],
           yticks=[0,10,20,30,40,50])
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    ax.spines[["top","right"]].set_visible(False)
    ax.tick_params(length=2.5, width=.65)
    fig.savefig(OUT/"savings.pdf", facecolor="white", metadata={"CreationDate":None})
    plt.close(fig)
    with (OUT/"savings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(("series","n","q","k","tree_internal","dag_internal","saving_num","saving_den"))
        w.writerows(rows)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with plt.rc_context({"font.size":8, "font.family":"DejaVu Sans", "pdf.fonttype":42,
                         "axes.linewidth":.65, "text.color":INK, "axes.labelcolor":INK}):
        draw_circuits()
        draw_savings()
