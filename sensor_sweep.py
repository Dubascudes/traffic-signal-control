"""How far back can the detector be before the belief stops helping?

    python sensor_sweep.py            # about 30 min, 12 processes; writes sensor_sweep.json and .png

The sensor of every lane reads 1 when its queue is at least m cars. m = 1 is the
stop-line presence detector used everywhere else; m > 1 is an advance detector m cars
back, which no longer tells the controller when a queue has run empty.

For each m and traffic level, on the model with switching loss:
  fixed-time   best green split (uses no sensor)
  actuated     gap-timer rule on the detector, gap and minimum green tuned per case
  longest      serve the phase with the larger expected queue (uses the filter)
  dp           belief DP (uses the filter and a plan solved for that sensor)

Specification for all policies: no phase stays red for more than D steps (recall). The
presence-triggered version used elsewhere would not protect cars the detector cannot see.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
from pathlib import Path

import numpy as np

OUT = Path(__file__).with_name("sensor_sweep.json")
MS = (1, 2, 3, 4, 5, 6)
K, D, T, Q, EPISODES, NODES = 12, 8, 60, 8, 400, 20


def one(args):
    setting, m = args
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    from belief_planner import ResponseDFA
    from evaluate_planner import (DEFAULT_PROBS, HEAVY_PROBS, actuated_gap, best_fixed_split,
                                  best_gap, evaluate, fixed_time, longest_queue, solve_refined)
    probs, lam = (DEFAULT_PROBS, 0.0) if setting == "light" else (HEAVY_PROBS, 5.0)
    kw = dict(K=K, D=D, T=T, Q=Q, m=m, recall=True)
    plan = solve_refined(probs, lam, nodes=NODES, **kw)
    split = best_fixed_split(probs, max_green=8, **kw)
    gap = best_gap(probs, K=K, D=D, T=T, Q=Q, m=m, recall=True)
    dfa = ResponseDFA(D)
    policies = {"fixed": fixed_time(*split), "actuated": actuated_gap(dfa, *gap),
                "longest": longest_queue(K), "dp": lambda t, b, y, q: plan.act(t, b, q)}
    res = {k: evaluate(p, EPISODES, probs=probs, **kw) for k, p in policies.items()}
    base = res["dp"]["totals"]
    out = {"setting": setting, "m": m, "fixed_split": split, "gap_min_green": gap,
           "nodes": [len(l.nodes) for l in plan.lanes],
           "dp_predicted": float(plan.queue[plan.start()])}
    for k, r in res.items():
        d = r["totals"] - base
        out[k] = {"queue": float(r["queue"]), "se": float(r["queue_se"]),
                  "p_any": float(r["p_any"]), "vs_dp": float(d.mean()),
                  "vs_dp_se": float(d.std(ddof=1) / np.sqrt(len(d)))}
    return out


def plot(rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"fixed": "#7f7f7f", "actuated": "#1f77b4", "longest": "#2ca02c", "dp": "#d62728"}
    labels = {"fixed": "fixed-time", "actuated": "actuated (gap timer)",
              "longest": "longest exp. queue", "dp": "belief DP"}
    fig, axes = plt.subplots(1, 2, figsize=(8, 3), layout="constrained")
    for ax, setting in zip(axes, ("light", "heavy")):
        rs = sorted((r for r in rows if r["setting"] == setting), key=lambda r: r["m"])
        for k in colors:
            ax.errorbar([r["m"] for r in rs], [r[k]["queue"] for r in rs],
                        yerr=[r[k]["se"] for r in rs], color=colors[k], marker="o", ms=3,
                        lw=1.8 if k == "dp" else 1.1, label=labels[k])
        ax.set(xlabel="detector threshold m (cars back from the stop line)",
               ylabel="sum of queues over 60 steps", title=f"{setting} traffic")
        ax.set_ylim(0, 1.5 * max(r["fixed"]["queue"] for r in rs))
    axes[0].legend(frameon=False, fontsize=8)
    fig.savefig(OUT.with_suffix(".png"), dpi=200)


def table(rows):
    print(f"{'setting':7s} {'m':>2s} {'fixed':>7s} {'actuated':>9s} {'longest':>8s} {'dp':>7s} "
          f"{'dp pred':>8s} {'act - dp':>14s} {'fixed - dp':>14s}  gap/min-green")
    for r in sorted(rows, key=lambda r: (r["setting"] != "light", r["m"])):
        print(f"{r['setting']:7s} {r['m']:2d} {r['fixed']['queue']:7.1f} {r['actuated']['queue']:9.1f} "
              f"{r['longest']['queue']:8.1f} {r['dp']['queue']:7.1f} {r['dp_predicted']:8.1f} "
              f"{r['actuated']['vs_dp']:+8.1f} ± {r['actuated']['vs_dp_se']:3.1f} "
              f"{r['fixed']['vs_dp']:+8.1f} ± {r['fixed']['vs_dp_se']:3.1f}  {r['gap_min_green']}")


if __name__ == "__main__":
    with mp.get_context("spawn").Pool(12) as pool:
        rows = pool.map(one, [(s, m) for s in ("light", "heavy") for m in MS])
    OUT.write_text(json.dumps(rows, indent=1))
    table(rows)
    plot(rows)
