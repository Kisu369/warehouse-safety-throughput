"""
Render README figures from data/processed/*.csv into reports/figures/.

Usage:  python scripts/make_figures.py
"""
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

matplotlib.use("Agg")
ROOT = Path(__file__).resolve().parents[1]
PROC, FIG = ROOT / "data" / "processed", ROOT / "reports" / "figures"
COL = {"ergonomic": "#1f6f8b", "micro_breaks": "#e09f3e", "forklift_zoning": "#9e2a2b", "control": "#8a8a8a"}
LAB = {"ergonomic": "Ergonomic workflow", "micro_breaks": "Micro-breaks",
       "forklift_zoning": "Forklift zoning", "control": "Control"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})


def trend():
    m = pd.read_csv(PROC / "monthly_trend.csv")
    m["lph"] = m.lines / m.paid_hours
    fig, ax = plt.subplots(figsize=(8, 4))
    for g in ["control", "forklift_zoning", "micro_breaks", "ergonomic"]:
        d = m[m.site_group == g]
        ax.plot(d.month, d.lph, marker="o", ms=3, lw=2.4 if g == "ergonomic" else 1.6, color=COL[g], label=LAB[g])
    ax.axvline(5.5, color="#333", ls="--", lw=1)
    ax.text(5.6, ax.get_ylim()[0] + 0.3, "interventions go live 1 Jul", fontsize=8.5, color="#333")
    ax.set_ylabel("Order lines per paid labour hour")
    ax.set_title("Productivity by site group, 2025", loc="left", fontweight="bold")
    ax.tick_params(axis="x", rotation=45)
    ax.legend(frameon=False, ncol=2, fontsize=9, loc="upper left")
    ax.set_ylim(top=ax.get_ylim()[1] + 1.5)
    fig.tight_layout()
    fig.savefig(FIG / "productivity_trend.png")


def bridge():
    b = pd.read_csv(PROC / "productivity_bridge.csv").set_index("site_group").loc[
        ["ergonomic", "micro_breaks", "forklift_zoning"]]
    import numpy as np
    avail = np.exp(b.did_log_availability) - 1
    speed = np.exp(b.did_log_speed) - 1
    net = b.net_productivity_change
    x = np.arange(len(b))
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(x - 0.25, avail * 100, 0.25, color="#1f6f8b", label="Availability (less downtime)")
    ax.bar(x, speed * 100, 0.25, color="#e09f3e", label="Pick speed (cycle time)")
    ax.bar(x + 0.25, net * 100, 0.25, color="#333", label="Net")
    for xi, v in zip(x + 0.25, net):
        ax.text(xi, v * 100 + (0.5 if v > 0 else -0.5), f"{v:+.1%}", ha="center",
                va="bottom" if v > 0 else "top", fontsize=9, fontweight="bold")
    ax.axhline(0, color="#333", lw=0.8)
    ax.set_xticks(x, [LAB[g] for g in b.index])
    ax.set_ylabel("Control-adjusted change (%)")
    ax.set_ylim(min(-8, ax.get_ylim()[0] - 1), ax.get_ylim()[1] + 1)
    ax.set_title("Where the productivity change comes from", loc="left", fontweight="bold")
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG / "productivity_bridge.png")


def downtime():
    d = pd.read_csv(PROC / "downtime_decomposition.csv")
    d = d[d.site_group == "ergonomic"].set_index("category")
    cats = ["fatigue_recovery", "injury_first_aid", "equipment", "congestion"]
    d = d.loc[cats]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    y = range(len(cats))
    ax.barh([i - 0.2 for i in y], d.pre_min_per_shift, 0.4, color="#bbb", label="Pre (Jan–Jun)")
    ax.barh([i + 0.2 for i in y], d.post_min_per_shift, 0.4, color="#1f6f8b", label="Post (Jul–Dec)")
    ax.set_yticks(list(y), ["Fatigue recovery", "Injury / first aid", "Equipment", "Congestion"])
    ax.invert_yaxis()
    ax.set_xlabel("Minutes lost per worker-shift")
    ax.set_title("Ergonomic sites: downtime by cause", loc="left", fontweight="bold")
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG / "downtime_by_cause.png")


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    trend(); bridge(); downtime()
    print("figures written to", FIG)
