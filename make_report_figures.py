"""Figures for the report: model comparison curves and SUMO plant results.

    python make_report_figures.py [output directory]

The model curves take about 4 minutes the first time and are cached in
model_results.json. The SUMO figure reads sumo_results/summary.csv.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).parent
CACHE = HERE / "model_results.json"
COLORS = {"fixed": "#7f7f7f", "actuated": "#1f77b4", "longest": "#2ca02c", "dp": "#d62728"}
LABELS = {"fixed": "fixed-time", "actuated": "actuated", "longest": "longest exp. queue",
          "dp": "belief DP", "webster": "Webster\n(ref.)"}
plt.rcParams.update({"font.size": 7, "font.family": "serif", "axes.spines.top": False,
                     "axes.spines.right": False, "pdf.fonttype": 42, "axes.linewidth": 0.6,
                     "xtick.major.width": 0.6, "ytick.major.width": 0.6})


def model_results() -> dict:
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    from evaluate_planner import DEFAULT_PROBS, HEAVY_PROBS, compare
    out = {}
    for setting, probs, lam in (("light", DEFAULT_PROBS, 0.0), ("heavy", HEAVY_PROBS, 5.0)):
        _, res = compare(probs, episodes=400, lam=lam)
        keys = dict(zip(("fixed", "actuated", "longest", "dp"), res))
        out[setting] = {k: {"curve": res[name]["curve"].tolist(), "queue": res[name]["queue"]}
                        for k, name in keys.items()}
    CACHE.write_text(json.dumps(out))
    return out


def fig_model(out: Path) -> None:
    res = model_results()
    fig, axes = plt.subplots(1, 2, figsize=(3.5, 1.75), sharex=True)
    for ax, setting in zip(axes, ("light", "heavy")):
        for k, r in res[setting].items():
            ax.plot(r["curve"], color=COLORS[k], lw=1.6 if k == "dp" else 1.1, label=LABELS[k])
        ax.set_title(f"{setting} traffic", fontsize=7, pad=2)
        ax.set_xlabel("step")
    axes[0].set_ylabel("mean cars queued")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=4, frameon=False,
               handlelength=1.8, columnspacing=1.0, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(pad=0.3, rect=(0, 0.09, 1, 1))
    fig.savefig(out / "model_comparison.pdf")


def fig_sumo(out: Path) -> None:
    rows = list(csv.DictReader(open(HERE / "sumo_results" / "summary.csv")))
    order = ("webster", "fixed", "actuated", "longest", "dp")
    names = ["Webster (ref.)", "fixed-time", "actuated", "longest exp. queue", "belief DP"]
    fig, axes = plt.subplots(1, 2, figsize=(3.5, 1.35), sharey=True)
    for ax, (col, label) in zip(axes, (("time_loss_s", "time loss per trip (s)"),
                                       ("halted_veh", "halted vehicles"))):
        for i, k in enumerate(order):
            v = np.array([float(r[col]) for r in rows if r["policy"] == k])
            ax.barh(i, v.mean(), height=0.65, color=COLORS.get(k, "#c7c7c7"), alpha=0.85)
            ax.scatter(v, np.full(len(v), i), s=3, color="k", zorder=3, linewidths=0)
        ax.set_xlabel(label)
    axes[0].set_yticks(range(len(order)), names)
    axes[0].invert_yaxis()
    fig.tight_layout(pad=0.3, w_pad=1.0)
    fig.savefig(out / "sumo_comparison.pdf")


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    fig_model(out)
    fig_sumo(out)
    print("wrote", out / "model_comparison.pdf", "and", out / "sumo_comparison.pdf")
